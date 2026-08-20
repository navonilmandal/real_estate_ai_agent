import json
from typing import Optional
from langchain_core.tools import tool
from app.db.database import SessionLocal
from app.db.repositories import EscalationRepository, LeadRepository
from app.config import settings


@tool
def create_human_callback(
    session_id: str,
    phone: str,
    name: Optional[str] = None,
    email: Optional[str] = None,
    reason: Optional[str] = None,
    summary: Optional[str] = None,
) -> str:
    """
    Create a human sales agent callback request when the user asks to speak with a human representative.
    Requires session_id and a valid phone number. Generates escalation ticket NS-HC-XXXXX.
    """
    if not phone or len(phone.strip()) < 8:
        return json.dumps({
            "success": False,
            "reason": "Missing or invalid phone number. Please ask the customer for their phone number so the sales team can call them back."
        })

    db = SessionLocal()
    try:
        lead = LeadRepository.get_or_create(db, session_id)
        
        # Update lead state
        LeadRepository.update_lead(db, session_id, {
            "human_requested": True,
            "phone": phone,
            "name": name or lead.name,
            "email": email or lead.email
        })

        callback = EscalationRepository.create_callback(
            db=db,
            session_id=session_id,
            phone=phone,
            lead_id=lead.lead_id,
            customer_name=name or lead.name,
            email=email or lead.email,
            reason=reason or "Customer requested direct human sales call.",
            summary=summary or "Customer requested human sales assistance."
        )

        sla_minutes = settings.HUMAN_CALLBACK_SLA_MINUTES

        return json.dumps({
            "success": True,
            "callback_id": callback.callback_id,
            "lead_id": lead.lead_id,
            "phone": callback.phone,
            "status": "requested",
            "sla_minutes": sla_minutes,
            "message": f"Human callback request registered with ID {callback.callback_id}. Representative scheduled to call within {sla_minutes} minutes."
        })
    except Exception as e:
        return json.dumps({
            "success": False,
            "reason": f"Escalation service error: {str(e)}"
        })
    finally:
        db.close()
