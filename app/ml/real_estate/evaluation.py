"""Evaluation & comparison reports for Stage 4 Real-Estate Lead Conversion models."""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.calibration import calibration_curve
from sklearn.metrics import roc_auc_score, roc_curve

from app.ml.evaluation import compute_classification_metrics, extract_xgboost_feature_importance
from app.ml.real_estate.config import real_estate_ml_config


def write_insufficient_data_evaluation_report(
    readiness_report: Dict[str, Any],
    reports_dir: Optional[Union[str, Path]] = None,
) -> Path:
    out_dir = Path(reports_dir) if reports_dir else real_estate_ml_config.reports_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    md_path = out_dir / "model_evaluation.md"

    lines = [
        "# Stage 4 Real-Estate Model Evaluation Report",
        "",
        "**Status:** Training skipped — dataset readiness criteria not met.",
        "",
        "## 1. Dataset Readiness Findings",
        "",
        f"- **Total Lead Records:** {readiness_report['total_leads']:,} ({readiness_report['interactive_leads']:,} interactive / {readiness_report['test_or_eval_leads']:,} test-or-eval)",
        f"- **Verified Positive (`converted`):** {readiness_report['positive_outcomes']:,}",
        f"- **Verified Negative (`lost`/`disqualified`):** {readiness_report['negative_outcomes']:,}",
        f"- **Unlabelled / Unresolved Leads:** {readiness_report['unlabelled_outcomes']:,}",
        f"- **Research Baseline Ready:** {readiness_report['readiness_tiers']['research_baseline_ready']}",
        f"- **Model Validation Ready:** {readiness_report['readiness_tiers']['model_validation_ready']}",
        "",
        "## 2. Why No Candidate Model Was Trained",
        "",
        "Per strict ML governance rules, unresolved inquiries and uncompleted site visit bookings are **never** treated as negative or positive sales conversions, and no synthetic real-estate labels are fabricated.",
        "",
        "## 3. Recommended Next Steps",
        "",
    ]
    for rec in readiness_report.get("recommendations", []):
        lines.append(f"- {rec}")

    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return md_path


def evaluate_and_report_candidates(
    y_test: np.ndarray,
    dummy_prob: np.ndarray,
    lr_prob: np.ndarray,
    xgb_prob: np.ndarray,
    xgb_model: Any,
    feature_names: List[str],
    split_summary: Dict[str, Any],
    candidate_version: str,
    reports_dir: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    out_dir = Path(reports_dir) if reports_dir else real_estate_ml_config.reports_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    dummy_m = compute_classification_metrics(y_test, dummy_prob)
    lr_m = compute_classification_metrics(y_test, lr_prob)
    xgb_m = compute_classification_metrics(y_test, xgb_prob)
    feat_imps = extract_xgboost_feature_importance(xgb_model, feature_names, top_n=20)

    # Plot ROC + Calibration comparison if both classes exist in y_test
    if len(np.unique(y_test)) > 1:
        plt.figure(figsize=(7, 5))
        for label, probs in [
            ("Dummy Prior", dummy_prob),
            ("Logistic Regression", lr_prob),
            ("XGBoost", xgb_prob),
        ]:
            fpr, tpr, _ = roc_curve(y_test, probs)
            plt.plot(fpr, tpr, label=f"{label} (AUC={roc_auc_score(y_test, probs):.3f})")
        plt.plot([0, 1], [0, 1], "k:", alpha=0.6)
        plt.xlabel("False Positive Rate")
        plt.ylabel("True Positive Rate")
        plt.title("Real-Estate Candidate ROC Comparison")
        plt.legend(loc="lower right")
        plt.tight_layout()
        plt.savefig(out_dir / "re_roc_comparison.png", dpi=150)
        plt.close()

        plt.figure(figsize=(7, 5))
        for label, probs in [("Logistic Regression", lr_prob), ("XGBoost", xgb_prob)]:
            pt, pp = calibration_curve(y_test, np.clip(probs, 1e-6, 1 - 1e-6), n_bins=5, strategy="uniform")
            plt.plot(pp, pt, "o-", label=label)
        plt.plot([0, 1], [0, 1], "k:", label="Perfect Calibration")
        plt.xlabel("Mean Predicted Probability")
        plt.ylabel("Observed Conversion Rate")
        plt.title("Real-Estate Candidate Calibration")
        plt.legend(loc="upper left")
        plt.tight_layout()
        plt.savefig(out_dir / "re_calibration.png", dpi=150)
        plt.close()

    summary = {
        "candidate_version": candidate_version,
        "splits": split_summary,
        "dummy_baseline_test": dummy_m,
        "logistic_regression_test": lr_m,
        "xgboost_test": xgb_m,
        "top_features": feat_imps,
    }

    with open(out_dir / "evaluation_metrics.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, default=str)

    md_lines = [
        "# Stage 4 Real-Estate Model Evaluation Report",
        "",
        f"**Candidate Version:** `{candidate_version}` (Unpromoted — requires validation & explicit approval)",
        f"**Target:** `{real_estate_ml_config.primary_target}` (`converted` verified sales vs `lost`/`disqualified`)",
        "",
        "## 1. Chronological Splits",
        "",
        "| Split | Rows | Positive Rate |",
        "| --- | ---: | ---: |",
    ]
    for k, v in split_summary.items():
        md_lines.append(f"| {k} | {v['rows']:,} | {v['positive_rate']*100:.2f}% |")

    md_lines.extend([
        "",
        "## 2. Test Model Comparison (Dummy vs Logistic Regression vs XGBoost)",
        "",
        "| Metric | Dummy Prior | Logistic Regression | XGBoost |",
        "| --- | ---: | ---: | ---: |",
    ])
    for lbl, key in [
        ("Accuracy", "accuracy"),
        ("Precision", "precision"),
        ("Recall", "recall"),
        ("F1-Score", "f1_score"),
        ("ROC-AUC", "roc_auc"),
        ("PR-AUC", "pr_auc"),
        ("Log Loss", "log_loss"),
        ("Brier Score", "brier_score"),
    ]:
        md_lines.append(f"| {lbl} | {dummy_m[key]:.4f} | {lr_m[key]:.4f} | **{xgb_m[key]:.4f}** |")

    cm = xgb_m["confusion_matrix"]
    md_lines.extend([
        "",
        "## 3. XGBoost Confusion Matrix (Threshold = 0.50)",
        "",
        "| Actual \\ Predicted | 0 | 1 |",
        "| --- | ---: | ---: |",
        f"| **0** | {cm[0][0]:,} | {cm[0][1]:,} |",
        f"| **1** | {cm[1][0]:,} | {cm[1][1]:,} |",
        "",
        "## 4. Top Real-Estate Features (XGBoost Gain)",
        "",
        "| Rank | Feature | Gain |",
        "| ---: | --- | ---: |",
    ])
    for idx, f_row in enumerate(feat_imps[:15], start=1):
        md_lines.append(f"| {idx} | `{f_row['feature']}` | {f_row['gain']:.4f} |")

    with open(out_dir / "model_evaluation.md", "w", encoding="utf-8") as f:
        f.write("\n".join(md_lines) + "\n")

    return summary
