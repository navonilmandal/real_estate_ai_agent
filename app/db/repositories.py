import datetime
from typing import Optional, List, Dict, Any
from sqlalchemy.orm import Session
from app.db.models import (
    LeadModel,
    SiteVisitBookingModel,
    HumanCallbackModel,
    FollowUpModel,
    ChatMessageModel,
    WorkerModel,
    WorkerTimeOffModel,
    AdminUserModel,
    generate_lead_id,
    generate_booking_id,
    generate_booking_token,
    generate_callback_id,
    generate_followup_id,
)


class WorkerRepository:
    @staticmethod
    def get_all(db: Session, active_only: bool = False) -> List[WorkerModel]:
        query = db.query(WorkerModel)
        if active_only:
            query = query.filter(WorkerModel.is_active == True)
        return query.order_by(WorkerModel.id.asc()).all()

    @staticmethod
    def get_by_id(db: Session, worker_id: int) -> Optional[WorkerModel]:
        return db.query(WorkerModel).filter(WorkerModel.id == worker_id).first()

    @staticmethod
    def get_by_name(db: Session, name: str) -> Optional[WorkerModel]:
        return db.query(WorkerModel).filter(WorkerModel.name.ilike(name.strip())).first()

    @staticmethod
    def get_by_email(db: Session, email: str) -> Optional[WorkerModel]:
        return db.query(WorkerModel).filter(WorkerModel.email == email.strip().lower()).first()

    @staticmethod
    def create_worker(
        db: Session,
        name: str,
        email: str,
        phone: str,
        is_active: bool = True
    ) -> WorkerModel:
        worker = WorkerModel(
            name=name.strip(),
            email=email.strip().lower(),
            phone=phone.strip(),
            is_active=is_active,
            created_at=datetime.datetime.utcnow(),
            updated_at=datetime.datetime.utcnow()
        )
        db.add(worker)
        db.commit()
        db.refresh(worker)
        return worker

    @staticmethod
    def update_worker(db: Session, worker_id: int, updates: Dict[str, Any]) -> Optional[WorkerModel]:
        worker = WorkerRepository.get_by_id(db, worker_id)
        if not worker:
            return None
        for key, value in updates.items():
            if value is not None and hasattr(worker, key):
                setattr(worker, key, value)
        worker.updated_at = datetime.datetime.utcnow()
        db.commit()
        db.refresh(worker)
        return worker


class WorkerTimeOffRepository:
    @staticmethod
    def create_leave(
        db: Session,
        worker_id: int,
        start_at: datetime.datetime,
        end_at: datetime.datetime,
        reason: Optional[str] = None,
        status: str = "pending"
    ) -> WorkerTimeOffModel:
        leave = WorkerTimeOffModel(
            worker_id=worker_id,
            start_at=start_at,
            end_at=end_at,
            reason=reason,
            status=status,
            created_at=datetime.datetime.utcnow()
        )
        db.add(leave)
        db.commit()
        db.refresh(leave)
        return leave

    @staticmethod
    def get_by_id(db: Session, leave_id: int) -> Optional[WorkerTimeOffModel]:
        return db.query(WorkerTimeOffModel).filter(WorkerTimeOffModel.id == leave_id).first()

    @staticmethod
    def get_by_worker(db: Session, worker_id: int) -> List[WorkerTimeOffModel]:
        return db.query(WorkerTimeOffModel).filter(
            WorkerTimeOffModel.worker_id == worker_id
        ).order_by(WorkerTimeOffModel.start_at.desc()).all()

    @staticmethod
    def get_all(db: Session, status: Optional[str] = None) -> List[WorkerTimeOffModel]:
        query = db.query(WorkerTimeOffModel)
        if status:
            query = query.filter(WorkerTimeOffModel.status == status)
        return query.order_by(WorkerTimeOffModel.start_at.desc()).all()

    @staticmethod
    def update_status(db: Session, leave_id: int, status: str) -> Optional[WorkerTimeOffModel]:
        leave = WorkerTimeOffRepository.get_by_id(db, leave_id)
        if not leave:
            return None
        leave.status = status
        db.commit()
        db.refresh(leave)
        return leave


class AdminUserRepository:
    @staticmethod
    def get_by_username(db: Session, username: str) -> Optional[AdminUserModel]:
        return db.query(AdminUserModel).filter(AdminUserModel.username == username).first()

    @staticmethod
    def create_admin(db: Session, username: str, password_hash: str, role: str = "admin") -> AdminUserModel:
        admin = AdminUserModel(
            username=username,
            password_hash=password_hash,
            role=role,
            created_at=datetime.datetime.utcnow()
        )
        db.add(admin)
        db.commit()
        db.refresh(admin)
        return admin


class LeadRepository:
    MEANINGFUL_ML_FIELDS = {
        "configuration",
        "budget",
        "interest_level",
        "purchase_intent",
        "site_visit_requested",
        "site_visit_status",
        "human_requested",
        "opted_out",
    }

    @staticmethod
    def _trigger_ml_prediction_safe(session_id: str, source: str, db: Optional[Session] = None) -> None:
        try:
            from app.ml.prediction_service import safe_trigger_prediction

            safe_trigger_prediction(session_id=session_id, source=source, db=db)
        except Exception:
            # ML prediction is strictly non-blocking and must never impact lead operations
            pass

    @staticmethod
    def _record_interaction_safe(
        session_id: str,
        event_type: str,
        event_source: str = "system",
        event_status: str = "recorded",
        dedupe_scope: Optional[str] = None,
        db: Optional[Session] = None,
    ) -> None:
        try:
            from app.db.interaction_repository import InteractionEventRepository

            InteractionEventRepository.record_for_session_safe(
                session_id=session_id,
                event_type=event_type,
                event_source=event_source,
                event_status=event_status,
                dedupe_scope=dedupe_scope,
                db=db,
            )
        except Exception:
            pass

    @staticmethod
    def get_by_session_id(db: Session, session_id: str) -> Optional[LeadModel]:
        return db.query(LeadModel).filter(LeadModel.session_id == session_id).first()

    @staticmethod
    def get_by_lead_id(db: Session, lead_id: str) -> Optional[LeadModel]:
        return db.query(LeadModel).filter(LeadModel.lead_id == lead_id).first()

    @staticmethod
    def get_or_create(db: Session, session_id: str, trigger_prediction: bool = True) -> LeadModel:
        lead = LeadRepository.get_by_session_id(db, session_id)
        if not lead:
            lead = LeadModel(
                lead_id=generate_lead_id(),
                session_id=session_id
            )
            db.add(lead)
            db.commit()
            db.refresh(lead)
            LeadRepository._record_interaction_safe(
                session_id, event_type="initial_enquiry", event_source="lead_lifecycle", dedupe_scope="initial", db=db
            )
            if trigger_prediction:
                LeadRepository._trigger_ml_prediction_safe(session_id, source="lead_created", db=db)
        return lead

    @staticmethod
    def update_lead(
        db: Session,
        session_id: str,
        updates: Dict[str, Any],
        trigger_prediction: bool = True,
    ) -> LeadModel:
        lead = LeadRepository.get_or_create(db, session_id, trigger_prediction=False)
        meaningful_changed = False
        changed_keys = set()
        for key, value in updates.items():
            if value is not None and hasattr(lead, key):
                old_val = getattr(lead, key)
                if old_val != value:
                    changed_keys.add(key)
                    if key in LeadRepository.MEANINGFUL_ML_FIELDS:
                        meaningful_changed = True
                setattr(lead, key, value)
        db.commit()
        db.refresh(lead)
        if "configuration" in changed_keys:
            LeadRepository._record_interaction_safe(
                session_id, "configuration_shared", event_source="lead_update",
                dedupe_scope=f"cfg:{updates.get('configuration')}", db=db
            )
        if "budget" in changed_keys:
            LeadRepository._record_interaction_safe(
                session_id, "budget_shared", event_source="lead_update",
                dedupe_scope=f"bdg:{updates.get('budget')}", db=db
            )
        if "purchase_intent" in changed_keys:
            LeadRepository._record_interaction_safe(
                session_id, "purchase_timeline_shared", event_source="lead_update",
                dedupe_scope=f"int:{updates.get('purchase_intent')}", db=db
            )
        if "site_visit_requested" in changed_keys and updates.get("site_visit_requested") is True:
            LeadRepository._record_interaction_safe(
                session_id, "site_visit_requested", event_source="lead_update",
                dedupe_scope="sv_req", db=db
            )
        if "opted_out" in changed_keys and updates.get("opted_out") is True:
            LeadRepository._record_interaction_safe(
                session_id, "opted_out", event_source="lead_update",
                dedupe_scope="opt_out", db=db
            )
        if trigger_prediction and meaningful_changed:
            source = "site_visit_booked" if updates.get("site_visit_status") == "confirmed" else "lead_updated"
            LeadRepository._trigger_ml_prediction_safe(session_id, source=source, db=db)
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
        worker_id: Optional[int] = None,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        booking_token: Optional[str] = None,
        status: str = "confirmed",
    ) -> SiteVisitBookingModel:
        token = booking_token or generate_booking_token()
        s_time = start_time or visit_time
        e_time = end_time or visit_time

        booking = SiteVisitBookingModel(
            booking_id=generate_booking_id(),
            lead_id=lead_id,
            worker_id=worker_id,
            session_id=session_id,
            customer_name=customer_name,
            phone=phone,
            email=email,
            visit_date=visit_date,
            visit_time=visit_time,
            start_time=s_time,
            end_time=e_time,
            booking_token=token,
            configuration=configuration,
            status=status,
            created_at=datetime.datetime.utcnow(),
            updated_at=datetime.datetime.utcnow(),
        )
        db.add(booking)
        db.commit()
        db.refresh(booking)
        return booking

    @staticmethod
    def get_by_booking_id(db: Session, booking_id: str) -> Optional[SiteVisitBookingModel]:
        return db.query(SiteVisitBookingModel).filter(SiteVisitBookingModel.booking_id == booking_id).first()

    @staticmethod
    def get_by_token(db: Session, booking_token: str) -> Optional[SiteVisitBookingModel]:
        return db.query(SiteVisitBookingModel).filter(SiteVisitBookingModel.booking_token == booking_token).first()

    @staticmethod
    def get_all(
        db: Session,
        worker_id: Optional[int] = None,
        status: Optional[str] = None,
        visit_date: Optional[str] = None,
        limit: int = 200,
        offset: int = 0
    ) -> List[SiteVisitBookingModel]:
        query = db.query(SiteVisitBookingModel)
        if worker_id is not None:
            query = query.filter(SiteVisitBookingModel.worker_id == worker_id)
        if status:
            query = query.filter(SiteVisitBookingModel.status == status)
        if visit_date:
            query = query.filter(SiteVisitBookingModel.visit_date == visit_date)
        return query.order_by(SiteVisitBookingModel.created_at.desc()).offset(offset).limit(limit).all()

    @staticmethod
    def reassign_worker(db: Session, booking_id: str, new_worker_id: int) -> Optional[SiteVisitBookingModel]:
        booking = BookingRepository.get_by_booking_id(db, booking_id)
        if not booking:
            return None
        booking.worker_id = new_worker_id
        booking.updated_at = datetime.datetime.utcnow()
        db.commit()
        db.refresh(booking)
        return booking

    @staticmethod
    def cancel_booking(db: Session, booking_id: str) -> Optional[SiteVisitBookingModel]:
        booking = BookingRepository.get_by_booking_id(db, booking_id)
        if not booking:
            return None
        booking.status = "cancelled"
        booking.updated_at = datetime.datetime.utcnow()
        db.commit()
        db.refresh(booking)
        return booking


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
            created_at=datetime.datetime.utcnow()
        )
        db.add(callback)
        db.commit()
        db.refresh(callback)
        LeadRepository._record_interaction_safe(
            session_id, "callback_requested", event_source="escalation",
            dedupe_scope=callback.callback_id, db=db
        )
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
            created_at=datetime.datetime.utcnow()
        )
        db.add(followup)
        db.commit()
        db.refresh(followup)
        LeadRepository._record_interaction_safe(
            session_id, "followup_scheduled", event_source="followup",
            dedupe_scope=followup.followup_id, db=db
        )
        LeadRepository._trigger_ml_prediction_safe(session_id, source="followup_scheduled", db=db)
        return followup


class ChatHistoryRepository:
    @staticmethod
    def add_message(db: Session, session_id: str, sender: str, content: str) -> ChatMessageModel:
        msg = ChatMessageModel(
            session_id=session_id,
            sender=sender,
            content=content,
            timestamp=datetime.datetime.utcnow()
        )
        db.add(msg)
        db.commit()
        db.refresh(msg)
        if sender == "user" and content:
            LeadRepository._record_interaction_safe(
                session_id, "customer_replied", event_source="chat",
                dedupe_scope=f"msg:{msg.id}", db=db
            )
            low = content.lower()
            if any(k in low for k in ("price", "cost", "rate", "kitne", "discount", "crore", "lakh", "budget")):
                LeadRepository._record_interaction_safe(
                    session_id, "price_enquiry", event_source="chat",
                    dedupe_scope=f"price:{msg.id}", db=db
                )
            if any(k in low for k in ("floor plan", "layout", "bhk", "sqft", "amenity", "amenities", "details")):
                LeadRepository._record_interaction_safe(
                    session_id, "property_details_requested", event_source="chat",
                    dedupe_scope=f"prop:{msg.id}", db=db
                )
            if any(k in low for k in ("location", "sector", "gurugram", "gurgaon", "address", "near")):
                LeadRepository._record_interaction_safe(
                    session_id, "location_preference_shared", event_source="chat",
                    dedupe_scope=f"loc:{msg.id}", db=db
                )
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
