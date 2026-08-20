import datetime
import uuid
from sqlalchemy import Column, String, Boolean, DateTime, Text, Integer, ForeignKey
from app.db.database import Base


def generate_lead_id() -> str:
    return f"NS-L-{uuid.uuid4().hex[:6].upper()}"


def generate_booking_id() -> str:
    return f"NS-SV-{uuid.uuid4().hex[:6].upper()}"


def generate_callback_id() -> str:
    return f"NS-HC-{uuid.uuid4().hex[:5].upper()}"


def generate_followup_id() -> str:
    return f"NS-FU-{uuid.uuid4().hex[:5].upper()}"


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
    session_id = Column(String, nullable=False)
    customer_name = Column(String, nullable=True)
    phone = Column(String, nullable=False)
    email = Column(String, nullable=True)
    visit_date = Column(String, nullable=False)
    visit_time = Column(String, nullable=False)
    configuration = Column(String, nullable=True)
    status = Column(String, default="confirmed")
    created_at = Column(DateTime, default=datetime.datetime.utcnow)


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
