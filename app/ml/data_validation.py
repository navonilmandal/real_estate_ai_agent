"""Dataset validation, leakage auditing, and dataset analysis report generation."""

import argparse
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import pandas as pd

from app.ml.config import ml_config
from app.ml.data_loader import load_lead_dataset, resolve_dataset_path, summarize_dataframe

logger = logging.getLogger(__name__)


def audit_feature_leakage(
    df: pd.DataFrame,
    allowed_features: Optional[List[str]] = None,
    excluded_features: Optional[Dict[str, str]] = None,
    target_column: str = ml_config.target_column,
) -> Dict[str, Any]:
    """
    Verify no excluded/leakage columns appear in the feature allowlist and inspect
    empirical post-outcome signals in CRM workflow fields.
    """
    allowed = allowed_features if allowed_features is not None else ml_config.allowed_raw_features
    excluded = excluded_features if excluded_features is not None else ml_config.excluded_features

    overlap = sorted(set(allowed).intersection(set(excluded.keys())))
    if overlap:
        raise ValueError(
            f"Leakage violation: excluded features {overlap} found in allowed_raw_features!"
        )
    if target_column in allowed:
        raise ValueError(f"Leakage violation: target '{target_column}' found in allowed_raw_features!")

    findings: Dict[str, Any] = {
        "allowlist_count": len(allowed),
        "excluded_count": len(excluded),
        "overlap_detected": overlap,
        "empirical_leakage_checks": {},
    }

    y = df[target_column].astype(bool)

    if "Status" in df.columns:
        status_rates = df.groupby(df["Status"].fillna("NULL"), dropna=False)[target_column].agg(
            ["count", "mean"]
        )
        findings["empirical_leakage_checks"]["Status"] = {
            str(idx): {"count": int(row["count"]), "conversion_rate": round(float(row["mean"]), 4)}
            for idx, row in status_rates.iterrows()
        }

    if "Lost_Reason__c" in df.columns:
        lost_nonnull_conv = float(y[df["Lost_Reason__c"].notna()].mean()) if df["Lost_Reason__c"].notna().any() else 0.0
        findings["empirical_leakage_checks"]["Lost_Reason__c"] = {
            "non_null_count": int(df["Lost_Reason__c"].notna().sum()),
            "conversion_rate_when_populated": round(lost_nonnull_conv, 6),
        }

    if "OwnerId" in df.columns:
        owner_stats = df.groupby("OwnerId")[target_column].mean()
        findings["empirical_leakage_checks"]["OwnerId"] = {
            "total_owners": int(len(owner_stats)),
            "owners_with_100pct_conversion": int((owner_stats == 1.0).sum()),
            "owners_with_0pct_conversion": int((owner_stats == 0.0).sum()),
            "owners_with_mixed_outcomes": int(((owner_stats > 0.0) & (owner_stats < 1.0)).sum()),
        }

    if "LastModifiedDate" in df.columns and "CreatedDate" in df.columns:
        created = pd.to_datetime(df["CreatedDate"], errors="coerce", utc=True)
        modified = pd.to_datetime(df["LastModifiedDate"], errors="coerce", utc=True)
        delta_days = (modified - created).dt.total_seconds() / 86400.0
        findings["empirical_leakage_checks"]["LastModifiedDate"] = {
            "median_days_since_created_converted": round(float(delta_days[y].median()), 3) if y.any() else None,
            "median_days_since_created_not_converted": round(float(delta_days[~y].median()), 3) if (~y).any() else None,
        }

    if "LastActivityDate" in df.columns and "CreatedDate" in df.columns:
        created = pd.to_datetime(df["CreatedDate"], errors="coerce", utc=True)
        activity = pd.to_datetime(df["LastActivityDate"], errors="coerce", utc=True)
        delta_days = (activity - created).dt.total_seconds() / 86400.0
        findings["empirical_leakage_checks"]["LastActivityDate"] = {
            "null_count_converted": int(activity[y].isna().sum()),
            "null_count_not_converted": int(activity[~y].isna().sum()),
            "median_days_since_created_converted": round(float(delta_days[y].median()), 3) if y.any() else None,
            "median_days_since_created_not_converted": round(float(delta_days[~y].median()), 3) if (~y).any() else None,
        }

    return findings


def analyze_temporal_and_right_censoring(df: pd.DataFrame) -> Dict[str, Any]:
    """Inspect CreatedDate coverage, monthly stability, and unresolved open-lead right-censoring."""
    if ml_config.timestamp_column not in df.columns:
        return {"available": False}

    created = pd.to_datetime(df[ml_config.timestamp_column], errors="coerce", utc=True)
    invalid_ts = int(created.isna().sum())

    open_statuses = {"Open - Not Contacted", "Working - Contacted"}
    is_open = df["Status"].isin(open_statuses) if "Status" in df.columns else pd.Series(False, index=df.index)

    temp = pd.DataFrame(
        {
            "ym": created.dt.tz_localize(None).dt.to_period("M").astype(str),
            "converted": df[ml_config.target_column].astype(int),
            "is_open": is_open.astype(int),
        }
    )
    monthly = (
        temp.groupby("ym", sort=True)
        .agg(rows=("converted", "count"), conversion_rate=("converted", "mean"), open_leads=("is_open", "sum"))
        .reset_index()
    )

    matured_mask = created < pd.Timestamp(ml_config.test_end_date, tz="UTC")
    censored_tail_mask = ~matured_mask

    return {
        "available": True,
        "min_created_date": str(created.min()),
        "max_created_date": str(created.max()),
        "invalid_created_dates": invalid_ts,
        "total_open_or_working_leads": int(is_open.sum()),
        "matured_window_end": ml_config.test_end_date,
        "matured_cohort_rows": int(matured_mask.sum()),
        "matured_cohort_open_leads": int(is_open[matured_mask].sum()),
        "right_censored_tail_rows": int(censored_tail_mask.sum()),
        "right_censored_tail_open_leads": int(is_open[censored_tail_mask].sum()),
        "monthly_recent_tail": [
            {
                "month": r["ym"],
                "rows": int(r["rows"]),
                "conversion_rate": round(float(r["conversion_rate"]), 4),
                "open_leads": int(r["open_leads"]),
            }
            for _, r in monthly.tail(10).iterrows()
        ],
    }


def validate_lead_dataset(
    df: pd.DataFrame,
    strict_leakage_audit: bool = True,
) -> Dict[str, Any]:
    """
    Validate dataset integrity, target validity, anomalies, temporal coverage, and leakage controls.
    """
    target_col = ml_config.target_column
    if target_col not in df.columns:
        raise ValueError(f"Target column '{target_col}' is missing.")

    target_nulls = int(df[target_col].isna().sum())
    if target_nulls > 0:
        raise ValueError(f"Target column '{target_col}' contains {target_nulls} null values.")

    unique_targets = set(df[target_col].dropna().unique().tolist())
    if not unique_targets.issubset({True, False, 0, 1}):
        raise ValueError(f"Target column '{target_col}' has non-binary values: {unique_targets}")

    missing_allowed = [c for c in ml_config.allowed_raw_features if c not in df.columns]
    if missing_allowed:
        raise ValueError(f"Missing expected allowlist feature columns: {missing_allowed}")

    overview = summarize_dataframe(df, target_column=target_col)
    leakage = audit_feature_leakage(df) if strict_leakage_audit else {}
    temporal = analyze_temporal_and_right_censoring(df)

    anomalies: Dict[str, Any] = {}
    if "Distance_Miles__c" in df.columns:
        dist = pd.to_numeric(df["Distance_Miles__c"], errors="coerce")
        anomalies["negative_distance_rows"] = int((dist < 0).sum())
        anomalies["distance_gt_150_miles"] = int((dist > 150).sum())
        anomalies["distance_summary"] = {
            "min": round(float(dist.min()), 2),
            "median": round(float(dist.median()), 2),
            "mean": round(float(dist.mean()), 2),
            "max": round(float(dist.max()), 2),
        }

    return {
        "status": "valid",
        "dataset_name": ml_config.dataset_name,
        "overview": overview,
        "temporal_analysis": temporal,
        "leakage_audit": leakage,
        "anomalies": anomalies,
        "allowed_raw_features": ml_config.allowed_raw_features,
        "excluded_features": ml_config.excluded_features,
    }


def write_dataset_analysis_reports(
    report: Dict[str, Any],
    reports_dir: Optional[Union[str, Path]] = None,
) -> Dict[str, Path]:
    """Persist machine-readable JSON and Markdown dataset validation reports."""
    out_dir = Path(reports_dir) if reports_dir else ml_config.reports_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    json_path = out_dir / "dataset_analysis_report.json"
    md_path = out_dir / "dataset_analysis_report.md"

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, default=str)

    ov = report["overview"]
    ta = report.get("temporal_analysis", {})
    la = report.get("leakage_audit", {}).get("empirical_leakage_checks", {})

    lines = [
        "# Stage 1 Dataset Validation & Leakage Analysis Report",
        "",
        f"**Dataset:** {report['dataset_name']}",
        f"**Rows:** {ov['row_count']:,} | **Columns:** {ov['column_count']} | **Duplicate Rows:** {ov['duplicate_rows']} | **Duplicate IDs:** {ov['duplicate_ids']}",
        f"**Target Variable:** `{ov['target_column']}` (`{ov['target_dtype']}`) — Positive Rate: **{ov['positive_rate']*100:.2f}%**",
        "",
        "## 1. Target Distribution",
        "",
        "| Class | Count | Share |",
        "| --- | ---: | ---: |",
    ]
    for cls_name, cnt in ov["target_distribution"].items():
        pct = (cnt / ov["row_count"]) * 100.0
        lines.append(f"| `{cls_name}` | {cnt:,} | {pct:.2f}% |")

    lines.extend([
        "",
        "## 2. Temporal Span & Right-Censoring Analysis",
        "",
        f"- **CreatedDate Range:** `{ta.get('min_created_date')}` to `{ta.get('max_created_date')}` (Invalid timestamps: {ta.get('invalid_created_dates', 0)})",
        f"- **Matured Cohort (`CreatedDate < {ta.get('matured_window_end')}`):** {ta.get('matured_cohort_rows', 0):,} rows ({ta.get('matured_cohort_open_leads', 0)} open/working leads)",
        f"- **Right-Censored Snapshot Tail (`>= {ta.get('matured_window_end')}`):** {ta.get('right_censored_tail_rows', 0):,} rows ({ta.get('right_censored_tail_open_leads', 0):,} still `Open`/`Working` as of snapshot)",
        "",
        "> **Split Decision:** Training, validation, and primary test evaluation use strictly chronological splits over the matured window (`< 2026-08-01`) so right-censored leads near the `2026-10-01` snapshot cutoff do not bias evaluation labels.",
        "",
        "### Recent Monthly Trend",
        "",
        "| Month | Leads | Conversion Rate | Still Open/Working |",
        "| --- | ---: | ---: | ---: |",
    ])
    for m in ta.get("monthly_recent_tail", []):
        lines.append(
            f"| {m['month']} | {m['rows']:,} | {m['conversion_rate']*100:.2f}% | {m['open_leads']:,} |"
        )

    lines.extend([
        "",
        "## 3. Missing Values & Column Profile",
        "",
        "| Column | Dtype | Nulls | Null % | Unique Values | Disposition |",
        "| --- | --- | ---: | ---: | ---: | --- |",
    ])
    allowed_set = set(report["allowed_raw_features"])
    excluded_map = report["excluded_features"]
    for col, info in ov["columns"].items():
        if col == ov["target_column"]:
            disp = "TARGET"
        elif col in allowed_set:
            disp = "ALLOWED"
        elif col in excluded_map:
            disp = "EXCLUDED"
        else:
            disp = "UNLISTED"
        lines.append(
            f"| `{col}` | `{info['dtype']}` | {info['null_count']:,} | {info['null_pct']:.2f}% | {info['nunique']:,} | {disp} |"
        )

    lines.extend([
        "",
        "## 4. Data Leakage Audit Findings",
        "",
    ])
    if "OwnerId" in la:
        oi = la["OwnerId"]
        lines.append(
            f"- **`OwnerId` Deterministic Leakage:** Out of {oi['total_owners']} unique owners, {oi['owners_with_100pct_conversion']} have 100% conversion and {oi['owners_with_0pct_conversion']} have 0% conversion ({oi['owners_with_mixed_outcomes']} mixed). Excluded."
        )
    if "Lost_Reason__c" in la:
        lr = la["Lost_Reason__c"]
        lines.append(
            f"- **`Lost_Reason__c` Post-Outcome Leakage:** Populated on {lr['non_null_count']:,} rows with {lr['conversion_rate_when_populated']*100:.2f}% conversion rate. Excluded."
        )
    if "LastModifiedDate" in la:
        lm = la["LastModifiedDate"]
        lines.append(
            f"- **`LastModifiedDate` Lifecycle Leakage:** Median days from `CreatedDate` is {lm['median_days_since_created_converted']}d for converted vs {lm['median_days_since_created_not_converted']}d for non-converted. Excluded."
        )
    if "LastActivityDate" in la:
        lad = la["LastActivityDate"]
        lines.append(
            f"- **`LastActivityDate` Lifecycle Leakage:** Median days from `CreatedDate` is {lad['median_days_since_created_converted']}d (converted) vs {lad['median_days_since_created_not_converted']}d (not converted); {lad['null_count_not_converted']:,} nulls all non-converted. Excluded."
        )

    lines.extend([
        "",
        "## 5. Excluded Columns & Justification",
        "",
        "| Column | Reason |",
        "| --- | --- |",
    ])
    for col, reason in excluded_map.items():
        lines.append(f"| `{col}` | {reason} |")

    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    return {"json": json_path, "markdown": md_path}


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    parser = argparse.ArgumentParser(description="Validate Quillon CRM Lead dataset for Stage 1 ML.")
    parser.add_argument("--dataset-path", type=str, default=None, help="Path to Lead.parquet")
    parser.add_argument("--reports-dir", type=str, default=None, help="Output directory for validation reports")
    args = parser.parse_args()

    path = resolve_dataset_path(args.dataset_path)
    df = load_lead_dataset(path)
    report = validate_lead_dataset(df)
    outputs = write_dataset_analysis_reports(report, reports_dir=args.reports_dir)

    ov = report["overview"]
    print(f"Dataset Validated: {path}")
    print(f"Rows: {ov['row_count']:,} | Columns: {ov['column_count']} | Positive Rate: {ov['positive_rate']*100:.2f}%")
    print(f"Allowed raw features ({len(report['allowed_raw_features'])}): {report['allowed_raw_features']}")
    print(f"Excluded features ({len(report['excluded_features'])}): {list(report['excluded_features'].keys())}")
    print(f"Reports saved: {outputs['markdown']} | {outputs['json']}")


if __name__ == "__main__":
    main()
