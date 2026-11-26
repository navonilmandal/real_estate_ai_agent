"""Isolated versioned candidate model manager under models/real_estate_lead_scoring/."""

import datetime
import json
from pathlib import Path
from typing import Any, Dict, Optional, Union

import joblib
import xgboost as xgb

from app.ml.real_estate.config import real_estate_ml_config


def save_real_estate_candidate(
    xgb_model: xgb.XGBClassifier,
    logistic_model: Any,
    preprocessing_pipeline: Any,
    feature_schema: Dict[str, Any],
    evaluation_metrics: Dict[str, Any],
    training_config: Dict[str, Any],
    dataset_fingerprint: str,
    version: Optional[str] = None,
    models_dir: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """
    Persist a real-estate candidate under `models/real_estate_lead_scoring/`.
    Never modifies Stage 1 `models/lead_scoring/` and always marks
    `approved_for_production = False` until explicit manual promotion.
    """
    base_dir = Path(models_dir) if models_dir else real_estate_ml_config.models_dir
    base_dir.mkdir(parents=True, exist_ok=True)

    ver = version or f"re_v_{datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d_%H%M%S')}"
    ver_dir = base_dir / ver
    if ver_dir.exists():
        i = 1
        while (base_dir / f"{ver}_{i}").exists():
            i += 1
        ver = f"{ver}_{i}"
        ver_dir = base_dir / ver

    ver_dir.mkdir(parents=True, exist_ok=False)

    xgb_path = ver_dir / "xgb_model.json"
    lr_path = ver_dir / "logistic_baseline.joblib"
    prep_path = ver_dir / "preprocessing_pipeline.joblib"
    schema_path = ver_dir / "feature_schema.json"
    metrics_path = ver_dir / "evaluation_metrics.json"
    cfg_path = ver_dir / "training_config.json"
    meta_path = ver_dir / "model_metadata.json"

    xgb_model.save_model(str(xgb_path))
    joblib.dump(logistic_model, lr_path, compress=3)
    joblib.dump(preprocessing_pipeline, prep_path, compress=3)

    with open(schema_path, "w", encoding="utf-8") as f:
        json.dump(feature_schema, f, indent=2, default=str)
    with open(metrics_path, "w", encoding="utf-8") as f:
        json.dump(evaluation_metrics, f, indent=2, default=str)
    with open(cfg_path, "w", encoding="utf-8") as f:
        json.dump(training_config, f, indent=2, default=str)

    metadata = {
        "model_name": "northstar_real_estate_lead_conversion",
        "model_version": ver,
        "model_status": "candidate_unpromoted",
        "approved_for_production": False,
        "training_timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "target_variable": real_estate_ml_config.primary_target,
        "dataset_fingerprint": dataset_fingerprint,
        "transformed_feature_count": len(feature_schema.get("transformed_feature_names", [])),
        "evaluation_metrics": evaluation_metrics,
    }
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2, default=str)

    reg_path = base_dir / "candidate_registry.json"
    registry: Dict[str, Any] = {"candidates": [], "approved_production_version": None}
    if reg_path.exists():
        try:
            with open(reg_path, "r", encoding="utf-8") as f:
                registry = json.load(f)
        except Exception:
            pass

    registry.setdefault("candidates", []).append(
        {
            "version": ver,
            "created_at_utc": metadata["training_timestamp_utc"],
            "approved_for_production": False,
            "artifact_dir": str(ver_dir),
            "xgb_test_roc_auc": evaluation_metrics.get("xgboost_test", {}).get("roc_auc"),
            "lr_test_roc_auc": evaluation_metrics.get("logistic_regression_test", {}).get("roc_auc"),
        }
    )
    registry["latest_candidate_version"] = ver

    with open(reg_path, "w", encoding="utf-8") as f:
        json.dump(registry, f, indent=2, default=str)

    return {
        "version": ver,
        "version_dir": ver_dir,
        "xgb_path": xgb_path,
        "prep_path": prep_path,
        "schema_path": schema_path,
        "meta_path": meta_path,
        "registry_path": reg_path,
    }


def load_real_estate_candidate(
    version: Optional[str] = None,
    models_dir: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    base_dir = Path(models_dir) if models_dir else real_estate_ml_config.models_dir
    reg_path = base_dir / "candidate_registry.json"
    if not version:
        if not reg_path.exists():
            raise FileNotFoundError(f"No real-estate candidate registry found at '{reg_path}'.")
        with open(reg_path, "r", encoding="utf-8") as f:
            reg = json.load(f)
        version = reg.get("latest_candidate_version")
        if not version:
            raise ValueError("Candidate registry has no 'latest_candidate_version'.")

    ver_dir = base_dir / version
    if not ver_dir.exists():
        raise FileNotFoundError(f"Real-estate candidate directory '{ver_dir}' not found.")

    xgb_model = xgb.XGBClassifier()
    xgb_model.load_model(str(ver_dir / "xgb_model.json"))
    prep = joblib.load(ver_dir / "preprocessing_pipeline.joblib")
    with open(ver_dir / "feature_schema.json", "r", encoding="utf-8") as f:
        schema = json.load(f)
    with open(ver_dir / "model_metadata.json", "r", encoding="utf-8") as f:
        meta = json.load(f)

    return {
        "version": version,
        "version_dir": ver_dir,
        "xgb_model": xgb_model,
        "preprocessing_pipeline": prep,
        "feature_schema": schema,
        "metadata": meta,
    }
