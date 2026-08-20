from typing import Optional
from pydantic import BaseModel


class BookingCreateRequest(BaseModel):
    session_id: str
    phone: str
    visit_date: str
    visit_time: str
    name: Optional[str] = None
    email: Optional[str] = None
    configuration: Optional[str] = None


class BookingResponse(BaseModel):
    success: bool
    booking_id: Optional[str] = None
    visit_date: Optional[str] = None
    visit_time: Optional[str] = None
    reason: Optional[str] = None
