import json
import datetime
from typing import Optional, List
from fastapi import APIRouter, HTTPException, Depends, Query
from sqlalchemy.orm import Session
from app.schemas.booking import BookingCreateRequest, BookingResponse
from app.schemas.admin import AvailableSlotInfo
from app.db.database import get_db
from app.tools.booking import get_booking_status
from app.scheduling.scheduler import SchedulingService
from app.scheduling.availability import get_available_slots_for_date

router = APIRouter(prefix="/api/booking", tags=["Booking"])


@router.get("/available-slots", response_model=List[AvailableSlotInfo])
def get_available_slots_endpoint(
    date: Optional[str] = Query(None, description="Date in YYYY-MM-DD format"),
    db: Session = Depends(get_db)
):
    """
    Public customer endpoint: queries real-time hourly slot availability across all 10 sales executives for a given date.
    """
    target_date = date or datetime.date.today().strftime("%Y-%m-%d")
    try:
        datetime.datetime.strptime(target_date, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format. Expected YYYY-MM-DD.")
    
    slots = get_available_slots_for_date(db, target_date)
    return slots


@router.post("/create", response_model=BookingResponse)
def create_booking_direct_endpoint(req: BookingCreateRequest, db: Session = Depends(get_db)):
    """
    Creates a site visit booking via the multi-worker scheduling engine.
    Audits email routing: enforces customer email validation and prevents dummy overwrites.
    """
    from app.db.repositories import LeadRepository

    email_to_use = req.email.strip() if req.email else ""
    if not email_to_use:
        lead = LeadRepository.get_by_session_id(db, req.session_id)
        if lead and lead.email:
            email_to_use = lead.email.strip()

    if not email_to_use:
        return BookingResponse(
            success=False,
            reason="A valid customer email address is mandatory for site visit booking confirmation and calendar invites."
        )

    res = SchedulingService.book_site_visit(
        session_id=req.session_id,
        phone=req.phone,
        visit_date=req.visit_date,
        visit_time=req.visit_time,
        name=req.name or "Valued Client",
        email=email_to_use,
        configuration=req.configuration,
        check_past=True
    )
    return BookingResponse(
        success=res.get("success", False),
        booking_id=res.get("booking_id"),
        booking_token=res.get("booking_token"),
        visit_date=res.get("date"),
        visit_time=res.get("time"),
        start_time=res.get("start_time"),
        end_time=res.get("end_time"),
        assigned_agent=res.get("assigned_agent"),
        reason=res.get("reason"),
        message=res.get("message"),
        email_dispatched=res.get("email_dispatched"),
        email_error=res.get("email_error"),
        alternative_slots=res.get("alternative_slots")
    )


@router.post("", response_model=BookingResponse)
def create_booking_legacy_endpoint(req: BookingCreateRequest, db: Session = Depends(get_db)):
    """
    Legacy backwards-compatible endpoint (POST /api/booking).
    """
    return create_booking_direct_endpoint(req, db)


@router.get("/{booking_id}")
def get_booking_endpoint(booking_id: str):
    """
    Fetches booking status and details by Booking ID or unique secure Booking Token.
    """
    res_str = get_booking_status.invoke({"booking_id": booking_id})
    res_data = json.loads(res_str)
    if not res_data.get("found"):
        raise HTTPException(status_code=404, detail="Booking ID or Token not found")
    return res_data
