import json
from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from app.schemas.booking import BookingCreateRequest, BookingResponse
from app.db.database import get_db
from app.tools.booking import book_site_visit, get_booking_status

router = APIRouter(prefix="/api", tags=["Booking"])


@router.post("/booking", response_model=BookingResponse)
async def create_booking_endpoint(req: BookingCreateRequest):
    res_str = book_site_visit.invoke({
        "session_id": req.session_id,
        "phone": req.phone,
        "visit_date": req.visit_date,
        "visit_time": req.visit_time,
        "name": req.name,
        "email": req.email,
        "configuration": req.configuration
    })
    res_data = json.loads(res_str)
    return BookingResponse(
        success=res_data.get("success", False),
        booking_id=res_data.get("booking_id"),
        visit_date=res_data.get("date"),
        visit_time=res_data.get("time"),
        reason=res_data.get("reason")
    )


@router.get("/booking/{booking_id}")
async def get_booking_endpoint(booking_id: str):
    res_str = get_booking_status.invoke({"booking_id": booking_id})
    res_data = json.loads(res_str)
    if not res_data.get("found"):
        raise HTTPException(status_code=404, detail="Booking ID not found")
    return res_data
