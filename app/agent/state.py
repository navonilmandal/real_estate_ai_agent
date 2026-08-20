from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field


class StructuredLeadState(BaseModel):
    lead_id: Optional[str] = None
    session_id: str
    name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    configuration: Optional[str] = None  # e.g., "2 BHK", "3 BHK"
    budget: Optional[str] = None         # e.g., "₹2 crore"
    interest_level: str = "medium"      # "high", "medium", "low"
    purchase_intent: str = "exploring"  # "buying", "exploring", "investing"
    language: str = "english"
    site_visit_requested: bool = False
    site_visit_status: str = "none"     # "none", "requested", "confirmed", "failed"
    human_requested: bool = False
    opted_out: bool = False

    def to_summary_string(self) -> str:
        parts = [f"Session: {self.session_id}"]
        if self.lead_id:
            parts.append(f"Lead ID: {self.lead_id}")
        if self.name:
            parts.append(f"Name: {self.name}")
        if self.phone:
            parts.append(f"Phone: {self.phone}")
        if self.email:
            parts.append(f"Email: {self.email}")
        if self.configuration:
            parts.append(f"Preferred Config: {self.configuration}")
        if self.budget:
            parts.append(f"Budget: {self.budget}")
        if self.site_visit_status != "none":
            parts.append(f"Site Visit Status: {self.site_visit_status}")
        if self.human_requested:
            parts.append("Human Escalation Requested: Yes")
        if self.opted_out:
            parts.append("Customer Opted Out: YES")
        return " | ".join(parts)
