"""End-to-end chronological XGBoost training, tuning, calibration, evaluation, and artifact saving."""

import argparse
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd
import xgboost as xgb

from app.ml.config import ml_config
from app.ml.data_loader import load_lead_dataset, resolve_dataset_path
from app.ml.data_validation import validate_lead_dataset, write_dataset_analysis_reports
from app.ml.evaluation import (
    compute_classification_metrics,
    extract_xgboost_feature_importance,
    save_evaluation_plots,
    write_evaluation_reports,
)
from app.ml.explain import LeadConversionExplainer
from app.ml.feature_engineering import (
    CATEGORICAL_ENGINEERED_FEATURES,
    NUMERIC_ENGINEERED_FEATURES,
)
from app.ml.model_manager import generate_version_tag, save_model_artifacts
from app.ml.preprocessing import (
    ProbabilityCalibrator,
    build_preprocessing_pipeline,
    get_transformed_feature_names,
)

logger = logging.getLogger(__name__)


def chronological_split(
    df: pd.DataFrame,
    train_end: Optional[str] = None,
    val_end: Optional[str] = None,
    test_end: Optional[str] = None,
) -> Dict[str, pd.DataFrame]:
    """
    Perform a strict chronological split on CreatedDate so validation and test cohorts
    represent genuinely unseen future periods without temporal or duplicate overlap.
    """
    ts_col = ml_config.timestamp_column
    if ts_col not in df.columns:
        raise ValueError(f"Timestamp column '{ts_col}' required for chronological splitting.")

    work = df.copy()
    work[ts_col] = pd.to_datetime(work[ts_col], errors="coerce", utc=True)
    work = work.dropna(subset=[ts_col]).sort_values(ts_col, kind="mergesort").reset_index(drop=True)

    t_end = pd.Timestamp(train_end or ml_config.train_end_date, tz="UTC")
    v_end = pd.Timestamp(val_end or ml_config.val_end_date, tz="UTC")
    te_end = pd.Timestamp(test_end or ml_config.test_end_date, tz="UTC")

    train_df = work[work[ts_col] < t_end].copy()
    val_df = work[(work[ts_col] >= t_end) & (work[ts_col] < v_end)].copy()
    test_df = work[(work[ts_col] >= v_end) & (work[ts_col] < te_end)].copy()

    if train_df.empty or val_df.empty or test_df.empty:
        raise ValueError(
            f"Chronological split produced an empty partition (train={len(train_df)}, val={len(val_df)}, test={len(test_df)}). "
            "Check train_end/val_end/test_end boundaries."
        )

    assert train_df[ts_col].max() < val_df[ts_col].min(), "Temporal overlap detected between train and val."
    assert val_df[ts_col].max() < test_df[ts_col].min(), "Temporal overlap detected between val and test."

    if "Id" in work.columns:
        train_ids = set(train_df["Id"])
        val_ids = set(val_df["Id"])
        test_ids = set(test_df["Id"])
        assert train_ids.isdisjoint(val_ids) and train_ids.isdisjoint(test_ids) and val_ids.isdisjoint(test_ids), (
            "Record Id overlap detected across chronological splits."
        )

    return {"train": train_df, "val": val_df, "test": test_df}


def _candidate_hyperparameters(pos_rate: float) -> List[Dict[str, Any]]:
    balanced_weight = round((1.0 - pos_rate) / max(pos_rate, 1e-4), 3)
    return [
        {
            "name": "depth4_lr0.08_reg1",
            "max_depth": 4,
            "learning_rate": 0.08,
            "n_estimators": 350,
            "min_child_weight": 10,
            "subsample": 0.85,
            "colsample_bytree": 0.85,
            "reg_lambda": 1.0,
            "scale_pos_weight": 1.0,
        },
        {
            "name": "depth6_lr0.06_reg2",
            "max_depth": 6,
            "learning_rate": 0.06,
            "n_estimators": 450,
            "min_child_weight": 15,
            "subsample": 0.85,
            "colsample_bytree": 0.8,
            "reg_lambda": 2.0,
            "scale_pos_weight": 1.0,
        },
        {
            "name": "depth6_lr0.05_reg5_balanced",
            "max_depth": 6,
            "learning_rate": 0.05,
            "n_estimators": 450,
            "min_child_weight": 20,
            "subsample": 0.8,
            "colsample_bytree": 0.8,
            "reg_lambda": 5.0,
            "scale_pos_weight": balanced_weight,
        },
        {
            "name": "depth8_lr0.05_reg5",
            "max_depth": 8,
            "learning_rate": 0.05,
            "n_estimators": 450,
            "min_child_weight": 25,
            "subsample": 0.8,
            "colsample_bytree": 0.75,
            "reg_lambda": 5.0,
            "scale_pos_weight": 1.0,
        },
        {
            "name": "depth5_lr0.05_reg3",
            "max_depth": 5,
            "learning_rate": 0.05,
            "n_estimators": 450,
            "min_child_weight": 15,
            "subsample": 0.85,
            "colsample_bytree": 0.85,
            "reg_lambda": 3.0,
            "scale_pos_weight": 1.0,
        },
    ]


def train_pipeline(
    dataset_path: Optional[Union[str, Path]] = None,
    models_dir: Optional[Union[str, Path]] = None,
    reports_dir: Optional[Union[str, Path]] = None,
    version: Optional[str] = None,
    train_end: Optional[str] = None,
    val_end: Optional[str] = None,
    test_end: Optional[str] = None,
    skip_shap: bool = False,
    fast_tuning: bool = False,
    min_category_frequency: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Execute Stage 1 end-to-end pipeline:
      Load -> Validate -> Chronological Split -> Fit Preprocessing (train only)
      -> Baseline XGBoost -> Validation Hyperparameter Tuning -> Validation Calibration
      -> Unseen Test Evaluation -> Plots & SHAP -> Save Versioned Artifacts.
    """
    resolved_path = resolve_dataset_path(dataset_path)
    df = load_lead_dataset(resolved_path)

    validation_report = validate_lead_dataset(df)
    write_dataset_analysis_reports(validation_report, reports_dir=reports_dir)

    splits = chronological_split(df, train_end=train_end, val_end=val_end, test_end=test_end)
    train_df, val_df, test_df = splits["train"], splits["val"], splits["test"]

    target_col = ml_config.target_column
    y_train = train_df[target_col].astype(int).to_numpy()
    y_val = val_df[target_col].astype(int).to_numpy()
    y_test = test_df[target_col].astype(int).to_numpy()

    logger.info(
        "Chronological splits | train=%d (%.2f%% pos) | val=%d (%.2f%% pos) | test=%d (%.2f%% pos)",
        len(train_df),
        y_train.mean() * 100.0,
        len(val_df),
        y_val.mean() * 100.0,
        len(test_df),
        y_test.mean() * 100.0,
    )

    # Fit preprocessing strictly on training split (never val or test)
    prep_pipeline = build_preprocessing_pipeline(min_category_frequency=min_category_frequency)
    X_train_trans = prep_pipeline.fit_transform(train_df, y_train)
    X_val_trans = prep_pipeline.transform(val_df)
    X_test_trans = prep_pipeline.transform(test_df)

    feature_names = get_transformed_feature_names(prep_pipeline)
    logger.info("Transformed feature count: %d", X_train_trans.shape[1])

    # 1. Baseline XGBoost Classifier
    baseline_params = {
        "n_estimators": 120,
        "max_depth": 4,
        "learning_rate": 0.1,
        "subsample": 0.85,
        "colsample_bytree": 0.85,
        "tree_method": "hist",
        "eval_metric": "logloss",
        "random_state": ml_config.random_seed,
        "n_jobs": -1,
    }
    baseline_model = xgb.XGBClassifier(**baseline_params)
    baseline_model.fit(X_train_trans, y_train)
    baseline_val_prob = baseline_model.predict_proba(X_val_trans)[:, 1]
    baseline_test_prob = baseline_model.predict_proba(X_test_trans)[:, 1]
    baseline_val_metrics = compute_classification_metrics(y_val, baseline_val_prob)
    baseline_test_metrics = compute_classification_metrics(y_test, baseline_test_prob)

    logger.info(
        "Baseline Test | ROC-AUC=%.4f | PR-AUC=%.4f | LogLoss=%.4f | Brier=%.4f",
        baseline_test_metrics["roc_auc"],
        baseline_test_metrics["pr_auc"],
        baseline_test_metrics["log_loss"],
        baseline_test_metrics["brier_score"],
    )

    # 2. Validation-Guided Hyperparameter Tuning
    candidates = _candidate_hyperparameters(float(y_train.mean()))
    if fast_tuning:
        candidates = candidates[:2]
        for c in candidates:
            c["n_estimators"] = min(c["n_estimators"], 100)

    tuning_results: List[Dict[str, Any]] = []
    best_model: Optional[xgb.XGBClassifier] = None
    best_cfg: Optional[Dict[str, Any]] = None
    best_val_score = -1.0
    best_val_prob: Optional[np.ndarray] = None

    for cfg in candidates:
        params = {k: v for k, v in cfg.items() if k != "name"}
        candidate_model = xgb.XGBClassifier(
            **params,
            tree_method="hist",
            eval_metric="logloss",
            early_stopping_rounds=25,
            random_state=ml_config.random_seed,
            n_jobs=-1,
        )
        candidate_model.fit(
            X_train_trans,
            y_train,
            eval_set=[(X_val_trans, y_val)],
            verbose=False,
        )
        val_prob = candidate_model.predict_proba(X_val_trans)[:, 1]
        val_metrics = compute_classification_metrics(y_val, val_prob)

        # Primary selection score balances PR-AUC + ROC-AUC with tie-breaker on LogLoss
        sel_score = (val_metrics["pr_auc"] + val_metrics["roc_auc"]) / 2.0 - 0.02 * val_metrics["log_loss"]
        tuning_results.append(
            {
                "config_name": cfg["name"],
                "params": params,
                "best_iteration": int(getattr(candidate_model, "best_iteration", params["n_estimators"])),
                "val_roc_auc": val_metrics["roc_auc"],
                "val_pr_auc": val_metrics["pr_auc"],
                "val_log_loss": val_metrics["log_loss"],
                "val_brier_score": val_metrics["brier_score"],
            }
        )
        logger.info(
            "Tuning [%s] | Val ROC-AUC=%.4f | Val PR-AUC=%.4f | Val LogLoss=%.4f | Val Brier=%.4f",
            cfg["name"],
            val_metrics["roc_auc"],
            val_metrics["pr_auc"],
            val_metrics["log_loss"],
            val_metrics["brier_score"],
        )

        if sel_score > best_val_score:
            best_val_score = sel_score
            best_model = candidate_model
            best_cfg = cfg
            best_val_prob = val_prob

    assert best_model is not None and best_cfg is not None and best_val_prob is not None

    tuned_raw_val_metrics = compute_classification_metrics(y_val, best_val_prob)
    tuned_raw_test_prob = best_model.predict_proba(X_test_trans)[:, 1]
    tuned_raw_test_metrics = compute_classification_metrics(y_test, tuned_raw_test_prob)

    # 3. Probability Calibration (fitted strictly on validation split, never test)
    chosen_calibrator: Optional[ProbabilityCalibrator] = None
    calibration_method = "none (raw XGBoost probabilities)"
    best_val_brier = tuned_raw_val_metrics["brier_score"]
    best_val_logloss = tuned_raw_val_metrics["log_loss"]

    for cal_method in ("platt", "isotonic"):
        cal = ProbabilityCalibrator(method=cal_method).fit(best_val_prob, y_val)
        cal_val_prob = cal.predict_proba(best_val_prob)
        cal_val_metrics = compute_classification_metrics(y_val, cal_val_prob)
        if (
            cal_val_metrics["brier_score"] < best_val_brier - 1e-5
            and cal_val_metrics["log_loss"] <= best_val_logloss + 1e-4
        ):
            best_val_brier = cal_val_metrics["brier_score"]
            best_val_logloss = cal_val_metrics["log_loss"]
            chosen_calibrator = cal
            calibration_method = cal_method

    if chosen_calibrator is not None:
        final_test_prob = chosen_calibrator.predict_proba(tuned_raw_test_prob)
    else:
        final_test_prob = tuned_raw_test_prob

    final_test_metrics = compute_classification_metrics(y_test, final_test_prob)
    logger.info(
        "Final Test (%s) | ROC-AUC=%.4f | PR-AUC=%.4f | F1=%.4f | LogLoss=%.4f | Brier=%.4f",
        calibration_method,
        final_test_metrics["roc_auc"],
        final_test_metrics["pr_auc"],
        final_test_metrics["f1_score"],
        final_test_metrics["log_loss"],
        final_test_metrics["brier_score"],
    )

    # 4. Plots, Feature Importances & SHAP Explainability
    feat_importances = extract_xgboost_feature_importance(best_model, feature_names, top_n=25)
    save_evaluation_plots(
        y_test=y_test,
        baseline_prob=baseline_test_prob,
        tuned_raw_prob=tuned_raw_test_prob,
        tuned_final_prob=final_test_prob,
        feature_importances=feat_importances,
        output_dir=reports_dir,
    )

    shap_global: Optional[List[Dict[str, Any]]] = None
    if not skip_shap:
        explainer = LeadConversionExplainer(
            model=best_model,
            preprocessing_pipeline=prep_pipeline,
            feature_names=feature_names,
            calibrator=chosen_calibrator,
        )
        shap_global = explainer.compute_global_importance(X_test_trans, max_samples=2000)
        explainer.save_shap_summary_plots(X_test_trans, output_dir=reports_dir, max_samples=2000)

    ver_tag = version or generate_version_tag()
    ts_col = ml_config.timestamp_column
    split_summary = {
        name: {
            "rows": int(len(part)),
            "positive_rate": round(float(part[target_col].astype(bool).mean()), 6),
            "min_date": str(part[ts_col].min()),
            "max_date": str(part[ts_col].max()),
        }
        for name, part in splits.items()
    }

    evaluation_summary = {
        "model_version": ver_tag,
        "split_strategy": (
            f"Chronological CreatedDate split (train < {train_end or ml_config.train_end_date}, "
            f"val < {val_end or ml_config.val_end_date}, test < {test_end or ml_config.test_end_date})"
        ),
        "calibration_method": calibration_method,
        "splits": split_summary,
        "baseline_val": baseline_val_metrics,
        "baseline_test": baseline_test_metrics,
        "tuned_raw_val": tuned_raw_val_metrics,
        "tuned_raw_test": tuned_raw_test_metrics,
        "final_test": final_test_metrics,
        "tuning_trials": tuning_results,
        "selected_hyperparameters": best_cfg,
    }

    write_evaluation_reports(
        evaluation_summary=evaluation_summary,
        feature_importances=feat_importances,
        shap_global_importance=shap_global,
        reports_dir=reports_dir,
    )

    feature_schema = {
        "target_column": target_col,
        "timestamp_column": ts_col,
        "allowed_raw_features": ml_config.allowed_raw_features,
        "excluded_features": ml_config.excluded_features,
        "numeric_engineered_features": NUMERIC_ENGINEERED_FEATURES,
        "categorical_engineered_features": CATEGORICAL_ENGINEERED_FEATURES,
        "transformed_feature_names": feature_names,
    }

    training_config = {
        "random_seed": ml_config.random_seed,
        "dataset_path": str(resolved_path),
        "chronological_boundaries": {
            "train_end": train_end or ml_config.train_end_date,
            "val_end": val_end or ml_config.val_end_date,
            "test_end": test_end or ml_config.test_end_date,
        },
        "baseline_params": baseline_params,
        "selected_hyperparameters": best_cfg,
        "calibration_method": calibration_method,
    }

    saved = save_model_artifacts(
        model=best_model,
        preprocessing_pipeline=prep_pipeline,
        feature_schema=feature_schema,
        evaluation_metrics=evaluation_summary,
        training_config=training_config,
        metadata_extra={
            "dataset_row_count": int(len(df)),
            "matured_split_row_count": int(len(train_df) + len(val_df) + len(test_df)),
            "training_and_test_strategy": evaluation_summary["split_strategy"],
        },
        calibrator=chosen_calibrator,
        version=ver_tag,
        models_dir=models_dir,
    )

    return {
        "version": saved["version"],
        "artifact_paths": saved,
        "evaluation_summary": evaluation_summary,
        "top_features": feat_importances[:10],
        "shap_top_features": shap_global[:10] if shap_global else [],
    }


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    parser = argparse.ArgumentParser(
        description="Train, tune, calibrate, evaluate, and save Stage 1 Lead Conversion XGBoost model."
    )
    parser.add_argument("--dataset-path", type=str, default=None, help="Path to Lead.parquet")
    parser.add_argument("--models-dir", type=str, default=None, help="Directory for versioned model artifacts")
    parser.add_argument("--reports-dir", type=str, default=None, help="Directory for evaluation reports & plots")
    parser.add_argument("--version", type=str, default=None, help="Optional explicit model version tag")
    parser.add_argument("--train-end", type=str, default=None, help="Chronological train end date (UTC YYYY-MM-DD)")
    parser.add_argument("--val-end", type=str, default=None, help="Chronological validation end date (UTC YYYY-MM-DD)")
    parser.add_argument("--test-end", type=str, default=None, help="Chronological test end date (UTC YYYY-MM-DD)")
    parser.add_argument("--skip-shap", action="store_true", help="Skip SHAP plot/importance generation")
    parser.add_argument("--fast-tuning", action="store_true", help="Run reduced tuning grid")
    args = parser.parse_args()

    res = train_pipeline(
        dataset_path=args.dataset_path,
        models_dir=args.models_dir,
        reports_dir=args.reports_dir,
        version=args.version,
        train_end=args.train_end,
        val_end=args.val_end,
        test_end=args.test_end,
        skip_shap=args.skip_shap,
        fast_tuning=args.fast_tuning,
    )

    fin = res["evaluation_summary"]["final_test"]
    print(f"\nTraining complete. Model Version: {res['version']}")
    print(f"Artifacts saved at: {res['artifact_paths']['version_dir']}")
    print(
        f"Test Metrics -> Accuracy: {fin['accuracy']:.4f} | Precision: {fin['precision']:.4f} | "
        f"Recall: {fin['recall']:.4f} | F1: {fin['f1_score']:.4f} | "
        f"ROC-AUC: {fin['roc_auc']:.4f} | PR-AUC: {fin['pr_auc']:.4f} | "
        f"LogLoss: {fin['log_loss']:.4f} | Brier: {fin['brier_score']:.4f}"
    )


if __name__ == "__main__":
    main()
