"""Repository for privacy-safe structured customer interaction events."""

import datetime
import hashlib
from typing import List, Optional

from sqlalchemy.orm import Session

from app.db.models import LeadInteractionEventModel, LeadModel, generate_interaction_event_id


CONTROLLED_EVENT_TYPES = {
    "initial_enquiry",
    "property_details_requested",
    "price_enquiry",
    "budget_shared",
    "configuration_shared",
    "location_preference_shared",
    "purchase_timeline_shared",
    "site_visit_requested",
    "site_visit_booked",
    "site_visit_completed",
    "site_visit_cancelled",
    "followup_scheduled",
    "followup_completed",
    "customer_replied",
    "customer_stopped_responding",
    "callback_requested",
    "negotiation_started",
    "opted_out",
}


class InteractionEventRepository:
    """Records deduplicated, privacy-safe behavioral events for Northstar leads."""

    @staticmethod
    def record_event(
        db: Session,
        lead_id: str,
        event_type: str,
        event_source: str = "system",
        event_status: str = "recorded",
        event_timestamp: Optional[datetime.datetime] = None,
        dedupe_scope: Optional[str] = None,
    ) -> Optional[LeadInteractionEventModel]:
        if event_type not in CONTROLLED_EVENT_TYPES:
            raise ValueError(f"Unsupported event_type '{event_type}'.")

        lead = db.query(LeadModel).filter(LeadModel.lead_id == lead_id).first()
        if not lead:
            return None

        ts = event_timestamp or datetime.datetime.utcnow()
        if ts.tzinfo is not None:
            ts = ts.astimezone(datetime.timezone.utc).replace(tzinfo=None)

        dedupe_key: Optional[str] = None
        if dedupe_scope:
            raw = f"{lead_id}:{event_type}:{dedupe_scope}"
            dedupe_key = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]
            existing = (
                db.query(LeadInteractionEventModel)
                .filter(LeadInteractionEventModel.dedupe_key == dedupe_key)
                .first()
            )
            if existing:
                return existing

        evt = LeadInteractionEventModel(
            event_id=generate_interaction_event_id(),
            lead_id=lead_id,
            event_type=event_type,
            event_timestamp=ts,
            event_source=event_source,
            event_status=event_status,
            dedupe_key=dedupe_key,
            created_at=datetime.datetime.utcnow(),
        )
        db.add(evt)
        db.commit()
        db.refresh(evt)
        return evt

    @staticmethod
    def record_for_session_safe(
        session_id: str,
        event_type: str,
        event_source: str = "system",
        event_status: str = "recorded",
        dedupe_scope: Optional[str] = None,
        db: Optional[Session] = None,
    ) -> Optional[LeadInteractionEventModel]:
        """Non-blocking helper to record interaction events without impacting chat or booking."""
        from app.db.database import SessionLocal

        owns_session = db is None
        sess = db if db is not None else SessionLocal()
        try:
            lead = sess.query(LeadModel).filter(LeadModel.session_id == session_id).first()
            if not lead:
                return None
            return InteractionEventRepository.record_event(
                db=sess,
                lead_id=lead.lead_id,
                event_type=event_type,
                event_source=event_source,
                event_status=event_status,
                dedupe_scope=dedupe_scope,
            )
        except Exception:
            return None
        finally:
            if owns_session:
                sess.close()

    @staticmethod
    def get_events_for_lead(
        db: Session,
        lead_id: str,
        up_to_time: Optional[datetime.datetime] = None,
    ) -> List[LeadInteractionEventModel]:
        query = db.query(LeadInteractionEventModel).filter(
            LeadInteractionEventModel.lead_id == lead_id
        )
        if up_to_time is not None:
            cutoff = up_to_time
            if cutoff.tzinfo is not None:
                cutoff = cutoff.astimezone(datetime.timezone.utc).replace(tzinfo=None)
            query = query.filter(LeadInteractionEventModel.event_timestamp <= cutoff)
        return query.order_by(LeadInteractionEventModel.event_timestamp.asc(), LeadInteractionEventModel.id.asc()).all()
