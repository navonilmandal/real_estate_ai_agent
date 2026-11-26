"""Real-estate SQLite / DataFrame data loader for Northstar lead, interaction, and outcome records."""

from typing import Any, Dict, List, Optional

import pandas as pd
from sqlalchemy.orm import Session

from app.db.database import SessionLocal
from app.db.models import (
    ChatMessageModel,
    FollowUpModel,
    HumanCallbackModel,
    LeadInteractionEventModel,
    LeadModel,
    LeadOutcomeModel,
    SiteVisitBookingModel,
)
from app.ml.real_estate.config import real_estate_ml_config


def is_test_session_id(session_id: Optional[str]) -> bool:
    if not session_id:
        return False
    low = session_id.strip().lower()
    return low.startswith(real_estate_ml_config.test_session_prefixes)


def load_northstar_raw_tables(
    db: Optional[Session] = None,
    exclude_test_sessions: bool = False,
) -> Dict[str, pd.DataFrame]:
    """
    Load Northstar operational tables into DataFrames for auditing, labelling,
    and point-in-time feature extraction.
    """
    owns_session = db is None
    sess = db if db is not None else SessionLocal()
    try:
        leads_rows = sess.query(LeadModel).all()
        leads_data = [
            {
                "lead_id": r.lead_id,
                "session_id": r.session_id,
                "is_test_session": is_test_session_id(r.session_id),
                "has_name": bool(r.name),
                "has_phone": bool(r.phone),
                "has_email": bool(r.email),
                "configuration": r.configuration,
                "budget": r.budget,
                "interest_level": r.interest_level,
                "purchase_intent": r.purchase_intent,
                "language": r.language,
                "site_visit_requested": bool(r.site_visit_requested),
                "site_visit_status": r.site_visit_status,
                "human_requested": bool(r.human_requested),
                "opted_out": bool(r.opted_out),
                "created_at": r.created_at,
                "updated_at": r.updated_at,
            }
            for r in leads_rows
        ]
        leads_df = pd.DataFrame(leads_data)
        if not leads_df.empty and exclude_test_sessions:
            leads_df = leads_df[~leads_df["is_test_session"]].reset_index(drop=True)

        valid_lead_ids = set(leads_df["lead_id"]) if not leads_df.empty else set()

        outcomes_rows = sess.query(LeadOutcomeModel).all()
        outcomes_df = pd.DataFrame(
            [
                {
                    "outcome_id": r.outcome_id,
                    "lead_id": r.lead_id,
                    "outcome_type": r.outcome_type,
                    "outcome_status": r.outcome_status,
                    "is_verified_sale": bool(r.is_verified_sale),
                    "outcome_date": r.outcome_date,
                    "recorded_at": r.recorded_at,
                    "source": r.source,
                }
                for r in outcomes_rows
                if not exclude_test_sessions or r.lead_id in valid_lead_ids
            ]
        )

        events_rows = sess.query(LeadInteractionEventModel).all()
        events_df = pd.DataFrame(
            [
                {
                    "event_id": r.event_id,
                    "lead_id": r.lead_id,
                    "event_type": r.event_type,
                    "event_timestamp": r.event_timestamp,
                    "event_source": r.event_source,
                    "event_status": r.event_status,
                    "dedupe_key": r.dedupe_key,
                }
                for r in events_rows
                if not exclude_test_sessions or r.lead_id in valid_lead_ids
            ]
        )

        bookings_rows = sess.query(SiteVisitBookingModel).all()
        bookings_df = pd.DataFrame(
            [
                {
                    "booking_id": r.booking_id,
                    "lead_id": r.lead_id,
                    "session_id": r.session_id,
                    "visit_date": r.visit_date,
                    "status": r.status,
                    "created_at": r.created_at,
                }
                for r in bookings_rows
                if not exclude_test_sessions or (r.lead_id in valid_lead_ids)
            ]
        )

        callbacks_rows = sess.query(HumanCallbackModel).all()
        callbacks_df = pd.DataFrame(
            [
                {
                    "callback_id": r.callback_id,
                    "lead_id": r.lead_id,
                    "session_id": r.session_id,
                    "status": r.status,
                    "created_at": r.created_at,
                }
                for r in callbacks_rows
                if not exclude_test_sessions or (r.lead_id in valid_lead_ids)
            ]
        )

        followups_rows = sess.query(FollowUpModel).all()
        followups_df = pd.DataFrame(
            [
                {
                    "followup_id": r.followup_id,
                    "lead_id": r.lead_id,
                    "session_id": r.session_id,
                    "status": r.status,
                    "created_at": r.created_at,
                }
                for r in followups_rows
                if not exclude_test_sessions or (r.lead_id in valid_lead_ids)
            ]
        )

        chat_rows = sess.query(ChatMessageModel).all()
        chats_df = pd.DataFrame(
            [
                {
                    "id": r.id,
                    "session_id": r.session_id,
                    "sender": r.sender,
                    "timestamp": r.timestamp,
                }
                for r in chat_rows
            ]
        )

        return {
            "leads": leads_df,
            "outcomes": outcomes_df,
            "events": events_df,
            "bookings": bookings_df,
            "callbacks": callbacks_df,
            "followups": followups_df,
            "chats": chats_df,
        }
    finally:
        if owns_session:
            sess.close()
