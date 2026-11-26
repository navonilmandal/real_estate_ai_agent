"""Admin-only API endpoints for Stage 2 Lead Propensity Prediction, History, and SHAP Explanations."""

import datetime
import json
import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.auth import get_current_admin
from app.db.database import get_db
from app.db.models import AdminUserModel, LeadModel, LeadPredictionModel
from app.db.prediction_repository import PredictionRepository
from app.ml.live_feature_extractor import get_feature_mapping_report
from app.ml.prediction_service import MODEL_LIMITATIONS, prediction_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/admin", tags=["Admin ML Lead Scoring"])


def _serialize_prediction(record: LeadPredictionModel, include_snapshot: bool = False) -> Dict[str, Any]:
    """Serialize a LeadPredictionModel without exposing customer PII."""
    snapshot_obj: Optional[Dict[str, Any]] = None
    if include_snapshot and record.feature_snapshot:
        try:
            snapshot_obj = json.loads(record.feature_snapshot)
        except Exception:
            snapshot_obj = None

    ts = record.prediction_timestamp
    ts_iso = ts.replace(tzinfo=datetime.timezone.utc).isoformat() if ts else None

    payload: Dict[str, Any] = {
        "prediction_id": record.prediction_id,
        "lead_id": record.lead_id,
        "score": record.score,
        "score_percentage": record.score_percentage,
        "model_version": record.model_version,
        "model_status": record.model_status,
        "prediction_label": record.prediction_label,
        "prediction_type": record.prediction_type,
        "prediction_status": record.prediction_status,
        "prediction_source": record.prediction_source,
        "prediction_timestamp": ts_iso,
        "has_cached_explanation": bool(record.explanation_summary),
        "limitations": MODEL_LIMITATIONS,
    }
    if include_snapshot:
        payload["feature_snapshot"] = snapshot_obj
    return payload


@router.get("/ml/status")
def get_ml_status(admin: AdminUserModel = Depends(get_current_admin)) -> Dict[str, Any]:
    """Return active Stage 1 model loading status, dataset origin, monitoring counts, and limitations."""
    return prediction_service.get_status()


@router.get("/ml/feature-mapping")
def get_ml_feature_mapping(admin: AdminUserModel = Depends(get_current_admin)) -> Dict[str, Any]:
    """Return the documented Stage 1 <-> Northstar feature mapping and availability report."""
    return get_feature_mapping_report()


@router.get("/ml/metrics")
def get_ml_metrics(admin: AdminUserModel = Depends(get_current_admin)) -> Dict[str, Any]:
    """Return saved Stage 1 evaluation metrics from the active model version."""
    try:
        return prediction_service.get_stage1_metrics()
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))


VALID_STATUS_FILTERS = {"all", "available", "unavailable", "followup"}
VALID_SORT_OPTIONS = {"updated_desc", "updated_asc", "score_desc", "score_asc"}


@router.get("/leads/predictions")
def list_lead_predictions(
    latest_only: bool = Query(True, description="If true, returns leads with their latest prediction."),
    search: Optional[str] = Query(None, max_length=100, description="Search by lead name or NS-L reference."),
    status_filter: str = Query("all", description="Filter: all, available, unavailable, followup"),
    sort_by: str = Query("updated_desc", description="Sort: updated_desc, updated_asc, score_desc, score_asc"),
    limit: int = Query(20, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    admin: AdminUserModel = Depends(get_current_admin),
) -> Dict[str, Any]:
    """Return paginated lead propensity prediction records for admin review (no PII or internal snapshots)."""
    if status_filter not in VALID_STATUS_FILTERS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid status_filter '{status_filter}'. Allowed: {sorted(VALID_STATUS_FILTERS)}",
        )
    if sort_by not in VALID_SORT_OPTIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid sort_by '{sort_by}'. Allowed: {sorted(VALID_SORT_OPTIONS)}",
        )

    if latest_only:
        items, total = PredictionRepository.list_leads_with_latest_predictions(
            db,
            search=search,
            status_filter=status_filter,
            sort_by=sort_by,
            limit=limit,
            offset=offset,
        )
        return {
            "total": total,
            "limit": limit,
            "offset": offset,
            "latest_only": True,
            "items": items,
        }

    rows = PredictionRepository.list_predictions(db, limit=limit, offset=offset, latest_only=False)
    total = PredictionRepository.count_all(db, latest_only=False)
    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "latest_only": False,
        "items": [_serialize_prediction(r, include_snapshot=False) for r in rows],
    }


@router.get("/leads/{lead_id}/prediction")
def get_latest_lead_prediction(
    lead_id: str,
    db: Session = Depends(get_db),
    admin: AdminUserModel = Depends(get_current_admin),
) -> Dict[str, Any]:
    """Return the latest stored prediction for a lead (auto-scores once if lead exists without history)."""
    lead = db.query(LeadModel).filter(LeadModel.lead_id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Lead '{lead_id}' not found.")

    latest = PredictionRepository.get_latest_by_lead_id(db, lead_id)
    if latest is None:
        try:
            res = prediction_service.predict_lead(
                lead=lead, db=db, source="admin_on_demand", persist=True, deduplicate=True
            )
            return res
        except RuntimeError as exc:
            raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))

    return _serialize_prediction(latest, include_snapshot=False)


@router.get("/leads/{lead_id}/prediction/history")
def get_lead_prediction_history(
    lead_id: str,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    admin: AdminUserModel = Depends(get_current_admin),
) -> Dict[str, Any]:
    """Return historical prediction entries for a given lead ordered newest first."""
    lead = db.query(LeadModel).filter(LeadModel.lead_id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Lead '{lead_id}' not found.")

    rows = PredictionRepository.get_history_by_lead_id(db, lead_id=lead_id, limit=limit, offset=offset)
    total = PredictionRepository.count_by_lead_id(db, lead_id=lead_id)
    return {
        "lead_id": lead_id,
        "total": total,
        "limit": limit,
        "offset": offset,
        "history": [_serialize_prediction(r, include_snapshot=False) for r in rows],
    }


@router.post("/leads/{lead_id}/prediction/refresh")
def refresh_lead_prediction(
    lead_id: str,
    db: Session = Depends(get_db),
    admin: AdminUserModel = Depends(get_current_admin),
) -> Dict[str, Any]:
    """Manually refresh and persist a fresh prototype propensity prediction for a lead."""
    lead = db.query(LeadModel).filter(LeadModel.lead_id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Lead '{lead_id}' not found.")

    try:
        return prediction_service.predict_lead(
            lead=lead,
            db=db,
            source="manual_refresh",
            persist=True,
            deduplicate=False,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))


@router.get("/leads/{lead_id}/prediction/explain")
def explain_lead_prediction_endpoint(
    lead_id: str,
    top_k: int = Query(6, ge=1, le=15),
    db: Session = Depends(get_db),
    admin: AdminUserModel = Depends(get_current_admin),
) -> Dict[str, Any]:
    """Generate or return a cached SHAP explanation for an individual lead prediction."""
    try:
        res = prediction_service.explain_lead_prediction(db=db, lead_id=lead_id, top_k=top_k)
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))

    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Lead '{lead_id}' not found.")
    return res
