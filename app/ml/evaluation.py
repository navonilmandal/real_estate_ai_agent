"""Model evaluation metrics, calibration diagnostics, plotting, and Markdown/JSON reporting."""

import argparse
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.calibration import calibration_curve
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    classification_report,
    confusion_matrix,
    f1_score,
    log_loss,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)

from app.ml.config import ml_config

logger = logging.getLogger(__name__)


def compute_classification_metrics(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    threshold: float = 0.5,
) -> Dict[str, Any]:
    """Compute comprehensive binary classification and probability calibration metrics."""
    y_arr = np.asarray(y_true, dtype=int)
    prob_arr = np.clip(np.asarray(y_prob, dtype=float), 1e-7, 1.0 - 1e-7)
    y_pred = (prob_arr >= threshold).astype(int)

    cm = confusion_matrix(y_arr, y_pred, labels=[0, 1])
    cls_report_dict = classification_report(
        y_arr, y_pred, labels=[0, 1], target_names=["NotConverted", "Converted"], output_dict=True, zero_division=0
    )
    cls_report_text = classification_report(
        y_arr, y_pred, labels=[0, 1], target_names=["NotConverted", "Converted"], zero_division=0
    )

    has_both_classes = len(np.unique(y_arr)) > 1
    roc_auc = float(roc_auc_score(y_arr, prob_arr)) if has_both_classes else 0.0
    pr_auc = float(average_precision_score(y_arr, prob_arr)) if has_both_classes else 0.0

    # Calibration curve (10 uniform bins) + Expected Calibration Error (ECE)
    prob_true, prob_pred = calibration_curve(y_arr, prob_arr, n_bins=10, strategy="uniform")
    bin_edges = np.linspace(0.0, 1.0, 11)
    ece = 0.0
    for i in range(10):
        low, high = bin_edges[i], bin_edges[i + 1]
        mask = (prob_arr >= low) & (prob_arr <= high if i == 9 else prob_arr < high)
        if np.any(mask):
            ece += (np.sum(mask) / len(y_arr)) * abs(float(np.mean(y_arr[mask])) - float(np.mean(prob_arr[mask])))

    return {
        "sample_count": int(len(y_arr)),
        "positive_count": int(np.sum(y_arr)),
        "positive_rate": round(float(np.mean(y_arr)), 6),
        "predicted_positive_rate": round(float(np.mean(y_pred)), 6),
        "threshold": threshold,
        "accuracy": round(float(accuracy_score(y_arr, y_pred)), 6),
        "precision": round(float(precision_score(y_arr, y_pred, zero_division=0)), 6),
        "recall": round(float(recall_score(y_arr, y_pred, zero_division=0)), 6),
        "f1_score": round(float(f1_score(y_arr, y_pred, zero_division=0)), 6),
        "roc_auc": round(roc_auc, 6),
        "pr_auc": round(pr_auc, 6),
        "log_loss": round(float(log_loss(y_arr, prob_arr, labels=[0, 1])), 6),
        "brier_score": round(float(brier_score_loss(y_arr, prob_arr)), 6),
        "expected_calibration_error": round(float(ece), 6),
        "confusion_matrix": cm.tolist(),
        "classification_report": cls_report_dict,
        "classification_report_text": cls_report_text,
        "calibration_bins": {
            "mean_predicted_prob": [round(float(x), 4) for x in prob_pred],
            "fraction_of_positives": [round(float(x), 4) for x in prob_true],
        },
    }


def extract_xgboost_feature_importance(
    model: Any,
    feature_names: List[str],
    top_n: int = 25,
) -> List[Dict[str, Any]]:
    """Extract sorted feature importances (gain) from a fitted XGBClassifier."""
    booster = model.get_booster()
    gain_scores = booster.get_score(importance_type="gain")
    weight_scores = booster.get_score(importance_type="weight")

    rows: List[Dict[str, Any]] = []
    # XGBoost maps either f0..fN or actual column names depending on input type
    for idx, fname in enumerate(feature_names):
        f_key = fname if fname in gain_scores else f"f{idx}"
        gain = float(gain_scores.get(f_key, 0.0))
        weight = float(weight_scores.get(f_key, 0.0))
        if gain > 0.0 or weight > 0.0:
            rows.append({"feature": fname, "gain": round(gain, 4), "split_count": int(weight)})

    if not rows and hasattr(model, "feature_importances_"):
        for fname, imp in zip(feature_names, model.feature_importances_):
            rows.append({"feature": fname, "gain": round(float(imp), 6), "split_count": 0})

    rows.sort(key=lambda r: r["gain"], reverse=True)
    return rows[:top_n]


def save_evaluation_plots(
    y_test: np.ndarray,
    baseline_prob: np.ndarray,
    tuned_raw_prob: np.ndarray,
    tuned_final_prob: np.ndarray,
    feature_importances: List[Dict[str, Any]],
    output_dir: Optional[Union[str, Path]] = None,
) -> Dict[str, Path]:
    """Generate ROC, Precision-Recall, Calibration, and Feature Importance PNG plots."""
    out_dir = Path(output_dir) if output_dir else ml_config.reports_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    saved: Dict[str, Path] = {}

    # 1. ROC Curve
    plt.figure(figsize=(7, 5.5))
    fpr_b, tpr_b, _ = roc_curve(y_test, baseline_prob)
    fpr_t, tpr_t, _ = roc_curve(y_test, tuned_final_prob)
    plt.plot(fpr_b, tpr_b, linestyle="--", label=f"Baseline XGBoost (AUC={roc_auc_score(y_test, baseline_prob):.4f})")
    plt.plot(fpr_t, tpr_t, linewidth=2, label=f"Final XGBoost (AUC={roc_auc_score(y_test, tuned_final_prob):.4f})")
    plt.plot([0, 1], [0, 1], "k:", alpha=0.6, label="Random Baseline")
    plt.xlabel("False Positive Rate")
    plt.ylabel("True Positive Rate")
    plt.title("ROC Curve — Chronological Test Cohort")
    plt.legend(loc="lower right")
    plt.grid(alpha=0.25)
    plt.tight_layout()
    roc_path = out_dir / "roc_curve.png"
    plt.savefig(roc_path, dpi=150)
    plt.close()
    saved["roc_curve"] = roc_path

    # 2. Precision-Recall Curve
    plt.figure(figsize=(7, 5.5))
    prec_b, rec_b, _ = precision_recall_curve(y_test, baseline_prob)
    prec_t, rec_t, _ = precision_recall_curve(y_test, tuned_final_prob)
    plt.plot(rec_b, prec_b, linestyle="--", label=f"Baseline XGBoost (PR-AUC={average_precision_score(y_test, baseline_prob):.4f})")
    plt.plot(rec_t, prec_t, linewidth=2, label=f"Final XGBoost (PR-AUC={average_precision_score(y_test, tuned_final_prob):.4f})")
    plt.axhline(float(np.mean(y_test)), color="gray", linestyle=":", label=f"Base Rate ({np.mean(y_test):.3f})")
    plt.xlabel("Recall")
    plt.ylabel("Precision")
    plt.title("Precision-Recall Curve — Chronological Test Cohort")
    plt.legend(loc="best")
    plt.grid(alpha=0.25)
    plt.tight_layout()
    pr_path = out_dir / "pr_curve.png"
    plt.savefig(pr_path, dpi=150)
    plt.close()
    saved["pr_curve"] = pr_path

    # 3. Calibration Reliability Diagram
    plt.figure(figsize=(7, 5.5))
    pt_raw, pp_raw = calibration_curve(y_test, tuned_raw_prob, n_bins=10, strategy="uniform")
    pt_fin, pp_fin = calibration_curve(y_test, tuned_final_prob, n_bins=10, strategy="uniform")
    plt.plot(pp_raw, pt_raw, "o--", label=f"Tuned Raw (Brier={brier_score_loss(y_test, tuned_raw_prob):.4f})")
    if not np.allclose(tuned_raw_prob, tuned_final_prob):
        plt.plot(pp_fin, pt_fin, "s-", linewidth=2, label=f"Calibrated Final (Brier={brier_score_loss(y_test, tuned_final_prob):.4f})")
    plt.plot([0, 1], [0, 1], "k:", label="Perfect Calibration")
    plt.xlabel("Mean Predicted Probability")
    plt.ylabel("Observed Conversion Rate")
    plt.title("Probability Calibration Curve — Chronological Test Cohort")
    plt.legend(loc="upper left")
    plt.grid(alpha=0.25)
    plt.tight_layout()
    cal_path = out_dir / "calibration_curve.png"
    plt.savefig(cal_path, dpi=150)
    plt.close()
    saved["calibration_curve"] = cal_path

    # 4. Feature Importance Plot (Top 20 Gain)
    top_feats = feature_importances[:20]
    if top_feats:
        plt.figure(figsize=(8.5, max(4.5, 0.32 * len(top_feats))))
        names = [r["feature"] for r in reversed(top_feats)]
        gains = [r["gain"] for r in reversed(top_feats)]
        plt.barh(names, gains, color="#315E9E")
        plt.xlabel("XGBoost Average Gain")
        plt.title("Top XGBoost Feature Importances (Gain)")
        plt.grid(axis="x", alpha=0.25)
        plt.tight_layout()
        fi_path = out_dir / "feature_importance.png"
        plt.savefig(fi_path, dpi=150)
        plt.close()
        saved["feature_importance"] = fi_path

    return saved


def write_evaluation_reports(
    evaluation_summary: Dict[str, Any],
    feature_importances: List[Dict[str, Any]],
    shap_global_importance: Optional[List[Dict[str, Any]]] = None,
    reports_dir: Optional[Union[str, Path]] = None,
) -> Dict[str, Path]:
    """Save machine-readable JSON metrics and readable Markdown evaluation + feature reports."""
    out_dir = Path(reports_dir) if reports_dir else ml_config.reports_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    json_path = out_dir / "evaluation_metrics.json"
    eval_md_path = out_dir / "model_evaluation_report.md"
    feat_md_path = out_dir / "feature_analysis_report.md"

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(evaluation_summary, f, indent=2, default=str)

    base = evaluation_summary["baseline_test"]
    raw_t = evaluation_summary["tuned_raw_test"]
    fin_t = evaluation_summary["final_test"]
    splits = evaluation_summary.get("splits", {})

    lines = [
        "# Stage 1 Model Evaluation Report — Lead Conversion XGBoost",
        "",
        f"**Model Version:** `{evaluation_summary.get('model_version', 'N/A')}`",
        f"**Split Strategy:** {evaluation_summary.get('split_strategy', 'Chronological CreatedDate split')}",
        f"**Calibration Method:** {evaluation_summary.get('calibration_method', 'none')}",
        "",
        "## 1. Chronological Dataset Splits",
        "",
        "| Split | Rows | Positive Rate | Date Range |",
        "| --- | ---: | ---: | --- |",
    ]
    for s_name, s_info in splits.items():
        lines.append(
            f"| {s_name} | {s_info.get('rows', 0):,} | {s_info.get('positive_rate', 0)*100:.2f}% | `{s_info.get('min_date', '')}` to `{s_info.get('max_date', '')}` |"
        )

    lines.extend([
        "",
        "## 2. Test Set Model Comparison (Unseen Future Period)",
        "",
        "| Metric | Baseline XGBoost | Tuned XGBoost (Raw) | Final Model |",
        "| --- | ---: | ---: | ---: |",
    ])
    metric_keys = [
        ("Accuracy", "accuracy"),
        ("Precision", "precision"),
        ("Recall", "recall"),
        ("F1-Score", "f1_score"),
        ("ROC-AUC", "roc_auc"),
        ("PR-AUC", "pr_auc"),
        ("Log Loss", "log_loss"),
        ("Brier Score", "brier_score"),
        ("ECE (10 bins)", "expected_calibration_error"),
    ]
    for label, key in metric_keys:
        lines.append(
            f"| {label} | {base.get(key, 0):.4f} | {raw_t.get(key, 0):.4f} | **{fin_t.get(key, 0):.4f}** |"
        )

    cm = fin_t.get("confusion_matrix", [[0, 0], [0, 0]])
    lines.extend([
        "",
        "## 3. Final Model Confusion Matrix (Threshold = 0.50)",
        "",
        "| Actual \\ Predicted | Not Converted (0) | Converted (1) |",
        "| --- | ---: | ---: |",
        f"| **Not Converted (0)** | {cm[0][0]:,} | {cm[0][1]:,} |",
        f"| **Converted (1)** | {cm[1][0]:,} | {cm[1][1]:,} |",
        "",
        "### Classification Report",
        "",
        "```text",
        fin_t.get("classification_report_text", "").strip(),
        "```",
        "",
        "## 4. Calibration Diagnostics (10 Uniform Bins)",
        "",
        "| Mean Predicted Prob | Observed Positive Fraction |",
        "| ---: | ---: |",
    ])
    cal_bins = fin_t.get("calibration_bins", {})
    for pp, pt in zip(cal_bins.get("mean_predicted_prob", []), cal_bins.get("fraction_of_positives", [])):
        lines.append(f"| {pp:.4f} | {pt:.4f} |")

    lines.extend([
        "",
        "## 5. Generated Plots",
        "",
        "- `reports/ml/roc_curve.png`",
        "- `reports/ml/pr_curve.png`",
        "- `reports/ml/calibration_curve.png`",
        "- `reports/ml/feature_importance.png`",
        "- `reports/ml/shap_summary.png`",
        "- `reports/ml/shap_bar_importance.png`",
    ])

    with open(eval_md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    # Feature Analysis Report
    feat_lines = [
        "# Stage 1 Feature Engineering & Attribution Analysis Report",
        "",
        f"**Model Version:** `{evaluation_summary.get('model_version', 'N/A')}`",
        "",
        "## 1. Top XGBoost Gain Feature Importances",
        "",
        "| Rank | Feature | Average Gain | Split Count |",
        "| ---: | --- | ---: | ---: |",
    ]
    for i, row in enumerate(feature_importances[:25], start=1):
        feat_lines.append(f"| {i} | `{row['feature']}` | {row['gain']:.4f} | {row['split_count']:,} |")

    if shap_global_importance:
        feat_lines.extend([
            "",
            "## 2. Global SHAP Importance (Mean |SHAP| in Log-Odds)",
            "",
            "> **Causal Disclaimer:** SHAP values quantify statistical model attributions conditional on correlated inputs and do **not** establish causal relationships.",
            "",
            "| Rank | Feature | Mean |SHAP| |",
            "| ---: | --- | ---: |",
        ])
        for i, row in enumerate(shap_global_importance[:25], start=1):
            feat_lines.append(f"| {i} | `{row['feature']}` | {row['mean_abs_shap']:.6f} |")

    with open(feat_md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(feat_lines) + "\n")

    return {"json": json_path, "evaluation_markdown": eval_md_path, "feature_markdown": feat_md_path}


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    parser = argparse.ArgumentParser(description="Evaluate a saved Stage 1 Lead Conversion model.")
    parser.add_argument("--version", type=str, default=None, help="Model version tag (defaults to latest)")
    parser.add_argument("--dataset-path", type=str, default=None, help="Path to Lead.parquet")
    parser.add_argument("--models-dir", type=str, default=None, help="Models directory")
    parser.add_argument("--reports-dir", type=str, default=None, help="Reports output directory")
    args = parser.parse_args()

    from app.ml.data_loader import load_lead_dataset
    from app.ml.model_manager import load_model_artifacts
    from app.ml.train import chronological_split

    artifacts = load_model_artifacts(version=args.version, models_dir=args.models_dir)
    df = load_lead_dataset(args.dataset_path)
    splits = chronological_split(df)
    test_df = splits["test"]

    X_test_trans = artifacts["preprocessing_pipeline"].transform(test_df)
    y_test = test_df[ml_config.target_column].astype(int).to_numpy()
    raw_prob = artifacts["model"].predict_proba(X_test_trans)[:, 1]
    if artifacts["calibrator"] is not None:
        final_prob = artifacts["calibrator"].predict_proba(raw_prob)
    else:
        final_prob = raw_prob

    metrics = compute_classification_metrics(y_test, final_prob)
    print(f"Evaluated Version: {artifacts['version']} on {len(test_df):,} chronological test rows")
    print(
        f"Accuracy={metrics['accuracy']:.4f} | Precision={metrics['precision']:.4f} | "
        f"Recall={metrics['recall']:.4f} | F1={metrics['f1_score']:.4f} | "
        f"ROC-AUC={metrics['roc_auc']:.4f} | PR-AUC={metrics['pr_auc']:.4f} | "
        f"LogLoss={metrics['log_loss']:.4f} | Brier={metrics['brier_score']:.4f}"
    )


if __name__ == "__main__":
    main()
