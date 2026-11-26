import json
import logging
import secrets
from typing import Optional, Dict, Any, List
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.db.database import SessionLocal
from app.db.models import (
    SiteVisitBookingModel,
    WorkerModel,
    LeadModel,
    generate_booking_id,
    generate_booking_token,
)
from app.db.repositories import LeadRepository, BookingRepository, WorkerRepository
from app.scheduling.validation import (
    validate_appointment_date_and_time,
    calculate_end_time,
)
from app.scheduling.availability import (
    is_worker_available,
    get_available_workers,
    get_available_slots_for_date,
    find_alternative_slots,
)
from app.scheduling.assignment import assign_worker
from app.tools.email import dispatch_booking_emails_for_worker

logger = logging.getLogger(__name__)


class SchedulingService:
    @staticmethod
    def book_site_visit(
        session_id: str,
        name: str,
        email: str,
        phone: str,
        visit_date: str,
        visit_time: str,
        configuration: Optional[str] = None,
        check_past: bool = True
    ) -> Dict[str, Any]:
        """
        Complete transactional multi-worker booking workflow:
        1. Validate inputs (mandatory name, email, phone, date, time).
        2. Validate date and time against business rules (09:00 - 19:00, 60 mins, Asia/Kolkata).
        3. Idempotency check.
        4. Atomic transaction with SQLite BEGIN IMMEDIATE write lock.
        5. Availability check and least-loaded worker selection.
        6. Immediate availability re-check before commit.
        7. Post-commit email delivery.
        """
        # 1. Validate mandatory fields
        if not name or not name.strip():
            return {
                "success": False,
                "reason": "Missing customer name. Customer's full name is mandatory to confirm a site visit booking."
            }
        if not email or "@" not in email:
            return {
                "success": False,
                "reason": "Missing or invalid email address. A valid customer email address is mandatory to send booking confirmation and token details."
            }
        if not phone or len(phone.strip()) < 8:
            return {
                "success": False,
                "reason": "Missing or invalid phone number. A valid contact phone number is mandatory to confirm a site visit booking."
            }

        # 2. Validate date and time
        is_valid, err_msg, norm_date, start_time, end_time = validate_appointment_date_and_time(
            visit_date, visit_time, check_past=check_past
        )
        if not is_valid:
            db_temp = SessionLocal()
            try:
                alt_slots = find_alternative_slots(db_temp, visit_date or "2026-12-15", count=4)
            finally:
                db_temp.close()
            return {
                "success": False,
                "reason": err_msg,
                "alternative_slots": alt_slots
            }

        db = SessionLocal()
        is_confirmed = False
        booking_data = {}

        try:
            # 3. Idempotency Check: check if identical booking already confirmed
            existing_booking = db.query(SiteVisitBookingModel).filter(
                SiteVisitBookingModel.phone == phone.strip(),
                SiteVisitBookingModel.visit_date == norm_date,
                SiteVisitBookingModel.start_time == start_time,
                SiteVisitBookingModel.status == "confirmed"
            ).first()

            if existing_booking:
                worker = db.query(WorkerModel).filter(WorkerModel.id == existing_booking.worker_id).first()
                worker_name = worker.name if worker else "Sales Executive"
                return {
                    "success": True,
                    "booking_id": existing_booking.booking_id,
                    "booking_token": existing_booking.booking_token,
                    "lead_id": existing_booking.lead_id,
                    "customer_name": existing_booking.customer_name,
                    "phone": existing_booking.phone,
                    "email": existing_booking.email,
                    "date": existing_booking.visit_date,
                    "time": existing_booking.visit_time,
                    "start_time": existing_booking.start_time,
                    "end_time": existing_booking.end_time,
                    "assigned_agent": worker_name,
                    "worker_id": existing_booking.worker_id,
                    "status": existing_booking.status,
                    "project": "Northstar One",
                    "location": "Sector 79, Gurugram",
                    "configuration": existing_booking.configuration or "Standard Residential",
                    "message": f"Existing confirmed booking retrieved for {norm_date} at {start_time}. Assigned Agent: {worker_name}."
                }

            # 4. Atomic Write Lock with BEGIN IMMEDIATE to serialize concurrent requests
            db.execute(text("BEGIN IMMEDIATE"))

            # 5. Availability & Selection inside transaction
            available_workers = get_available_workers(db, norm_date, start_time, end_time)
            if not available_workers:
                db.rollback()
                alt_slots = find_alternative_slots(db, norm_date, count=5)
                return {
                    "success": False,
                    "reason": f"All sales executives are fully booked at {start_time} on {norm_date}. Please choose another slot.",
                    "alternative_slots": alt_slots
                }

            # Assign least-loaded worker with fair rotation
            selected_worker = assign_worker(available_workers, db, norm_date)
            if not selected_worker:
                db.rollback()
                return {
                    "success": False,
                    "reason": "Could not assign an available sales executive at this time."
                }

            # 6. Immediate re-check right before insertion
            if not is_worker_available(selected_worker.id, norm_date, start_time, end_time, db):
                db.rollback()
                return {
                    "success": False,
                    "reason": f"Worker {selected_worker.name} became unavailable during the booking transaction. Please retry."
                }

            # Create lead or fetch lead (defer ML trigger until after BEGIN IMMEDIATE transaction commits)
            lead = LeadRepository.get_or_create(db, session_id, trigger_prediction=False)
            lead_updates = {
                "name": name.strip(),
                "email": email.strip(),
                "phone": phone.strip(),
                "site_visit_requested": True,
                "site_visit_status": "confirmed"
            }
            if configuration:
                lead_updates["configuration"] = configuration
            LeadRepository.update_lead(db, session_id, lead_updates, trigger_prediction=False)

            # Generate unique booking token & ID
            booking_id = generate_booking_id()
            booking_token = generate_booking_token()

            new_booking = SiteVisitBookingModel(
                booking_id=booking_id,
                lead_id=lead.lead_id,
                worker_id=selected_worker.id,
                session_id=session_id,
                customer_name=name.strip(),
                phone=phone.strip(),
                email=email.strip(),
                visit_date=norm_date,
                visit_time=start_time,
                start_time=start_time,
                end_time=end_time,
                booking_token=booking_token,
                configuration=configuration or lead.configuration,
                status="confirmed"
            )
            db.add(new_booking)
            db.commit()

            # Extract primitive values before closing DB session to avoid DetachedInstanceError
            booking_data = {
                "booking_id": new_booking.booking_id,
                "booking_token": new_booking.booking_token,
                "lead_id": new_booking.lead_id,
                "customer_name": new_booking.customer_name,
                "phone": new_booking.phone,
                "email": new_booking.email,
                "date": new_booking.visit_date,
                "time": new_booking.visit_time,
                "start_time": new_booking.start_time,
                "end_time": new_booking.end_time,
                "configuration": new_booking.configuration or "Standard Residential",
                "status": new_booking.status,
                "worker_id": selected_worker.id,
                "worker_name": selected_worker.name,
                "worker_email": selected_worker.email,
            }
            is_confirmed = True

        except Exception as e:
            db.rollback()
            logger.exception("Error in book_site_visit transaction")
            return {
                "success": False,
                "reason": f"Scheduling service error: {str(e)}"
            }
        finally:
            db.close()

        # 7. Post-commit Email Dispatch & Non-blocking ML Propensity Refresh
        if is_confirmed and booking_data:
            LeadRepository._record_interaction_safe(
                session_id,
                event_type="site_visit_booked",
                event_source="scheduler",
                event_status="confirmed",
                dedupe_scope=booking_data["booking_id"],
            )
            LeadRepository._trigger_ml_prediction_safe(session_id, source="site_visit_booked")
            email_result = {}
            try:
                email_result = dispatch_booking_emails_for_worker(
                    customer_email=booking_data["email"],
                    customer_name=booking_data["customer_name"],
                    phone=booking_data["phone"],
                    visit_date=booking_data["date"],
                    visit_time=booking_data["time"],
                    start_time=booking_data["start_time"],
                    end_time=booking_data["end_time"],
                    booking_id=booking_data["booking_id"],
                    booking_token=booking_data["booking_token"],
                    lead_id=booking_data["lead_id"],
                    configuration=booking_data["configuration"],
                    worker_name=booking_data["worker_name"],
                    worker_email=booking_data["worker_email"],
                ) or {}
            except Exception as mail_err:
                logger.warning(f"Notification email dispatch failed for booking {booking_data['booking_id']}: {mail_err}")
                email_result = {"customer_email_sent": False, "customer_email_error": str(mail_err)}

            cust_sent = email_result.get("customer_email_sent", False)
            cust_err = email_result.get("customer_email_error")
            notice = f" (Email Status: Confirmation sent to {booking_data['email']})" if cust_sent else (f" (Email Status: {cust_err})" if cust_err else "")

            return {
                "success": True,
                "booking_id": booking_data["booking_id"],
                "booking_token": booking_data["booking_token"],
                "lead_id": booking_data["lead_id"],
                "customer_name": booking_data["customer_name"],
                "phone": booking_data["phone"],
                "email": booking_data["email"],
                "date": booking_data["date"],
                "time": booking_data["time"],
                "start_time": booking_data["start_time"],
                "end_time": booking_data["end_time"],
                "assigned_agent": booking_data["worker_name"],
                "worker_id": booking_data["worker_id"],
                "status": booking_data["status"],
                "project": "Northstar One",
                "location": "Sector 79, Gurugram",
                "configuration": booking_data["configuration"],
                "email_dispatched": cust_sent,
                "email_error": cust_err,
                "message": f"Your site visit is confirmed for {booking_data['date']} from {booking_data['start_time']} to {booking_data['end_time']}! Assigned Sales Agent: {booking_data['worker_name']}. Unique Booking Token: {booking_data['booking_token']}.{notice}"
            }

        return {"success": False, "reason": "Failed to complete booking."}

    @staticmethod
    def cancel_booking(db: Session, booking_id: str, reason: Optional[str] = None) -> Dict[str, Any]:
        """Cancels a booking and immediately restores worker availability."""
        booking = BookingRepository.get_by_booking_id(db, booking_id)
        if not booking:
            booking = BookingRepository.get_by_token(db, booking_id)
        if not booking:
            return {"success": False, "reason": f"Booking '{booking_id}' not found."}
        
        booking.status = "cancelled"
        db.commit()
        LeadRepository._record_interaction_safe(
            booking.session_id,
            event_type="site_visit_cancelled",
            event_source="scheduler",
            event_status="cancelled",
            dedupe_scope=booking.booking_id,
            db=db,
        )
        LeadRepository._trigger_ml_prediction_safe(booking.session_id, source="site_visit_cancelled")

        return {
            "success": True,
            "booking_id": booking.booking_id,
            "status": "cancelled",
            "message": f"Booking {booking_id} has been cancelled successfully. Worker availability is released."
        }

    @staticmethod
    def reassign_booking(
        db: Session,
        booking_id: str,
        new_worker_id: Optional[int] = None
    ) -> Dict[str, Any]:
        """Reassigns a confirmed booking to an available worker."""
        booking = BookingRepository.get_by_booking_id(db, booking_id)
        if not booking:
            booking = BookingRepository.get_by_token(db, booking_id)
        if not booking:
            return {"success": False, "reason": f"Booking '{booking_id}' not found."}

        s_time = booking.start_time or booking.visit_time
        e_time = booking.end_time or calculate_end_time(s_time, 60)

        if new_worker_id:
            target_worker = WorkerRepository.get_by_id(db, new_worker_id)
            if not target_worker:
                return {"success": False, "reason": f"Worker with ID {new_worker_id} not found."}
            if not is_worker_available(target_worker.id, booking.visit_date, s_time, e_time, db, exclude_booking_id=booking.booking_id):
                return {"success": False, "reason": f"Worker {target_worker.name} is not available for slot {s_time}-{e_time} on {booking.visit_date}."}
            chosen_worker = target_worker
        else:
            available_workers = get_available_workers(db, booking.visit_date, s_time, e_time, exclude_booking_id=booking.booking_id)
            candidates = [w for w in available_workers if w.id != booking.worker_id]
            if not candidates:
                candidates = available_workers
            if not candidates:
                return {"success": False, "reason": f"No other available sales executives for slot {s_time} on {booking.visit_date}."}
            chosen_worker = assign_worker(candidates, db, booking.visit_date)

        booking.worker_id = chosen_worker.id
        booking.status = "confirmed"
        worker_name = chosen_worker.name
        booking_id_str = booking.booking_id
        chosen_id = chosen_worker.id
        db.commit()

        return {
            "success": True,
            "booking_id": booking_id_str,
            "worker_id": chosen_id,
            "assigned_agent": worker_name,
            "message": f"Booking {booking_id_str} reassigned to {worker_name}."
        }
