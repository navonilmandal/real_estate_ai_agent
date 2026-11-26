from typing import Optional, List, Dict, Any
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
    booking_token: Optional[str] = None
    visit_date: Optional[str] = None
    visit_time: Optional[str] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    assigned_agent: Optional[str] = None
    reason: Optional[str] = None
    message: Optional[str] = None
    email_dispatched: Optional[bool] = None
    email_error: Optional[str] = None
    alternative_slots: Optional[List[Dict[str, Any]]] = None
