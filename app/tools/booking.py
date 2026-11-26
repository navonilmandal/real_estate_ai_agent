import json
from typing import Optional
from langchain_core.tools import tool
from app.db.database import SessionLocal
from app.db.models import SiteVisitBookingModel, WorkerModel
from app.db.repositories import BookingRepository, WorkerRepository
from app.scheduling.scheduler import SchedulingService
from app.scheduling.validation import calculate_end_time


@tool
def book_site_visit(
    session_id: str,
    name: str,
    email: str,
    phone: str,
    visit_date: str,
    visit_time: str,
    configuration: Optional[str] = None,
) -> str:
    """
    Book a site visit for Northstar One property.
    Requires MANDATORY fields: session_id, customer name, customer email, contact phone number, visit_date (YYYY-MM-DD), and visit_time (HH:00 within 09:00 - 18:00).
    Automatically and deterministically assigns an available sales executive (least-loaded), generates a unique booking token NS-TK-XXXXXXXX and booking ID NS-SV-XXXXXX, and dispatches confirmation emails with calendar .ics invites.
    """
    result = SchedulingService.book_site_visit(
        session_id=session_id,
        name=name,
        email=email,
        phone=phone,
        visit_date=visit_date,
        visit_time=visit_time,
        configuration=configuration,
        check_past=True
    )
    return json.dumps(result)


@tool
def get_booking_status(booking_id: str) -> str:
    """
    Retrieve details and status for an existing site visit booking ID (e.g. NS-SV-8F42K1) or booking token (e.g. NS-TK-XXXXXX).
    """
    db = SessionLocal()
    try:
        booking = BookingRepository.get_by_booking_id(db, booking_id)
        if not booking:
            booking = BookingRepository.get_by_token(db, booking_id)
        if not booking:
            return json.dumps({"found": False, "reason": "Booking ID or Token not found."})

        worker_name = "Garry"
        if booking.worker_id:
            worker = db.query(WorkerModel).filter(WorkerModel.id == booking.worker_id).first()
            if worker:
                worker_name = worker.name

        s_time = booking.start_time or booking.visit_time
        e_time = booking.end_time or calculate_end_time(s_time, 60)

        return json.dumps({
            "found": True,
            "booking_id": booking.booking_id,
            "booking_token": booking.booking_token or booking.booking_id,
            "lead_id": booking.lead_id,
            "visit_date": booking.visit_date,
            "visit_time": booking.visit_time,
            "start_time": s_time,
            "end_time": e_time,
            "status": booking.status,
            "customer_name": booking.customer_name,
            "phone": booking.phone,
            "email": booking.email,
            "assigned_agent": worker_name,
            "configuration": booking.configuration or "Standard Residential",
        })
    finally:
        db.close()


@tool
def cancel_site_visit(booking_id: str) -> str:
    """
    Cancel an existing site visit booking by booking ID or booking token, releasing worker availability.
    """
    db = SessionLocal()
    try:
        res = SchedulingService.cancel_booking(db, booking_id)
        return json.dumps(res)
    finally:
        db.close()


@tool
def reschedule_site_visit(booking_id: str, new_date: str, new_time: str) -> str:
    """
    Reschedule an existing site visit booking to a new date and hourly slot (09:00 - 18:00).
    """
    db = SessionLocal()
    try:
        booking = BookingRepository.get_by_booking_id(db, booking_id)
        if not booking:
            booking = BookingRepository.get_by_token(db, booking_id)
        if not booking:
            return json.dumps({"success": False, "reason": "Booking ID not found."})

        # Cancel old booking slot
        booking.status = "cancelled"
        db.commit()

        # Re-book with new date and time
        res = SchedulingService.book_site_visit(
            session_id=booking.session_id,
            name=booking.customer_name or "Valued Client",
            email=booking.email or "client@example.com",
            phone=booking.phone,
            visit_date=new_date,
            visit_time=new_time,
            configuration=booking.configuration
        )
        if res.get("success"):
            res["message"] = f"Booking {booking_id} successfully rescheduled to {new_date} at {new_time}."
        return json.dumps(res)
    finally:
        db.close()
