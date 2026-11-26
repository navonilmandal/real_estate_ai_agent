"""Live Stage 2 Lead Conversion prediction, monitoring, persistence, and on-demand SHAP explanation service."""

import datetime
import json
import logging
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.db.database import SessionLocal
from app.db.models import (
    ChatMessageModel,
    FollowUpModel,
    HumanCallbackModel,
    LeadModel,
    LeadPredictionModel,
    SiteVisitBookingModel,
)
from app.db.prediction_repository import PredictionRepository
from app.ml.config import ml_config
from app.ml.explain import LeadConversionExplainer
from app.ml.live_feature_extractor import (
    extract_northstar_features,
    get_feature_mapping_report,
)
from app.ml.model_manager import load_model_artifacts
from app.ml.predict import LeadConversionPredictor

logger = logging.getLogger(__name__)

MODEL_LIMITATIONS: List[str] = [
    "Model trained on synthetic automotive CRM data (Quillon Auto Group Lead.parquet).",
    "Not yet calibrated or validated against real Northstar Gurugram real-estate conversions.",
    "Automotive-specific and US geographic features are intentionally left missing rather than fabricated.",
    "SHAP feature attributions reflect statistical model associations, not causal effects.",
]


class LeadPredictionService:
    """
    Singleton-friendly ML inference and monitoring service for Stage 2.

    - Loads registered Stage 1 model artifacts lazily once and reuses them.
    - Never retrains during application startup or live prediction.
    - Isolates prediction failures so core Northstar workflows never break.
    """

    def __init__(
        self,
        models_dir: Optional[Union[str, Path]] = None,
        version: Optional[str] = None,
    ) -> None:
        self._models_dir = Path(models_dir) if models_dir else ml_config.models_dir
        self._requested_version = version
        self._lock = threading.Lock()

        self._loaded: bool = False
        self._load_error: Optional[str] = None
        self._predictor: Optional[LeadConversionPredictor] = None
        self._explainer: Optional[LeadConversionExplainer] = None
        self._artifacts: Optional[Dict[str, Any]] = None
        self._schema_valid: bool = False

        # Monitoring counters
        self._prediction_count: int = 0
        self._prediction_failure_count: int = 0
        self._last_successful_prediction_at: Optional[str] = None
        self._last_failure_at: Optional[str] = None
        self._last_failure_message: Optional[str] = None

    def ensure_loaded(self, force_reload: bool = False) -> bool:
        """Load and validate Stage 1 artifacts once (thread-safe). Returns True if ready."""
        if self._loaded and not force_reload:
            return True

        with self._lock:
            if self._loaded and not force_reload:
                return True
            try:
                artifacts = load_model_artifacts(
                    version=self._requested_version,
                    models_dir=self._models_dir,
                )
                schema = artifacts.get("feature_schema", {})
                expected_cols = set(ml_config.allowed_raw_features)
                schema_cols = set(schema.get("allowed_raw_features", []))
                if not expected_cols.issubset(schema_cols):
                    missing = sorted(expected_cols - schema_cols)
                    raise ValueError(
                        f"Stage 1 feature_schema.json missing expected allowlist columns: {missing}"
                    )

                predictor = LeadConversionPredictor(
                    model=artifacts["model"],
                    preprocessing_pipeline=artifacts["preprocessing_pipeline"],
                    feature_schema=schema,
                    metadata=artifacts["metadata"],
                    calibrator=artifacts.get("calibrator"),
                )

                self._artifacts = artifacts
                self._predictor = predictor
                self._explainer = None  # Lazy-initialized only when SHAP explanation is requested
                self._schema_valid = True
                self._loaded = True
                self._load_error = None
                logger.info("Loaded Stage 1 Lead Scoring model version '%s'", predictor.version)
                return True
            except Exception as exc:
                self._loaded = False
                self._schema_valid = False
                self._predictor = None
                self._explainer = None
                self._load_error = str(exc)
                logger.error("Failed to load Stage 1 ML artifacts: %s", exc)
                return False

    def _get_explainer(self) -> LeadConversionExplainer:
        if not self.ensure_loaded():
            raise RuntimeError(f"ML model unavailable: {self._load_error}")
        with self._lock:
            if self._explainer is None:
                assert self._artifacts is not None
                feature_names = self._artifacts["feature_schema"].get("transformed_feature_names", [])
                self._explainer = LeadConversionExplainer(
                    model=self._artifacts["model"],
                    preprocessing_pipeline=self._artifacts["preprocessing_pipeline"],
                    feature_names=feature_names,
                    calibrator=self._artifacts.get("calibrator"),
                )
            return self._explainer

    def get_status(self) -> Dict[str, Any]:
        """Return model availability, version, schema validation, and monitoring metrics."""
        loaded = self.ensure_loaded()
        mapping_report = get_feature_mapping_report()
        meta = self._artifacts.get("metadata", {}) if self._artifacts else {}

        return {
            "model_loaded": loaded,
            "active_model_version": self._predictor.version if self._predictor else None,
            "model_status": "prototype",
            "prediction_label": "Prototype Lead Propensity Score",
            "prediction_type": "automotive_crm_derived_lead_propensity",
            "dataset_origin": meta.get("dataset_name", ml_config.dataset_name),
            "artifact_validation_status": "valid" if (loaded and self._schema_valid) else "unavailable",
            "load_error": self._load_error,
            "has_calibrator": bool(self._predictor and self._predictor.calibrator is not None),
            "prediction_count": self._prediction_count,
            "prediction_failure_count": self._prediction_failure_count,
            "last_successful_prediction_at": self._last_successful_prediction_at,
            "last_failure_at": self._last_failure_at,
            "last_failure_message": self._last_failure_message,
            "feature_mapping_availability": {
                "available_and_valid": mapping_report["available_and_semantically_valid_count"],
                "total_stage1_features": mapping_report["total_stage1_raw_features"],
                "coverage_ratio": mapping_report["coverage_ratio"],
            },
            "limitations": MODEL_LIMITATIONS,
        }

    def get_stage1_metrics(self) -> Dict[str, Any]:
        """Return saved Stage 1 evaluation metrics from the active registered model version."""
        if not self.ensure_loaded():
            raise RuntimeError(f"ML model unavailable: {self._load_error}")
        assert self._artifacts is not None
        return {
            "model_version": self._predictor.version if self._predictor else None,
            "model_status": "prototype",
            "dataset_origin": self._artifacts.get("metadata", {}).get("dataset_name", ml_config.dataset_name),
            "metrics": self._artifacts.get("metrics", {}),
            "limitations": MODEL_LIMITATIONS,
        }

    @staticmethod
    def _collect_behavioral_counts(db: Session, lead: LeadModel) -> Dict[str, int]:
        confirmed_bookings = (
            db.query(func.count(SiteVisitBookingModel.booking_id))
            .filter(
                SiteVisitBookingModel.session_id == lead.session_id,
                SiteVisitBookingModel.status == "confirmed",
            )
            .scalar()
            or 0
        )
        callbacks = (
            db.query(func.count(HumanCallbackModel.callback_id))
            .filter(HumanCallbackModel.session_id == lead.session_id)
            .scalar()
            or 0
        )
        followups = (
            db.query(func.count(FollowUpModel.followup_id))
            .filter(FollowUpModel.session_id == lead.session_id)
            .scalar()
            or 0
        )
        user_msgs = (
            db.query(func.count(ChatMessageModel.id))
            .filter(
                ChatMessageModel.session_id == lead.session_id,
                ChatMessageModel.sender == "user",
            )
            .scalar()
            or 0
        )
        return {
            "confirmed_bookings_count": int(confirmed_bookings),
            "callback_count": int(callbacks),
            "followup_count": int(followups),
            "user_message_count": int(user_msgs),
        }

    def predict_lead(
        self,
        lead: LeadModel,
        db: Optional[Session] = None,
        source: str = "manual_refresh",
        persist: bool = True,
        deduplicate: bool = True,
    ) -> Dict[str, Any]:
        """Score a Northstar lead using Stage 1 model and optionally persist to lead_predictions."""
        if not self.ensure_loaded():
            self._record_failure(f"ML model unavailable: {self._load_error}")
            raise RuntimeError(f"ML model unavailable: {self._load_error}")

        assert self._predictor is not None
        try:
            counts = self._collect_behavioral_counts(db, lead) if db is not None else {}
            extracted = extract_northstar_features(lead, behavioral_counts=counts)
            pred_res = self._predictor.predict_records(extracted["model_input"])[0]
            score = float(pred_res["conversion_probability"])
            score_pct = round(score * 100.0, 2)
            now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()

            feature_snapshot = {
                "model_input": extracted["model_input"],
                "northstar_context": extracted["northstar_context"],
                "availability_summary": extracted["availability_summary"],
            }

            saved_record: Optional[LeadPredictionModel] = None
            if persist and db is not None:
                saved_record = PredictionRepository.create_prediction(
                    db=db,
                    lead_id=lead.lead_id,
                    score=score,
                    model_version=self._predictor.version,
                    prediction_source=source,
                    feature_hash=extracted["feature_hash"],
                    feature_snapshot=feature_snapshot,
                    model_status="prototype",
                    prediction_type="automotive_crm_derived_lead_propensity",
                    prediction_label="Prototype Lead Propensity Score",
                    prediction_status="success",
                    deduplicate=deduplicate,
                )

            self._prediction_count += 1
            self._last_successful_prediction_at = now_iso

            return {
                "prediction_id": saved_record.prediction_id if saved_record else None,
                "lead_id": lead.lead_id,
                "score": round(score, 6),
                "score_percentage": score_pct,
                "model_version": self._predictor.version,
                "model_status": "prototype",
                "prediction_label": "Prototype Lead Propensity Score",
                "prediction_type": "automotive_crm_derived_lead_propensity",
                "prediction_status": "success",
                "prediction_source": source,
                "prediction_timestamp": (
                    saved_record.prediction_timestamp.replace(tzinfo=datetime.timezone.utc).isoformat()
                    if saved_record and saved_record.prediction_timestamp
                    else now_iso
                ),
                "feature_availability": extracted["availability_summary"],
                "northstar_context": extracted["northstar_context"],
                "limitations": MODEL_LIMITATIONS,
            }
        except Exception as exc:
            self._record_failure(str(exc))
            raise

    def predict_lead_by_id(
        self,
        db: Session,
        lead_id: str,
        source: str = "manual_refresh",
        persist: bool = True,
        deduplicate: bool = True,
    ) -> Optional[Dict[str, Any]]:
        """Fetch a lead by lead_id and run prediction; returns None if lead does not exist."""
        lead = db.query(LeadModel).filter(LeadModel.lead_id == lead_id).first()
        if not lead:
            return None
        return self.predict_lead(lead=lead, db=db, source=source, persist=persist, deduplicate=deduplicate)

    def explain_lead_prediction(
        self,
        db: Session,
        lead_id: str,
        top_k: int = 6,
    ) -> Optional[Dict[str, Any]]:
        """
        Compute (or return cached) SHAP feature attributions for a Northstar lead.
        Never executed automatically on routine chat/lead updates.
        """
        lead = db.query(LeadModel).filter(LeadModel.lead_id == lead_id).first()
        if not lead:
            return None

        if not self.ensure_loaded():
            raise RuntimeError(f"ML model unavailable: {self._load_error}")

        assert self._predictor is not None
        counts = self._collect_behavioral_counts(db, lead)
        extracted = extract_northstar_features(lead, behavioral_counts=counts)

        latest = PredictionRepository.get_latest_by_lead_id(db, lead_id)
        if (
            latest is not None
            and latest.model_version == self._predictor.version
            and latest.feature_hash == extracted["feature_hash"]
            and latest.explanation_summary
        ):
            try:
                cached = json.loads(latest.explanation_summary)
                cached["cached"] = True
                return cached
            except Exception:
                pass

        if latest is None or latest.feature_hash != extracted["feature_hash"] or latest.model_version != self._predictor.version:
            self.predict_lead(lead=lead, db=db, source="explanation_request", persist=True, deduplicate=True)
            latest = PredictionRepository.get_latest_by_lead_id(db, lead_id)

        explainer = self._get_explainer()
        raw_exp = explainer.explain_instance(extracted["model_input"], top_k=top_k)

        score_val = float(latest.score) if latest else float(raw_exp["predicted_probability"])
        explanation_payload: Dict[str, Any] = {
            "lead_id": lead_id,
            "prediction_id": latest.prediction_id if latest else None,
            "model_version": self._predictor.version,
            "model_status": "prototype",
            "prediction_label": "Prototype Lead Propensity Score",
            "score": round(score_val, 6),
            "score_percentage": round(score_val * 100.0, 2),
            "base_value_log_odds": raw_exp["base_value_log_odds"],
            "top_positive_factors": raw_exp["positive_contributors"],
            "top_negative_factors": raw_exp["negative_contributors"],
            "available_features_used": extracted["availability_summary"]["populated_features"],
            "unavailable_or_incompatible_features_count": extracted["availability_summary"]["missing_count"],
            "explanation_validity": "limited_cross_domain",
            "cached": False,
            "causal_disclaimer": "SHAP attributions reflect statistical model associations on synthetic automotive CRM data, not causal effects.",
            "limitations": MODEL_LIMITATIONS,
        }

        if latest is not None:
            PredictionRepository.update_explanation_summary(db, latest.prediction_id, explanation_payload)

        return explanation_payload

    def _record_failure(self, message: str) -> None:
        self._prediction_failure_count += 1
        self._last_failure_at = datetime.datetime.now(datetime.timezone.utc).isoformat()
        self._last_failure_message = message


# Default process-wide service instance (lazy load on first prediction/status call)
prediction_service = LeadPredictionService()


def safe_trigger_prediction(
    session_id: str,
    source: str = "lead_updated",
    db: Optional[Session] = None,
    service: Optional[LeadPredictionService] = None,
) -> Optional[Dict[str, Any]]:
    """
    Non-blocking, failure-isolated trigger called after meaningful lead mutations commit.
    Guarantees ML failures never disrupt lead creation, chat responses, or booking flows.
    """
    svc = service or prediction_service
    owns_session = db is None
    sess = db if db is not None else SessionLocal()
    try:
        lead = sess.query(LeadModel).filter(LeadModel.session_id == session_id).first()
        if not lead:
            return None
        return svc.predict_lead(lead=lead, db=sess, source=source, persist=True, deduplicate=True)
    except Exception as exc:
        logger.warning("Non-blocking ML prediction trigger failed (%s, session=%s): %s", source, session_id, exc)
        return None
    finally:
        if owns_session:
            sess.close()
