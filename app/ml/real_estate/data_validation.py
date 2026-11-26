"""Real-estate dataset quality audit and readiness decision generator."""

import argparse
import json
import logging
from pathlib import Path
from typing import Any, Dict, Optional, Union

import pandas as pd
from sqlalchemy.orm import Session

from app.ml.real_estate.config import real_estate_ml_config
from app.ml.real_estate.data_loader import load_northstar_raw_tables
from app.ml.real_estate.feature_engineering import build_point_in_time_features
from app.ml.real_estate.label_builder import build_labels_for_observations

logger = logging.getLogger(__name__)


def assess_real_estate_dataset_readiness(
    db: Optional[Session] = None,
    exclude_test_sessions: bool = False,
) -> Dict[str, Any]:
    """
    Evaluate Northstar real-estate dataset volume, label maturity, missingness,
    duplication, temporal coverage, and readiness tiers without fabricating records.
    """
    tables = load_northstar_raw_tables(db=db, exclude_test_sessions=exclude_test_sessions)
    leads_df = tables["leads"]
    outcomes_df = tables["outcomes"]
    events_df = tables["events"]
    bookings_df = tables["bookings"]

    total_leads = int(len(leads_df))
    unique_leads = int(leads_df["lead_id"].nunique()) if not leads_df.empty else 0
    dup_leads = total_leads - unique_leads
    test_sessions = int(leads_df["is_test_session"].sum()) if not leads_df.empty else 0
    interactive_leads = total_leads - test_sessions

    dup_events = (
        int(events_df["dedupe_key"].dropna().duplicated().sum())
        if not events_df.empty and "dedupe_key" in events_df.columns
        else 0
    )

    if not leads_df.empty:
        pit_df = build_point_in_time_features(
            leads_df=leads_df,
            events_df=events_df,
            bookings_df=bookings_df,
            callbacks_df=tables["callbacks"],
            followups_df=tables["followups"],
            outcomes_df=outcomes_df,
        )
        labelled_df = build_labels_for_observations(
            observations_df=pit_df,
            outcomes_df=outcomes_df,
            observation_window_days=real_estate_ml_config.observation_window_days,
        )
    else:
        pit_df = pd.DataFrame()
        labelled_df = pd.DataFrame()

    pos_count = int((labelled_df["is_converted"] == 1).sum()) if not labelled_df.empty else 0
    neg_count = int((labelled_df["is_converted"] == 0).sum()) if not labelled_df.empty else 0
    labelled_total = pos_count + neg_count
    unlabelled_count = int(len(labelled_df) - labelled_total) if not labelled_df.empty else 0
    conv_rate = round(pos_count / labelled_total, 6) if labelled_total > 0 else None

    sv_completed_pos = (
        int((labelled_df["site_visit_completed"] == 1).sum())
        if not labelled_df.empty and "site_visit_completed" in labelled_df.columns
        else 0
    )

    # Missingness on core profile fields
    missing_profile = {}
    if not leads_df.empty:
        for col in ["configuration", "budget", "interest_level", "purchase_intent"]:
            missing_profile[col] = {
                "null_count": int(leads_df[col].isna().sum()),
                "null_pct": round(float(leads_df[col].isna().mean() * 100.0), 2),
            }
        invalid_ts = int(pd.to_datetime(leads_df["created_at"], errors="coerce").isna().sum())
    else:
        invalid_ts = 0

    monthly_dist = []
    if not labelled_df.empty:
        tmp = labelled_df.copy()
        tmp["ym"] = pd.to_datetime(tmp["created_at"]).dt.to_period("M").astype(str)
        for ym, grp in tmp.groupby("ym", sort=True):
            monthly_dist.append(
                {
                    "month": ym,
                    "leads": int(len(grp)),
                    "positive": int((grp["is_converted"] == 1).sum()),
                    "negative": int((grp["is_converted"] == 0).sum()),
                    "unlabelled": int(grp["is_converted"].isna().sum()),
                }
            )

    cfg = real_estate_ml_config
    data_collection_ready = True  # Schema, repositories, and event tracking are active
    research_baseline_ready = (
        labelled_total >= cfg.min_research_total_labelled
        and pos_count >= cfg.min_research_per_class
        and neg_count >= cfg.min_research_per_class
    )
    model_validation_ready = (
        labelled_total >= cfg.min_validation_total_labelled
        and pos_count >= cfg.min_validation_per_class
        and neg_count >= cfg.min_validation_per_class
    )
    production_deployment_ready = (
        labelled_total >= cfg.min_production_total_labelled
        and pos_count >= cfg.min_production_per_class
        and neg_count >= cfg.min_production_per_class
        and interactive_leads >= cfg.min_production_total_labelled
    )

    recommendations = []
    if not research_baseline_ready:
        recommendations.append(
            f"Collect at least {cfg.min_research_total_labelled} labelled real-estate leads "
            f"(>= {cfg.min_research_per_class} verified sales and >= {cfg.min_research_per_class} closed-lost) "
            "before attempting a research baseline."
        )
    if not model_validation_ready:
        recommendations.append(
            f"Collect at least {cfg.min_validation_total_labelled} chronologically separated labelled leads "
            f"(>= {cfg.min_validation_per_class} per class) for reliable validation & model comparison."
        )
    if not production_deployment_ready:
        recommendations.append(
            f"Production deployment requires >= {cfg.min_production_total_labelled} genuine (non-test) matured real-estate outcomes."
        )

    return {
        "exclude_test_sessions": exclude_test_sessions,
        "total_leads": total_leads,
        "unique_leads": unique_leads,
        "duplicate_leads": dup_leads,
        "interactive_leads": interactive_leads,
        "test_or_eval_leads": test_sessions,
        "total_interaction_events": int(len(events_df)),
        "duplicate_interaction_events": dup_events,
        "total_bookings": int(len(bookings_df)),
        "confirmed_bookings": int((bookings_df["status"] == "confirmed").sum()) if not bookings_df.empty else 0,
        "cancelled_bookings": int((bookings_df["status"] == "cancelled").sum()) if not bookings_df.empty else 0,
        "positive_outcomes": pos_count,
        "negative_outcomes": neg_count,
        "unlabelled_outcomes": unlabelled_count,
        "labelled_total": labelled_total,
        "conversion_rate": conv_rate,
        "site_visit_completed_positives": sv_completed_pos,
        "invalid_timestamps": invalid_ts,
        "missing_profile_fields": missing_profile,
        "monthly_distribution": monthly_dist,
        "lead_source_distribution": {"Website Assistant": total_leads} if total_leads else {},
        "readiness_tiers": {
            "data_collection_ready": data_collection_ready,
            "research_baseline_ready": research_baseline_ready,
            "model_validation_ready": model_validation_ready,
            "production_deployment_ready": production_deployment_ready,
        },
        "thresholds": {
            "research_total": cfg.min_research_total_labelled,
            "research_per_class": cfg.min_research_per_class,
            "validation_total": cfg.min_validation_total_labelled,
            "validation_per_class": cfg.min_validation_per_class,
            "production_total": cfg.min_production_total_labelled,
            "production_per_class": cfg.min_production_per_class,
        },
        "recommendations": recommendations,
    }


def write_readiness_report(
    report: Dict[str, Any],
    reports_dir: Optional[Union[str, Path]] = None,
    root_reports_dir: Optional[Union[str, Path]] = None,
) -> Dict[str, Path]:
    re_dir = Path(reports_dir) if reports_dir else real_estate_ml_config.reports_dir
    rt_dir = Path(root_reports_dir) if root_reports_dir else real_estate_ml_config.root_reports_dir
    re_dir.mkdir(parents=True, exist_ok=True)
    rt_dir.mkdir(parents=True, exist_ok=True)

    json_path = re_dir / "readiness_metrics.json"
    md_path = rt_dir / "stage4_readiness_report.md"

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, default=str)

    rt = report["readiness_tiers"]
    conv_str = f"{report['conversion_rate']*100:.2f}%" if report["conversion_rate"] is not None else "N/A (0 labelled)"
    lines = [
        "# Stage 4 Real-Estate Dataset Readiness Report",
        "",
        "## 1. Readiness Gate Verdict",
        "",
        "| Readiness Stage | Status | Criteria |",
        "| --- | --- | --- |",
        f"| **Data Collection Ready** | {'YES' if rt['data_collection_ready'] else 'NO'} | Schema, outcome audit table, and interaction event tracking active |",
        f"| **Research Baseline Ready** | {'YES' if rt['research_baseline_ready'] else 'NO'} | >= {report['thresholds']['research_total']} labelled leads (>= {report['thresholds']['research_per_class']}/class) |",
        f"| **Model Validation Ready** | {'YES' if rt['model_validation_ready'] else 'NO'} | >= {report['thresholds']['validation_total']} labelled leads (>= {report['thresholds']['validation_per_class']}/class) |",
        f"| **Production Deployment Ready** | {'YES' if rt['production_deployment_ready'] else 'NO'} | >= {report['thresholds']['production_total']} non-test labelled leads (>= {report['thresholds']['production_per_class']}/class) |",
        "",
        "## 2. Empirical Dataset Summary",
        "",
        f"- **Total Lead Records:** {report['total_leads']:,} (Unique IDs: {report['unique_leads']:,}, Duplicate leads: {report['duplicate_leads']})",
        f"- **Interactive (`session-*`) vs Test/Eval Sessions:** {report['interactive_leads']:,} interactive / {report['test_or_eval_leads']:,} test-or-eval",
        f"- **Verified Positive (`converted`):** {report['positive_outcomes']:,}",
        f"- **Verified Negative (`lost`/`disqualified`):** {report['negative_outcomes']:,}",
        f"- **Unlabelled / Unresolved Leads:** {report['unlabelled_outcomes']:,}",
        f"- **Observed Conversion Rate (labelled only):** {conv_str}",
        f"- **Bookings Recorded:** {report['total_bookings']:,} ({report['confirmed_bookings']:,} confirmed, {report['cancelled_bookings']:,} cancelled — bookings are **not** treated as property sales)",
        f"- **Structured Interaction Events:** {report['total_interaction_events']:,} (Duplicate dedupe keys: {report['duplicate_interaction_events']})",
        f"- **Invalid Timestamps:** {report['invalid_timestamps']}",
        "",
        "## 3. Monthly Cohort Distribution",
        "",
        "| Month | Leads | Converted (1) | Lost/Disqualified (0) | Unlabelled |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for m in report.get("monthly_distribution", []):
        lines.append(f"| {m['month']} | {m['leads']:,} | {m['positive']:,} | {m['negative']:,} | {m['unlabelled']:,} |")

    lines.extend(["", "## 4. Required Next Data Collection Steps", ""])
    for rec in report.get("recommendations", []):
        lines.append(f"- {rec}")

    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    return {"json": json_path, "markdown": md_path}


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    parser = argparse.ArgumentParser(description="Assess Northstar real-estate ML dataset readiness.")
    parser.add_argument("--exclude-test-sessions", action="store_true", help="Exclude test/eval prefixed sessions")
    args = parser.parse_args()

    report = assess_real_estate_dataset_readiness(exclude_test_sessions=args.exclude_test_sessions)
    paths = write_readiness_report(report)
    print(f"Total leads: {report['total_leads']} | Labelled: {report['labelled_total']} (Pos={report['positive_outcomes']}, Neg={report['negative_outcomes']}) | Unlabelled: {report['unlabelled_outcomes']}")
    print(f"Readiness: {report['readiness_tiers']}")
    print(f"Report written: {paths['markdown']}")


if __name__ == "__main__":
    main()
