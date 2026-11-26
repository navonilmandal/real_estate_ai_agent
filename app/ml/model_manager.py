"""Versioned model artifact persistence and loading under models/lead_scoring/."""

import datetime
import json
import logging
import platform
from pathlib import Path
from typing import Any, Dict, Optional, Tuple, Union

import joblib
import matplotlib
import numpy as np
import pandas as pd
import pyarrow
import sklearn
import xgboost as xgb

from app.ml.config import ml_config

logger = logging.getLogger(__name__)


def _collect_library_versions() -> Dict[str, str]:
    versions = {
        "python": platform.python_version(),
        "pandas": pd.__version__,
        "numpy": np.__version__,
        "pyarrow": pyarrow.__version__,
        "scikit-learn": sklearn.__version__,
        "xgboost": xgb.__version__,
        "joblib": joblib.__version__,
        "matplotlib": matplotlib.__version__,
    }
    try:
        import shap

        versions["shap"] = getattr(shap, "__version__", "installed")
    except ImportError:
        versions["shap"] = "not_installed"
    return versions


def generate_version_tag(prefix: str = "v") -> str:
    """Create a collision-safe UTC timestamp version identifier."""
    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d_%H%M%S")
    return f"{prefix}_{ts}"


def save_model_artifacts(
    model: xgb.XGBClassifier,
    preprocessing_pipeline: Any,
    feature_schema: Dict[str, Any],
    evaluation_metrics: Dict[str, Any],
    training_config: Dict[str, Any],
    metadata_extra: Optional[Dict[str, Any]] = None,
    calibrator: Any = None,
    version: Optional[str] = None,
    models_dir: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """
    Save all Stage 1 ML artifacts to a new versioned directory without overwriting
    existing production or historical model versions.
    """
    base_dir = Path(models_dir) if models_dir else ml_config.models_dir
    base_dir.mkdir(parents=True, exist_ok=True)

    ver = version or generate_version_tag()
    version_dir = base_dir / ver
    if version_dir.exists():
        # Append monotonic suffix rather than overwriting existing artifacts
        suffix = 1
        while (base_dir / f"{ver}_{suffix}").exists():
            suffix += 1
        ver = f"{ver}_{suffix}"
        version_dir = base_dir / ver

    version_dir.mkdir(parents=True, exist_ok=False)

    model_path = version_dir / "xgb_model.json"
    pipeline_path = version_dir / "preprocessing_pipeline.joblib"
    schema_path = version_dir / "feature_schema.json"
    metrics_path = version_dir / "evaluation_metrics.json"
    train_cfg_path = version_dir / "training_config.json"
    metadata_path = version_dir / "model_metadata.json"
    calibrator_path = version_dir / "calibrator.joblib"

    # Native XGBoost JSON serialization + joblib pipeline serialization
    model.save_model(str(model_path))
    joblib.dump(preprocessing_pipeline, pipeline_path, compress=3)

    if calibrator is not None:
        joblib.dump(calibrator, calibrator_path, compress=3)

    with open(schema_path, "w", encoding="utf-8") as f:
        json.dump(feature_schema, f, indent=2, default=str)

    with open(metrics_path, "w", encoding="utf-8") as f:
        json.dump(evaluation_metrics, f, indent=2, default=str)

    with open(train_cfg_path, "w", encoding="utf-8") as f:
        json.dump(training_config, f, indent=2, default=str)

    metadata: Dict[str, Any] = {
        "model_name": ml_config.model_name,
        "model_version": ver,
        "training_timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "dataset_name": ml_config.dataset_name,
        "target_variable": ml_config.target_column,
        "selected_raw_features": feature_schema.get("allowed_raw_features", []),
        "engineered_features": (
            feature_schema.get("numeric_engineered_features", [])
            + feature_schema.get("categorical_engineered_features", [])
        ),
        "transformed_feature_count": len(feature_schema.get("transformed_feature_names", [])),
        "excluded_features": feature_schema.get("excluded_features", ml_config.excluded_features),
        "has_calibrator": calibrator is not None,
        "library_versions": _collect_library_versions(),
        "evaluation_metrics": evaluation_metrics,
    }
    if metadata_extra:
        metadata.update(metadata_extra)

    with open(metadata_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2, default=str)

    # Update registry & latest manifest
    registry_path = base_dir / "registry.json"
    registry: Dict[str, Any] = {"versions": []}
    if registry_path.exists():
        try:
            with open(registry_path, "r", encoding="utf-8") as f:
                registry = json.load(f)
        except Exception:
            registry = {"versions": []}

    registry.setdefault("versions", []).append(
        {
            "version": ver,
            "created_at_utc": metadata["training_timestamp_utc"],
            "artifact_dir": str(version_dir),
            "test_roc_auc": evaluation_metrics.get("final_test", {}).get("roc_auc"),
            "test_pr_auc": evaluation_metrics.get("final_test", {}).get("pr_auc"),
            "test_brier_score": evaluation_metrics.get("final_test", {}).get("brier_score"),
        }
    )
    registry["latest_version"] = ver

    with open(registry_path, "w", encoding="utf-8") as f:
        json.dump(registry, f, indent=2, default=str)

    latest_manifest_path = base_dir / "latest_manifest.json"
    with open(latest_manifest_path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "latest_version": ver,
                "artifact_dir": str(version_dir),
                "updated_at_utc": metadata["training_timestamp_utc"],
            },
            f,
            indent=2,
        )

    logger.info("Saved Stage 1 model artifacts under '%s'", version_dir)
    return {
        "version": ver,
        "version_dir": version_dir,
        "model_path": model_path,
        "pipeline_path": pipeline_path,
        "calibrator_path": calibrator_path if calibrator is not None else None,
        "schema_path": schema_path,
        "metrics_path": metrics_path,
        "metadata_path": metadata_path,
        "training_config_path": train_cfg_path,
        "latest_manifest_path": latest_manifest_path,
    }


def resolve_version_dir(
    version: Optional[str] = None,
    models_dir: Optional[Union[str, Path]] = None,
) -> Path:
    """Resolve the artifact directory for a requested version or the latest registered version."""
    base_dir = Path(models_dir) if models_dir else ml_config.models_dir
    if version:
        target = base_dir / version
        if not target.exists():
            raise FileNotFoundError(f"Requested model version '{version}' not found under '{base_dir}'.")
        return target

    manifest_path = base_dir / "latest_manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(
            f"No trained model manifest found at '{manifest_path}'. Run `python -m app.ml.train` first."
        )

    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)
    latest_ver = manifest.get("latest_version")
    if not latest_ver:
        raise ValueError(f"Invalid manifest at '{manifest_path}': missing 'latest_version'.")

    target = base_dir / latest_ver
    if not target.exists():
        raise FileNotFoundError(f"Latest model directory '{target}' does not exist.")
    return target


def load_model_artifacts(
    version: Optional[str] = None,
    models_dir: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Load saved XGBoost model, preprocessing pipeline, optional calibrator, schema, and metadata."""
    version_dir = resolve_version_dir(version=version, models_dir=models_dir)

    model_path = version_dir / "xgb_model.json"
    pipeline_path = version_dir / "preprocessing_pipeline.joblib"
    schema_path = version_dir / "feature_schema.json"
    metadata_path = version_dir / "model_metadata.json"
    metrics_path = version_dir / "evaluation_metrics.json"
    calibrator_path = version_dir / "calibrator.joblib"

    for required in (model_path, pipeline_path, schema_path, metadata_path):
        if not required.exists():
            raise FileNotFoundError(f"Missing required artifact '{required}'.")

    model = xgb.XGBClassifier()
    model.load_model(str(model_path))
    pipeline = joblib.load(pipeline_path)
    calibrator = joblib.load(calibrator_path) if calibrator_path.exists() else None

    with open(schema_path, "r", encoding="utf-8") as f:
        feature_schema = json.load(f)
    with open(metadata_path, "r", encoding="utf-8") as f:
        metadata = json.load(f)
    metrics = {}
    if metrics_path.exists():
        with open(metrics_path, "r", encoding="utf-8") as f:
            metrics = json.load(f)

    return {
        "version_dir": version_dir,
        "version": metadata.get("model_version", version_dir.name),
        "model": model,
        "preprocessing_pipeline": pipeline,
        "calibrator": calibrator,
        "feature_schema": feature_schema,
        "metadata": metadata,
        "metrics": metrics,
    }
