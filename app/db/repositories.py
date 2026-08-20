from typing import Optional, List, Dict, Any
from sqlalchemy.orm import Session
from app.db.models import (
    LeadModel,
    SiteVisitBookingModel,
    HumanCallbackModel,
    FollowUpModel,
    ChatMessageModel,
    generate_lead_id,
    generate_booking_id,
    generate_callback_id,
    generate_followup_id,
)


class LeadRepository:
    @staticmethod
    def get_by_session_id(db: Session, session_id: str) -> Optional[LeadModel]:
        return db.query(LeadModel).filter(LeadModel.session_id == session_id).first()

    @staticmethod
    def get_by_lead_id(db: Session, lead_id: str) -> Optional[LeadModel]:
        return db.query(LeadModel).filter(LeadModel.lead_id == lead_id).first()

    @staticmethod
    def get_or_create(db: Session, session_id: str) -> LeadModel:
        lead = LeadRepository.get_by_session_id(db, session_id)
        if not lead:
            lead = LeadModel(
                lead_id=generate_lead_id(),
                session_id=session_id
            )
            db.add(lead)
            db.commit()
            db.refresh(lead)
        return lead

    @staticmethod
    def update_lead(db: Session, session_id: str, updates: Dict[str, Any]) -> LeadModel:
        lead = LeadRepository.get_or_create(db, session_id)
        for key, value in updates.items():
            if value is not None and hasattr(lead, key):
                setattr(lead, key, value)
        db.commit()
        db.refresh(lead)
        return lead


class BookingRepository:
    @staticmethod
    def create_booking(
        db: Session,
        session_id: str,
        phone: str,
        visit_date: str,
        visit_time: str,
        lead_id: Optional[str] = None,
        customer_name: Optional[str] = None,
        email: Optional[str] = None,
        configuration: Optional[str] = None,
    ) -> SiteVisitBookingModel:
        booking = SiteVisitBookingModel(
            booking_id=generate_booking_id(),
            lead_id=lead_id,
            session_id=session_id,
            customer_name=customer_name,
            phone=phone,
            email=email,
            visit_date=visit_date,
            visit_time=visit_time,
            configuration=configuration,
            status="confirmed",
        )
        db.add(booking)
        db.commit()
        db.refresh(booking)
        return booking

    @staticmethod
    def get_by_booking_id(db: Session, booking_id: str) -> Optional[SiteVisitBookingModel]:
        return db.query(SiteVisitBookingModel).filter(SiteVisitBookingModel.booking_id == booking_id).first()


class EscalationRepository:
    @staticmethod
    def create_callback(
        db: Session,
        session_id: str,
        phone: str,
        lead_id: Optional[str] = None,
        customer_name: Optional[str] = None,
        email: Optional[str] = None,
        reason: Optional[str] = None,
        summary: Optional[str] = None,
    ) -> HumanCallbackModel:
        callback = HumanCallbackModel(
            callback_id=generate_callback_id(),
            lead_id=lead_id,
            session_id=session_id,
            phone=phone,
            email=email,
            customer_name=customer_name,
            status="requested",
            reason=reason,
            summary=summary,
        )
        db.add(callback)
        db.commit()
        db.refresh(callback)
        return callback


class FollowUpRepository:
    @staticmethod
    def create_followup(
        db: Session,
        session_id: str,
        scheduled_date: str,
        lead_id: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> FollowUpModel:
        followup = FollowUpModel(
            followup_id=generate_followup_id(),
            lead_id=lead_id,
            session_id=session_id,
            scheduled_date=scheduled_date,
            notes=notes,
            status="scheduled",
        )
        db.add(followup)
        db.commit()
        db.refresh(followup)
        return followup


class ChatHistoryRepository:
    @staticmethod
    def add_message(db: Session, session_id: str, sender: str, content: str) -> ChatMessageModel:
        msg = ChatMessageModel(session_id=session_id, sender=sender, content=content)
        db.add(msg)
        db.commit()
        db.refresh(msg)
        return msg

    @staticmethod
    def get_history(db: Session, session_id: str, limit: int = 50) -> List[ChatMessageModel]:
        return (
            db.query(ChatMessageModel)
            .filter(ChatMessageModel.session_id == session_id)
            .order_by(ChatMessageModel.timestamp.asc())
            .limit(limit)
            .all()
        )
