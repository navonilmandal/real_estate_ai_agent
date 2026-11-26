"""Reusable dataset loader for Quillon CRM Lead Parquet data."""

import logging
from pathlib import Path
from typing import Any, Dict, Optional, Sequence, Union

import pandas as pd

from app.ml.config import ml_config

logger = logging.getLogger(__name__)


def resolve_dataset_path(dataset_path: Optional[Union[str, Path]] = None) -> Path:
    """Resolve configured dataset path without relying on hardcoded absolute paths."""
    if dataset_path is None:
        return Path(ml_config.dataset_path)
    return Path(dataset_path)


def load_lead_dataset(
    dataset_path: Optional[Union[str, Path]] = None,
    required_columns: Optional[Sequence[str]] = None,
    target_column: str = ml_config.target_column,
) -> pd.DataFrame:
    """
    Load the Lead Parquet dataset and perform baseline existence/schema checks.

    Raises:
        FileNotFoundError: If the Parquet file does not exist.
        ValueError: If the dataset is empty, unreadable, or missing required/target columns.
    """
    path = resolve_dataset_path(dataset_path)
    if not path.exists():
        raise FileNotFoundError(
            f"Lead dataset not found at '{path}'. Configure ML_LEAD_DATASET_PATH or pass --dataset-path."
        )
    if not path.is_file():
        raise ValueError(f"Configured dataset path '{path}' is not a file.")

    try:
        df = pd.read_parquet(path)
    except Exception as exc:
        raise ValueError(f"Failed to read Parquet dataset at '{path}': {exc}") from exc

    if df.empty:
        raise ValueError(f"Loaded dataset at '{path}' is empty (0 rows).")

    if target_column not in df.columns:
        raise ValueError(
            f"Expected target column '{target_column}' is missing from dataset columns: {list(df.columns)}"
        )

    if required_columns:
        missing_req = [c for c in required_columns if c not in df.columns]
        if missing_req:
            raise ValueError(f"Dataset is missing required columns: {missing_req}")

    if ml_config.timestamp_column in df.columns:
        df[ml_config.timestamp_column] = pd.to_datetime(
            df[ml_config.timestamp_column], errors="coerce", utc=True
        )

    logger.info("Loaded dataset from '%s' with shape %s", path, df.shape)
    return df


def summarize_dataframe(
    df: pd.DataFrame, target_column: str = ml_config.target_column
) -> Dict[str, Any]:
    """Return structural summary statistics for a loaded DataFrame."""
    null_counts = df.isna().sum()
    null_pcts = (df.isna().mean() * 100.0).round(2)

    columns_summary: Dict[str, Dict[str, Any]] = {}
    for col in df.columns:
        columns_summary[col] = {
            "dtype": str(df[col].dtype),
            "null_count": int(null_counts[col]),
            "null_pct": float(null_pcts[col]),
            "nunique": int(df[col].nunique(dropna=True)),
        }

    target_series = df[target_column]
    value_counts = {str(k): int(v) for k, v in target_series.value_counts(dropna=False).items()}
    positive_rate = float(pd.Series(target_series).astype(bool).mean()) if len(df) else 0.0

    duplicate_rows = int(df.duplicated().sum())
    duplicate_ids = int(df["Id"].duplicated().sum()) if "Id" in df.columns else None

    return {
        "row_count": int(df.shape[0]),
        "column_count": int(df.shape[1]),
        "duplicate_rows": duplicate_rows,
        "duplicate_ids": duplicate_ids,
        "target_column": target_column,
        "target_dtype": str(target_series.dtype),
        "target_distribution": value_counts,
        "positive_rate": round(positive_rate, 6),
        "columns": columns_summary,
    }
