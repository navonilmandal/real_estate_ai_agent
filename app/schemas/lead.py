from typing import Optional
from pydantic import BaseModel


class LeadResponse(BaseModel):
    lead_id: str
    session_id: str
    name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    configuration: Optional[str] = None
    budget: Optional[str] = None
    interest_level: str
    purchase_intent: str
    language: str
    site_visit_requested: bool
    site_visit_status: str
    human_requested: bool
    opted_out: bool
