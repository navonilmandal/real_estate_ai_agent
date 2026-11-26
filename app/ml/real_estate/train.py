"""Real-estate training pipeline with strict readiness gating and chronological grouped splitting."""

import argparse
import hashlib
import json
import logging
from pathlib import Path
from typing import Any, Dict, Optional, Union

import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.dummy import DummyClassifier
from sklearn.linear_model import LogisticRegression
from sqlalchemy.orm import Session

from app.ml.real_estate.config import real_estate_ml_config
from app.ml.real_estate.data_loader import load_northstar_raw_tables
from app.ml.real_estate.data_validation import (
    assess_real_estate_dataset_readiness,
    write_readiness_report,
)
from app.ml.real_estate.evaluation import (
    evaluate_and_report_candidates,
    write_insufficient_data_evaluation_report,
)
from app.ml.real_estate.feature_engineering import build_point_in_time_features
from app.ml.real_estate.label_builder import build_labels_for_observations
from app.ml.real_estate.model_manager import save_real_estate_candidate
from app.ml.real_estate.preprocessing import (
    build_real_estate_preprocessor,
    get_real_estate_feature_names,
)

logger = logging.getLogger(__name__)


def chronological_grouped_split(
    labelled_df: pd.DataFrame,
    train_frac: float = 0.65,
    val_frac: float = 0.15,
) -> Dict[str, pd.DataFrame]:
    """
    Chronologically split unique leads by `created_at` so future leads are never seen
    during training and the same `lead_id` cannot span multiple splits.
    """
    if labelled_df.empty:
        raise ValueError("Cannot split empty labelled dataset.")

    df = labelled_df.sort_values(["created_at", "lead_id"], kind="mergesort").reset_index(drop=True)
    unique_leads = df.drop_duplicates("lead_id")[["lead_id", "created_at"]].reset_index(drop=True)
    n = len(unique_leads)
    if n < 15:
        raise ValueError(f"Insufficient unique labelled leads ({n}) for chronological train/val/test split.")

    tr_end = max(1, int(n * train_frac))
    va_end = max(tr_end + 1, int(n * (train_frac + val_frac)))
    if va_end >= n:
        va_end = n - 1

    tr_ids = set(unique_leads.iloc[:tr_end]["lead_id"])
    va_ids = set(unique_leads.iloc[tr_end:va_end]["lead_id"])
    te_ids = set(unique_leads.iloc[va_end:]["lead_id"])

    assert tr_ids.isdisjoint(va_ids) and tr_ids.isdisjoint(te_ids) and va_ids.isdisjoint(te_ids)

    return {
        "train": df[df["lead_id"].isin(tr_ids)].copy(),
        "val": df[df["lead_id"].isin(va_ids)].copy(),
        "test": df[df["lead_id"].isin(te_ids)].copy(),
    }


def train_real_estate_candidate(
    db: Optional[Session] = None,
    exclude_test_sessions: bool = False,
    allow_research_baseline: bool = False,
    models_dir: Optional[Union[str, Path]] = None,
    reports_dir: Optional[Union[str, Path]] = None,
    root_reports_dir: Optional[Union[str, Path]] = None,
    version: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Execute Stage 4 training pipeline:
      1) Assess dataset readiness strictly from audited outcomes.
      2) If insufficient labelled records exist, refuse training and write readiness reports.
      3) Otherwise construct point-in-time features, split chronologically by lead,
         train Dummy Baseline, Logistic Regression, and XGBoost, and save unpromoted candidate.
    """
    readiness = assess_real_estate_dataset_readiness(db=db, exclude_test_sessions=exclude_test_sessions)
    write_readiness_report(readiness, reports_dir=reports_dir, root_reports_dir=root_reports_dir)

    tiers = readiness["readiness_tiers"]
    gate_passed = tiers["research_baseline_ready"] if allow_research_baseline else tiers["model_validation_ready"]

    if not gate_passed:
        eval_md = write_insufficient_data_evaluation_report(readiness, reports_dir=reports_dir)
        logger.warning(
            "Dataset readiness gate blocked training (labelled=%d, pos=%d, neg=%d).",
            readiness["labelled_total"],
            readiness["positive_outcomes"],
            readiness["negative_outcomes"],
        )
        return {
            "trained": False,
            "reason": "insufficient_verified_real_estate_outcomes",
            "readiness": readiness,
            "evaluation_report_path": str(eval_md),
        }

    tables = load_northstar_raw_tables(db=db, exclude_test_sessions=exclude_test_sessions)
    pit_df = build_point_in_time_features(
        leads_df=tables["leads"],
        events_df=tables["events"],
        bookings_df=tables["bookings"],
        callbacks_df=tables["callbacks"],
        followups_df=tables["followups"],
        outcomes_df=tables["outcomes"],
    )
    labelled = build_labels_for_observations(
        observations_df=pit_df,
        outcomes_df=tables["outcomes"],
        observation_window_days=real_estate_ml_config.observation_window_days,
    )
    labelled = labelled[labelled["is_converted"].isin([0, 1])].copy()
    labelled["is_converted"] = labelled["is_converted"].astype(int)

    splits = chronological_grouped_split(labelled)
    tr, va, te = splits["train"], splits["val"], splits["test"]

    y_tr = tr["is_converted"].to_numpy()
    y_va = va["is_converted"].to_numpy()
    y_te = te["is_converted"].to_numpy()

    prep = build_real_estate_preprocessor()
    X_tr = prep.fit_transform(tr, y_tr)
    X_va = prep.transform(va)
    X_te = prep.transform(te)
    feat_names = get_real_estate_feature_names(prep)

    # 1. Simple Baseline
    dummy = DummyClassifier(strategy="prior")
    dummy.fit(X_tr, y_tr)
    dummy_te_prob = dummy.predict_proba(X_te)[:, 1]

    # 2. Logistic Regression
    lr = LogisticRegression(max_iter=500, class_weight="balanced", random_state=real_estate_ml_config.random_seed)
    lr.fit(X_tr, y_tr)
    lr_te_prob = lr.predict_proba(X_te)[:, 1]

    # 3. XGBoost Candidate
    pos_rate = float(np.mean(y_tr))
    spw = round((1.0 - pos_rate) / max(pos_rate, 1e-4), 3) if pos_rate < 0.35 or pos_rate > 0.65 else 1.0
    xgb_model = xgb.XGBClassifier(
        n_estimators=200,
        max_depth=4,
        learning_rate=0.06,
        subsample=0.85,
        colsample_bytree=0.85,
        reg_lambda=2.0,
        scale_pos_weight=spw,
        tree_method="hist",
        eval_metric="logloss",
        early_stopping_rounds=20,
        random_state=real_estate_ml_config.random_seed,
        n_jobs=-1,
    )
    xgb_model.fit(X_tr, y_tr, eval_set=[(X_va, y_va)], verbose=False)
    xgb_te_prob = xgb_model.predict_proba(X_te)[:, 1]

    ver = version or f"re_v_{pd.Timestamp.utcnow().strftime('%Y%m%d_%H%M%S')}"
    split_summary = {
        k: {"rows": int(len(part)), "positive_rate": round(float(part["is_converted"].mean()), 4)}
        for k, part in splits.items()
    }
    eval_summary = evaluate_and_report_candidates(
        y_test=y_te,
        dummy_prob=dummy_te_prob,
        lr_prob=lr_te_prob,
        xgb_prob=xgb_te_prob,
        xgb_model=xgb_model,
        feature_names=feat_names,
        split_summary=split_summary,
        candidate_version=ver,
        reports_dir=reports_dir,
    )

    fingerprint = hashlib.sha256(
        json.dumps({"rows": len(labelled), "ids": sorted(labelled["lead_id"].tolist())}).encode("utf-8")
    ).hexdigest()[:16]

    saved = save_real_estate_candidate(
        xgb_model=xgb_model,
        logistic_model=lr,
        preprocessing_pipeline=prep,
        feature_schema={
            "numeric_features": real_estate_ml_config.numeric_features,
            "categorical_features": real_estate_ml_config.categorical_features,
            "transformed_feature_names": feat_names,
            "forbidden_leakage_columns": real_estate_ml_config.forbidden_leakage_columns,
        },
        evaluation_metrics=eval_summary,
        training_config={"allow_research_baseline": allow_research_baseline, "scale_pos_weight": spw},
        dataset_fingerprint=fingerprint,
        version=ver,
        models_dir=models_dir,
    )

    return {
        "trained": True,
        "version": saved["version"],
        "artifact_paths": saved,
        "evaluation_summary": eval_summary,
        "readiness": readiness,
    }


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    parser = argparse.ArgumentParser(description="Train Stage 4 Real-Estate Lead Conversion candidate if data is ready.")
    parser.add_argument("--exclude-test-sessions", action="store_true")
    parser.add_argument("--allow-research-baseline", action="store_true")
    parser.add_argument("--version", type=str, default=None)
    args = parser.parse_args()

    res = train_real_estate_candidate(
        exclude_test_sessions=args.exclude_test_sessions,
        allow_research_baseline=args.allow_research_baseline,
        version=args.version,
    )
    if not res["trained"]:
        print(f"Training skipped: {res['reason']}")
        print(f"Report: {res['evaluation_report_path']}")
    else:
        print(f"Candidate trained: {res['version']}")
        print(f"XGB Test ROC-AUC: {res['evaluation_summary']['xgboost_test']['roc_auc']}")


if __name__ == "__main__":
    main()
