"""Repository for storing and retrieving lead propensity prediction history."""

import datetime
import json
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import asc, desc, func, nulls_last, or_
from sqlalchemy.orm import Session

from app.db.models import (
    LeadModel,
    LeadPredictionModel,
    SiteVisitBookingModel,
    WorkerModel,
    generate_prediction_id,
)


class PredictionRepository:
    """CRUD & history queries for `lead_predictions` table (no PII stored in snapshots)."""

    @staticmethod
    def get_latest_by_lead_id(db: Session, lead_id: str) -> Optional[LeadPredictionModel]:
        return (
            db.query(LeadPredictionModel)
            .filter(LeadPredictionModel.lead_id == lead_id)
            .order_by(LeadPredictionModel.prediction_timestamp.desc(), LeadPredictionModel.id.desc())
            .first()
        )

    @staticmethod
    def get_by_prediction_id(db: Session, prediction_id: str) -> Optional[LeadPredictionModel]:
        return (
            db.query(LeadPredictionModel)
            .filter(LeadPredictionModel.prediction_id == prediction_id)
            .first()
        )

    @staticmethod
    def get_history_by_lead_id(
        db: Session,
        lead_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> List[LeadPredictionModel]:
        return (
            db.query(LeadPredictionModel)
            .filter(LeadPredictionModel.lead_id == lead_id)
            .order_by(LeadPredictionModel.prediction_timestamp.desc(), LeadPredictionModel.id.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )

    @staticmethod
    def count_by_lead_id(db: Session, lead_id: str) -> int:
        return (
            db.query(func.count(LeadPredictionModel.id))
            .filter(LeadPredictionModel.lead_id == lead_id)
            .scalar()
            or 0
        )

    @staticmethod
    def list_predictions(
        db: Session,
        limit: int = 50,
        offset: int = 0,
        latest_only: bool = False,
    ) -> List[LeadPredictionModel]:
        if not latest_only:
            return (
                db.query(LeadPredictionModel)
                .order_by(LeadPredictionModel.prediction_timestamp.desc(), LeadPredictionModel.id.desc())
                .offset(offset)
                .limit(limit)
                .all()
            )

        subq = (
            db.query(
                LeadPredictionModel.lead_id,
                func.max(LeadPredictionModel.id).label("max_id"),
            )
            .group_by(LeadPredictionModel.lead_id)
            .subquery()
        )
        return (
            db.query(LeadPredictionModel)
            .join(subq, LeadPredictionModel.id == subq.c.max_id)
            .order_by(LeadPredictionModel.prediction_timestamp.desc(), LeadPredictionModel.id.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )

    @staticmethod
    def count_all(db: Session, latest_only: bool = False) -> int:
        if not latest_only:
            return db.query(func.count(LeadPredictionModel.id)).scalar() or 0
        return db.query(func.count(func.distinct(LeadPredictionModel.lead_id))).scalar() or 0

    @staticmethod
    def create_prediction(
        db: Session,
        lead_id: str,
        score: float,
        model_version: str,
        prediction_source: str = "manual_refresh",
        feature_hash: Optional[str] = None,
        feature_snapshot: Optional[Dict[str, Any]] = None,
        explanation_summary: Optional[Dict[str, Any]] = None,
        model_status: str = "prototype",
        prediction_type: str = "automotive_crm_derived_lead_propensity",
        prediction_label: str = "Prototype Lead Propensity Score",
        prediction_status: str = "success",
        deduplicate: bool = True,
    ) -> Optional[LeadPredictionModel]:
        """
        Persist a prediction for an existing lead.
        If `deduplicate=True` and the latest prediction already has identical
        `model_version`, `feature_hash`, and `prediction_source`, returns the existing
        record instead of inserting duplicates.
        """
        lead = db.query(LeadModel).filter(LeadModel.lead_id == lead_id).first()
        if not lead:
            return None

        if deduplicate and feature_hash:
            latest = PredictionRepository.get_latest_by_lead_id(db, lead_id)
            if (
                latest is not None
                and latest.model_version == model_version
                and latest.feature_hash == feature_hash
                and latest.prediction_source == prediction_source
            ):
                return latest

        now = datetime.datetime.utcnow()
        clamped_score = max(0.0, min(1.0, float(score)))
        record = LeadPredictionModel(
            prediction_id=generate_prediction_id(),
            lead_id=lead_id,
            score=round(clamped_score, 6),
            score_percentage=round(clamped_score * 100.0, 2),
            model_version=model_version,
            model_status=model_status,
            prediction_type=prediction_type,
            prediction_label=prediction_label,
            prediction_status=prediction_status,
            prediction_source=prediction_source,
            feature_hash=feature_hash,
            feature_snapshot=json.dumps(feature_snapshot, default=str) if feature_snapshot is not None else None,
            explanation_summary=json.dumps(explanation_summary, default=str) if explanation_summary is not None else None,
            prediction_timestamp=now,
            created_at=now,
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    @staticmethod
    def update_explanation_summary(
        db: Session,
        prediction_id: str,
        explanation_summary: Dict[str, Any],
    ) -> Optional[LeadPredictionModel]:
        record = PredictionRepository.get_by_prediction_id(db, prediction_id)
        if not record:
            return None
        record.explanation_summary = json.dumps(explanation_summary, default=str)
        db.commit()
        db.refresh(record)
        return record

    @staticmethod
    def list_leads_with_latest_predictions(
        db: Session,
        search: Optional[str] = None,
        status_filter: str = "all",
        sort_by: str = "updated_desc",
        limit: int = 20,
        offset: int = 0,
    ) -> Tuple[List[Dict[str, Any]], int]:
        """
        Return paginated Northstar leads left-joined with their latest Stage 2 prediction
        and assigned sales executive (if booked), supporting search, status filter, and sorting.
        """
        latest_subq = (
            db.query(
                LeadPredictionModel.lead_id.label("p_lead_id"),
                func.max(LeadPredictionModel.id).label("max_id"),
            )
            .group_by(LeadPredictionModel.lead_id)
            .subquery()
        )

        base_query = (
            db.query(LeadModel, LeadPredictionModel)
            .outerjoin(latest_subq, LeadModel.lead_id == latest_subq.c.p_lead_id)
            .outerjoin(LeadPredictionModel, LeadPredictionModel.id == latest_subq.c.max_id)
        )

        if search and search.strip():
            term = f"%{search.strip()}%"
            base_query = base_query.filter(
                or_(
                    LeadModel.lead_id.ilike(term),
                    LeadModel.name.ilike(term),
                )
            )

        if status_filter == "available":
            base_query = base_query.filter(LeadPredictionModel.id.isnot(None))
        elif status_filter == "unavailable":
            base_query = base_query.filter(LeadPredictionModel.id.is_(None))
        elif status_filter == "followup":
            base_query = base_query.filter(
                or_(
                    LeadModel.human_requested == True,
                    LeadModel.site_visit_status == "requested",
                    (LeadModel.site_visit_requested == True)
                    & or_(LeadModel.site_visit_status.is_(None), LeadModel.site_visit_status != "confirmed"),
                )
            )

        total = base_query.count()

        activity_ts = func.coalesce(
            LeadPredictionModel.prediction_timestamp,
            LeadModel.updated_at,
            LeadModel.created_at,
        )
        if sort_by == "score_desc":
            order_clauses = [nulls_last(desc(LeadPredictionModel.score)), desc(activity_ts)]
        elif sort_by == "score_asc":
            order_clauses = [nulls_last(asc(LeadPredictionModel.score)), desc(activity_ts)]
        elif sort_by == "updated_asc":
            order_clauses = [asc(activity_ts), asc(LeadModel.lead_id)]
        else:
            order_clauses = [desc(activity_ts), desc(LeadModel.lead_id)]

        rows = base_query.order_by(*order_clauses).offset(offset).limit(limit).all()

        # Fetch latest assigned sales executive for this page's leads in one lookup
        lead_ids = [lead.lead_id for lead, _ in rows]
        exec_map: Dict[str, str] = {}
        if lead_ids:
            bookings = (
                db.query(SiteVisitBookingModel.lead_id, WorkerModel.name)
                .join(WorkerModel, SiteVisitBookingModel.worker_id == WorkerModel.id)
                .filter(
                    SiteVisitBookingModel.lead_id.in_(lead_ids),
                    SiteVisitBookingModel.status != "cancelled",
                )
                .order_by(SiteVisitBookingModel.created_at.desc())
                .all()
            )
            for b_lead_id, w_name in bookings:
                if b_lead_id and b_lead_id not in exec_map:
                    exec_map[b_lead_id] = w_name

        items: List[Dict[str, Any]] = []
        for lead, pred in rows:
            needs_followup = bool(
                lead.human_requested
                or (lead.site_visit_status == "requested")
                or (lead.site_visit_requested and lead.site_visit_status != "confirmed")
            )
            if lead.opted_out:
                lead_status = "Opted Out"
            elif lead.site_visit_status == "confirmed":
                lead_status = "Site Visit Confirmed"
            elif lead.human_requested:
                lead_status = "Callback Requested"
            elif lead.site_visit_requested:
                lead_status = "Site Visit Requested"
            else:
                lead_status = f"{(lead.purchase_intent or 'exploring').replace('_', ' ').title()}"

            ts_iso: Optional[str] = None
            if pred and pred.prediction_timestamp:
                ts_iso = pred.prediction_timestamp.replace(tzinfo=datetime.timezone.utc).isoformat()
            elif lead.updated_at:
                ts_iso = lead.updated_at.replace(tzinfo=datetime.timezone.utc).isoformat()

            items.append(
                {
                    "lead_id": lead.lead_id,
                    "lead_name": lead.name or "Anonymous Inquiry",
                    "lead_status": lead_status,
                    "configuration": lead.configuration,
                    "budget": lead.budget,
                    "interest_level": lead.interest_level,
                    "site_visit_status": lead.site_visit_status,
                    "human_requested": bool(lead.human_requested),
                    "opted_out": bool(lead.opted_out),
                    "needs_followup": needs_followup,
                    "assigned_executive": exec_map.get(lead.lead_id) or "Unassigned",
                    "prediction_id": pred.prediction_id if pred else None,
                    "score": pred.score if pred else None,
                    "score_percentage": pred.score_percentage if pred else None,
                    "model_version": pred.model_version if pred else None,
                    "model_status": pred.model_status if pred else "prototype",
                    "prediction_label": pred.prediction_label if pred else "Prototype Lead Propensity Score",
                    "prediction_status": "available" if pred else "unavailable",
                    "prediction_source": pred.prediction_source if pred else None,
                    "prediction_timestamp": ts_iso,
                    "has_cached_explanation": bool(pred and pred.explanation_summary),
                }
            )

        return items, total
