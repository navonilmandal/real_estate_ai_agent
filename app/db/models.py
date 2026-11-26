import datetime
import uuid
import secrets
from sqlalchemy import Column, String, Boolean, DateTime, Text, Integer, Float, ForeignKey
from sqlalchemy.orm import relationship
from app.db.database import Base


def generate_lead_id() -> str:
    return f"NS-L-{uuid.uuid4().hex[:6].upper()}"


def generate_booking_id() -> str:
    return f"NS-SV-{uuid.uuid4().hex[:6].upper()}"


def generate_booking_token() -> str:
    return f"NS-TK-{secrets.token_hex(4).upper()}"


def generate_callback_id() -> str:
    return f"NS-HC-{uuid.uuid4().hex[:5].upper()}"


def generate_followup_id() -> str:
    return f"NS-FU-{uuid.uuid4().hex[:5].upper()}"


def generate_prediction_id() -> str:
    return f"NS-LP-{uuid.uuid4().hex[:8].upper()}"


def generate_outcome_id() -> str:
    return f"NS-OUT-{uuid.uuid4().hex[:8].upper()}"


def generate_interaction_event_id() -> str:
    return f"NS-EVT-{uuid.uuid4().hex[:8].upper()}"


class WorkerModel(Base):
    __tablename__ = "workers"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, nullable=False, index=True)
    phone = Column(String, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    # Relationships
    bookings = relationship("SiteVisitBookingModel", back_populates="worker")
    time_offs = relationship("WorkerTimeOffModel", back_populates="worker", cascade="all, delete-orphan")


class WorkerTimeOffModel(Base):
    __tablename__ = "worker_time_off"

    id = Column(Integer, primary_key=True, autoincrement=True)
    worker_id = Column(Integer, ForeignKey("workers.id"), nullable=False, index=True)
    start_at = Column(DateTime, nullable=False)
    end_at = Column(DateTime, nullable=False)
    reason = Column(String, nullable=True)
    status = Column(String, default="pending", nullable=False)  # pending, approved, rejected
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    # Relationship
    worker = relationship("WorkerModel", back_populates="time_offs")


class AdminUserModel(Base):
    __tablename__ = "admin_users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String, unique=True, nullable=False, index=True)
    password_hash = Column(String, nullable=False)
    role = Column(String, default="admin", nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)


class LeadModel(Base):
    __tablename__ = "leads"

    lead_id = Column(String, primary_key=True, default=generate_lead_id)
    session_id = Column(String, index=True, nullable=False)
    name = Column(String, nullable=True)
    phone = Column(String, nullable=True)
    email = Column(String, nullable=True)
    configuration = Column(String, nullable=True)
    budget = Column(String, nullable=True)
    interest_level = Column(String, default="medium")
    purchase_intent = Column(String, default="exploring")
    language = Column(String, default="english")
    site_visit_requested = Column(Boolean, default=False)
    site_visit_status = Column(String, default="none")
    human_requested = Column(Boolean, default=False)
    opted_out = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)


class SiteVisitBookingModel(Base):
    __tablename__ = "site_visit_bookings"

    booking_id = Column(String, primary_key=True, default=generate_booking_id)
    lead_id = Column(String, ForeignKey("leads.lead_id"), nullable=True)
    worker_id = Column(Integer, ForeignKey("workers.id"), nullable=True, index=True)
    session_id = Column(String, nullable=False)
    customer_name = Column(String, nullable=True)
    phone = Column(String, nullable=False)
    email = Column(String, nullable=True)
    visit_date = Column(String, nullable=False, index=True)
    visit_time = Column(String, nullable=False)
    start_time = Column(String, nullable=True)
    end_time = Column(String, nullable=True)
    booking_token = Column(String, unique=True, index=True, nullable=True)
    configuration = Column(String, nullable=True)
    status = Column(String, default="confirmed", index=True)  # confirmed, pending, cancelled, completed, rescheduled
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    # Relationships
    worker = relationship("WorkerModel", back_populates="bookings")


class HumanCallbackModel(Base):
    __tablename__ = "human_callbacks"

    callback_id = Column(String, primary_key=True, default=generate_callback_id)
    lead_id = Column(String, ForeignKey("leads.lead_id"), nullable=True)
    session_id = Column(String, nullable=False)
    phone = Column(String, nullable=False)
    email = Column(String, nullable=True)
    customer_name = Column(String, nullable=True)
    status = Column(String, default="requested")
    reason = Column(String, nullable=True)
    summary = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)


class FollowUpModel(Base):
    __tablename__ = "follow_ups"

    followup_id = Column(String, primary_key=True, default=generate_followup_id)
    lead_id = Column(String, ForeignKey("leads.lead_id"), nullable=True)
    session_id = Column(String, nullable=False)
    scheduled_date = Column(String, nullable=False)
    notes = Column(Text, nullable=True)
    status = Column(String, default="scheduled")
    created_at = Column(DateTime, default=datetime.datetime.utcnow)


class ChatMessageModel(Base):
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(String, index=True, nullable=False)
    sender = Column(String, nullable=False)  # "user", "agent", "system", "tool"
    content = Column(Text, nullable=False)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)


class LeadPredictionModel(Base):
    __tablename__ = "lead_predictions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    prediction_id = Column(String, unique=True, index=True, default=generate_prediction_id, nullable=False)
    lead_id = Column(String, ForeignKey("leads.lead_id"), index=True, nullable=False)
    score = Column(Float, nullable=False)
    score_percentage = Column(Float, nullable=False)
    model_version = Column(String, index=True, nullable=False)
    model_status = Column(String, default="prototype", nullable=False)
    prediction_type = Column(String, default="automotive_crm_derived_lead_propensity", nullable=False)
    prediction_label = Column(String, default="Prototype Lead Propensity Score", nullable=False)
    prediction_status = Column(String, default="success", nullable=False)
    prediction_source = Column(String, default="manual_refresh", nullable=False)
    feature_hash = Column(String, index=True, nullable=True)
    feature_snapshot = Column(Text, nullable=True)
    explanation_summary = Column(Text, nullable=True)
    prediction_timestamp = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)


class LeadOutcomeModel(Base):
    """
    Audited real-estate sales funnel outcomes for Northstar AI leads.
    Never infers a property purchase solely from a site visit booking.
    Supports immutable audit-trail corrections via `outcome_status` and `supersedes_outcome_id`.
    """
    __tablename__ = "lead_outcomes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    outcome_id = Column(String, unique=True, index=True, default=generate_outcome_id, nullable=False)
    lead_id = Column(String, ForeignKey("leads.lead_id"), index=True, nullable=False)
    outcome_type = Column(String, index=True, nullable=False)
    outcome_status = Column(String, default="active", index=True, nullable=False)  # active, superseded
    is_verified_sale = Column(Boolean, default=False, nullable=False)
    outcome_date = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)
    recorded_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)
    recorded_by = Column(String, nullable=False)
    source = Column(String, default="admin_manual", nullable=False)
    notes = Column(Text, nullable=True)
    supersedes_outcome_id = Column(String, nullable=True)


class LeadInteractionEventModel(Base):
    """
    Privacy-safe structured behavioral interaction events for Northstar leads.
    Stores event types and timestamps without duplicating message contents or PII.
    """
    __tablename__ = "lead_interaction_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    event_id = Column(String, unique=True, index=True, default=generate_interaction_event_id, nullable=False)
    lead_id = Column(String, ForeignKey("leads.lead_id"), index=True, nullable=False)
    event_type = Column(String, index=True, nullable=False)
    event_timestamp = Column(DateTime, default=datetime.datetime.utcnow, index=True, nullable=False)
    event_source = Column(String, nullable=False)
    event_status = Column(String, default="recorded", nullable=False)
    dedupe_key = Column(String, index=True, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)
