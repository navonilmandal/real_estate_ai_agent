from typing import Optional, List
from pydantic import BaseModel


class AnalyticsRequest(BaseModel):
    session_id: str


class AnalyticsResponse(BaseModel):
    lead_id: str
    configuration: Optional[str] = None
    budget: Optional[str] = None
    interest_level: str
    purchase_intent: str
    site_visit_status: str
    human_escalation: bool
    follow_up_required: bool
    language: str
    summary: str
    recommended_next_action: str
