"""Repository for audited real-estate lead outcome lifecycle tracking."""

import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.db.models import LeadModel, LeadOutcomeModel, generate_outcome_id


CONTROLLED_OUTCOME_TYPES = (
    "qualified",
    "site_visit_requested",
    "site_visit_booked",
    "site_visit_completed",
    "negotiation",
    "converted",
    "lost",
    "disqualified",
)

POSITIVE_TERMINAL_OUTCOMES = {"converted"}
NEGATIVE_TERMINAL_OUTCOMES = {"lost", "disqualified"}
INTERMEDIATE_OUTCOMES = {
    "qualified",
    "site_visit_requested",
    "site_visit_booked",
    "site_visit_completed",
    "negotiation",
}
CONTROLLED_OUTCOME_SOURCES = {
    "admin_manual",
    "crm_sync",
    "scheduling_workflow",
    "sales_executive",
    "system_audit",
}


def _ensure_naive_utc(dt: Optional[datetime.datetime]) -> datetime.datetime:
    if dt is None:
        return datetime.datetime.utcnow()
    if dt.tzinfo is not None:
        return dt.astimezone(datetime.timezone.utc).replace(tzinfo=None)
    return dt


class OutcomeRepository:
    """Manages controlled, auditable outcome transitions and corrections for Northstar leads."""

    @staticmethod
    def record_outcome(
        db: Session,
        lead_id: str,
        outcome_type: str,
        recorded_by: str,
        outcome_date: Optional[datetime.datetime] = None,
        source: str = "admin_manual",
        notes: Optional[str] = None,
        is_verified_sale: Optional[bool] = None,
    ) -> LeadOutcomeModel:
        if outcome_type not in CONTROLLED_OUTCOME_TYPES:
            raise ValueError(
                f"Invalid outcome_type '{outcome_type}'. Must be one of: {CONTROLLED_OUTCOME_TYPES}"
            )
        if source not in CONTROLLED_OUTCOME_SOURCES:
            raise ValueError(
                f"Invalid outcome source '{source}'. Must be one of: {sorted(CONTROLLED_OUTCOME_SOURCES)}"
            )

        lead = db.query(LeadModel).filter(LeadModel.lead_id == lead_id).first()
        if not lead:
            raise ValueError(f"Lead '{lead_id}' does not exist.")

        verified_sale = (
            bool(is_verified_sale) if is_verified_sale is not None else (outcome_type == "converted")
        )
        if outcome_type != "converted" and verified_sale:
            raise ValueError("is_verified_sale can only be True when outcome_type is 'converted'.")

        norm_date = _ensure_naive_utc(outcome_date)

        # Prevent duplicate identical active outcome for the same lead and same day
        day_start = norm_date.replace(hour=0, minute=0, second=0, microsecond=0)
        day_end = day_start + datetime.timedelta(days=1)
        existing = (
            db.query(LeadOutcomeModel)
            .filter(
                LeadOutcomeModel.lead_id == lead_id,
                LeadOutcomeModel.outcome_type == outcome_type,
                LeadOutcomeModel.outcome_status == "active",
                LeadOutcomeModel.outcome_date >= day_start,
                LeadOutcomeModel.outcome_date < day_end,
            )
            .first()
        )
        if existing:
            return existing

        record = LeadOutcomeModel(
            outcome_id=generate_outcome_id(),
            lead_id=lead_id,
            outcome_type=outcome_type,
            outcome_status="active",
            is_verified_sale=verified_sale,
            outcome_date=norm_date,
            recorded_at=datetime.datetime.utcnow(),
            recorded_by=recorded_by.strip() or "admin",
            source=source,
            notes=notes.strip() if notes else None,
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    @staticmethod
    def correct_outcome(
        db: Session,
        outcome_id: str,
        new_outcome_type: str,
        recorded_by: str,
        new_outcome_date: Optional[datetime.datetime] = None,
        notes: Optional[str] = None,
    ) -> LeadOutcomeModel:
        """
        Audit-trailed correction: marks prior outcome 'superseded' and inserts a new
        linked outcome referencing `supersedes_outcome_id`. Never deletes history.
        """
        if new_outcome_type not in CONTROLLED_OUTCOME_TYPES:
            raise ValueError(
                f"Invalid new_outcome_type '{new_outcome_type}'. Must be one of: {CONTROLLED_OUTCOME_TYPES}"
            )

        old = db.query(LeadOutcomeModel).filter(LeadOutcomeModel.outcome_id == outcome_id).first()
        if not old:
            raise ValueError(f"Outcome '{outcome_id}' not found.")
        if old.outcome_status != "active":
            raise ValueError(f"Outcome '{outcome_id}' has already been superseded.")

        old.outcome_status = "superseded"
        replacement = LeadOutcomeModel(
            outcome_id=generate_outcome_id(),
            lead_id=old.lead_id,
            outcome_type=new_outcome_type,
            outcome_status="active",
            is_verified_sale=(new_outcome_type == "converted"),
            outcome_date=_ensure_naive_utc(new_outcome_date or old.outcome_date),
            recorded_at=datetime.datetime.utcnow(),
            recorded_by=recorded_by.strip() or "admin",
            source="system_audit",
            notes=notes.strip() if notes else f"Correction superseding {old.outcome_id}",
            supersedes_outcome_id=old.outcome_id,
        )
        db.add(replacement)
        db.commit()
        db.refresh(replacement)
        return replacement

    @staticmethod
    def get_outcomes_for_lead(
        db: Session,
        lead_id: str,
        active_only: bool = False,
    ) -> List[LeadOutcomeModel]:
        query = db.query(LeadOutcomeModel).filter(LeadOutcomeModel.lead_id == lead_id)
        if active_only:
            query = query.filter(LeadOutcomeModel.outcome_status == "active")
        return query.order_by(LeadOutcomeModel.outcome_date.asc(), LeadOutcomeModel.id.asc()).all()

    @staticmethod
    def resolve_conversion_label(
        db: Session,
        lead_id: str,
        observation_time: datetime.datetime,
        observation_window_days: Optional[int] = 90,
        snapshot_time: Optional[datetime.datetime] = None,
    ) -> Dict[str, Any]:
        """
        Determine strict point-in-time supervised label for a lead observed at `observation_time`:
          - 1: Active `converted` (with is_verified_sale=True) occurred after `observation_time`
               and within `observation_window_days` (if configured).
          - 0: Active terminal negative (`lost` or `disqualified`) occurred after `observation_time`
               (and no prior conversion).
          - None (unlabelled): No terminal outcome recorded, OR observation window has not matured
               before `snapshot_time` (right-censored). Never marks unresolved leads as 0.
        """
        obs_dt = _ensure_naive_utc(observation_time)
        snap_dt = _ensure_naive_utc(snapshot_time)

        active_outcomes = (
            db.query(LeadOutcomeModel)
            .filter(
                LeadOutcomeModel.lead_id == lead_id,
                LeadOutcomeModel.outcome_status == "active",
            )
            .order_by(LeadOutcomeModel.outcome_date.asc(), LeadOutcomeModel.id.asc())
            .all()
        )

        # Exclude leads already in terminal state BEFORE observation point
        prior_terminal = [
            o for o in active_outcomes
            if o.outcome_date <= obs_dt
            and (o.outcome_type in POSITIVE_TERMINAL_OUTCOMES or o.outcome_type in NEGATIVE_TERMINAL_OUTCOMES)
        ]
        if prior_terminal:
            return {
                "label": None,
                "label_status": "already_terminal_before_observation",
                "outcome_type": prior_terminal[-1].outcome_type,
                "outcome_date": prior_terminal[-1].outcome_date,
            }

        window_end = (
            obs_dt + datetime.timedelta(days=observation_window_days)
            if observation_window_days is not None
            else snap_dt
        )

        future_outcomes = [o for o in active_outcomes if o.outcome_date > obs_dt]
        for o in future_outcomes:
            if o.outcome_type in POSITIVE_TERMINAL_OUTCOMES and o.is_verified_sale:
                if o.outcome_date <= window_end:
                    return {
                        "label": 1,
                        "label_status": "labelled_positive",
                        "outcome_type": o.outcome_type,
                        "outcome_date": o.outcome_date,
                    }
            elif o.outcome_type in NEGATIVE_TERMINAL_OUTCOMES:
                if o.outcome_date <= window_end:
                    return {
                        "label": 0,
                        "label_status": "labelled_negative",
                        "outcome_type": o.outcome_type,
                        "outcome_date": o.outcome_date,
                    }

        # Check right-censoring if no terminal outcome reached yet
        if observation_window_days is not None and snap_dt < window_end:
            return {
                "label": None,
                "label_status": "right_censored_unresolved",
                "outcome_type": None,
                "outcome_date": None,
            }

        return {
            "label": None,
            "label_status": "unlabelled_unresolved",
            "outcome_type": None,
            "outcome_date": None,
        }
