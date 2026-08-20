import json
from typing import Optional
from langchain_core.tools import tool
from app.db.database import SessionLocal
from app.db.repositories import LeadRepository


@tool
def get_lead(session_id: str) -> str:
    """
    Get current customer lead details and profile using the session_id.
    """
    db = SessionLocal()
    try:
        lead = LeadRepository.get_or_create(db, session_id)
        return json.dumps({
            "lead_id": lead.lead_id,
            "session_id": lead.session_id,
            "name": lead.name,
            "phone": lead.phone,
            "email": lead.email,
            "configuration": lead.configuration,
            "budget": lead.budget,
            "interest_level": lead.interest_level,
            "purchase_intent": lead.purchase_intent,
            "language": lead.language,
            "site_visit_requested": lead.site_visit_requested,
            "site_visit_status": lead.site_visit_status,
            "human_requested": lead.human_requested,
            "opted_out": lead.opted_out
        })
    finally:
        db.close()


@tool
def update_lead(
    session_id: str,
    name: Optional[str] = None,
    phone: Optional[str] = None,
    email: Optional[str] = None,
    configuration: Optional[str] = None,
    budget: Optional[str] = None,
    interest_level: Optional[str] = None,
    purchase_intent: Optional[str] = None,
    language: Optional[str] = None,
    opted_out: Optional[bool] = None,
) -> str:
    """
    Update lead profile details whenever new customer information (name, phone, email, configuration interest like 2 BHK / 3 BHK, budget, intent, or opt-out) is stated by the user.
    """
    db = SessionLocal()
    try:
        updates = {}
        if name is not None:
            updates["name"] = name
        if phone is not None:
            updates["phone"] = phone
        if email is not None:
            updates["email"] = email
        if configuration is not None:
            updates["configuration"] = configuration
        if budget is not None:
            updates["budget"] = budget
        if interest_level is not None:
            updates["interest_level"] = interest_level
        if purchase_intent is not None:
            updates["purchase_intent"] = purchase_intent
        if language is not None:
            updates["language"] = language
        if opted_out is not None:
            updates["opted_out"] = opted_out

        lead = LeadRepository.update_lead(db, session_id, updates)
        return json.dumps({
            "status": "success",
            "lead_id": lead.lead_id,
            "updated_fields": list(updates.keys()),
            "opted_out": lead.opted_out
        })
    finally:
        db.close()
