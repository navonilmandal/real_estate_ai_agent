"""Admin-only APIs for recording audited real-estate lead outcomes and checking ML dataset readiness."""

import datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.auth import get_current_admin
from app.db.database import get_db
from app.db.models import AdminUserModel, LeadModel, LeadOutcomeModel
from app.db.outcome_repository import CONTROLLED_OUTCOME_TYPES, OutcomeRepository
from app.ml.real_estate.data_validation import assess_real_estate_dataset_readiness

router = APIRouter(prefix="/api/admin", tags=["Admin Real-Estate Outcomes"])


class OutcomeCreateRequest(BaseModel):
    outcome_type: str = Field(..., description=f"Controlled outcome type: {CONTROLLED_OUTCOME_TYPES}")
    outcome_date: Optional[datetime.datetime] = None
    source: str = Field(default="admin_manual")
    notes: Optional[str] = Field(default=None, max_length=1000)


class OutcomeCorrectionRequest(BaseModel):
    new_outcome_type: str = Field(..., description=f"Replacement controlled outcome type: {CONTROLLED_OUTCOME_TYPES}")
    new_outcome_date: Optional[datetime.datetime] = None
    notes: Optional[str] = Field(default=None, max_length=1000)


def _serialize_outcome(record: LeadOutcomeModel) -> Dict[str, Any]:
    return {
        "outcome_id": record.outcome_id,
        "lead_id": record.lead_id,
        "outcome_type": record.outcome_type,
        "outcome_status": record.outcome_status,
        "is_verified_sale": bool(record.is_verified_sale),
        "outcome_date": record.outcome_date.replace(tzinfo=datetime.timezone.utc).isoformat()
        if record.outcome_date
        else None,
        "recorded_at": record.recorded_at.replace(tzinfo=datetime.timezone.utc).isoformat()
        if record.recorded_at
        else None,
        "recorded_by": record.recorded_by,
        "source": record.source,
        "notes": record.notes,
        "supersedes_outcome_id": record.supersedes_outcome_id,
    }


@router.post("/leads/{lead_id}/outcomes", status_code=status.HTTP_201_CREATED)
def record_lead_outcome(
    lead_id: str,
    req: OutcomeCreateRequest,
    db: Session = Depends(get_db),
    admin: AdminUserModel = Depends(get_current_admin),
) -> Dict[str, Any]:
    """Record a controlled real-estate funnel outcome for an existing lead."""
    try:
        record = OutcomeRepository.record_outcome(
            db=db,
            lead_id=lead_id,
            outcome_type=req.outcome_type,
            recorded_by=admin.username,
            outcome_date=req.outcome_date,
            source=req.source,
            notes=req.notes,
        )
        return _serialize_outcome(record)
    except ValueError as exc:
        msg = str(exc)
        code = status.HTTP_404_NOT_FOUND if "does not exist" in msg else status.HTTP_400_BAD_REQUEST
        raise HTTPException(status_code=code, detail=msg)


@router.get("/leads/{lead_id}/outcomes")
def list_lead_outcomes(
    lead_id: str,
    active_only: bool = False,
    db: Session = Depends(get_db),
    admin: AdminUserModel = Depends(get_current_admin),
) -> Dict[str, Any]:
    """Return full audited outcome history (including superseded corrections) for a lead."""
    lead = db.query(LeadModel).filter(LeadModel.lead_id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Lead '{lead_id}' not found.")

    rows = OutcomeRepository.get_outcomes_for_lead(db, lead_id=lead_id, active_only=active_only)
    return {
        "lead_id": lead_id,
        "total": len(rows),
        "outcomes": [_serialize_outcome(r) for r in rows],
    }


@router.patch("/outcomes/{outcome_id}/correct")
def correct_lead_outcome(
    outcome_id: str,
    req: OutcomeCorrectionRequest,
    db: Session = Depends(get_db),
    admin: AdminUserModel = Depends(get_current_admin),
) -> Dict[str, Any]:
    """Supersede an incorrect outcome record with an audit-trailed replacement."""
    try:
        replacement = OutcomeRepository.correct_outcome(
            db=db,
            outcome_id=outcome_id,
            new_outcome_type=req.new_outcome_type,
            recorded_by=admin.username,
            new_outcome_date=req.new_outcome_date,
            notes=req.notes,
        )
        return _serialize_outcome(replacement)
    except ValueError as exc:
        msg = str(exc)
        code = status.HTTP_404_NOT_FOUND if "not found" in msg else status.HTTP_400_BAD_REQUEST
        raise HTTPException(status_code=code, detail=msg)


@router.get("/ml/real-estate/readiness")
def get_real_estate_dataset_readiness(
    exclude_test_sessions: bool = True,
    db: Session = Depends(get_db),
    admin: AdminUserModel = Depends(get_current_admin),
) -> Dict[str, Any]:
    """Return live Northstar real-estate dataset readiness and outcome availability metrics."""
    return assess_real_estate_dataset_readiness(db=db, exclude_test_sessions=exclude_test_sessions)
