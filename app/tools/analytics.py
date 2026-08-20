import json
from langchain_core.tools import tool
from app.db.database import SessionLocal
from app.db.repositories import LeadRepository, ChatHistoryRepository


@tool
def generate_conversation_summary(session_id: str) -> str:
    """
    Generate a summary of the conversation transcript and lead qualification parameters for a session.
    """
    db = SessionLocal()
    try:
        lead = LeadRepository.get_or_create(db, session_id)
        history = ChatHistoryRepository.get_history(db, session_id, limit=30)
        
        messages = [f"{msg.sender.upper()}: {msg.content}" for msg in history]
        transcript_snippet = "\n".join(messages[-10:]) if messages else "No history recorded yet."

        summary_text = (
            f"Lead {lead.lead_id} ({lead.name or 'Unknown User'}): "
            f"Config: {lead.configuration or 'Not set'}, Budget: {lead.budget or 'Not set'}, "
            f"Intent: {lead.purchase_intent}, Site Visit: {lead.site_visit_status}. "
            f"Transcript snippet:\n{transcript_snippet}"
        )
        return summary_text
    finally:
        db.close()


@tool
def generate_lead_analytics(session_id: str) -> str:
    """
    Generate structured lead analytics metrics for sales intelligence reporting.
    """
    db = SessionLocal()
    try:
        lead = LeadRepository.get_or_create(db, session_id)
        return json.dumps({
            "lead_id": lead.lead_id,
            "session_id": lead.session_id,
            "configuration": lead.configuration or "Unspecified",
            "budget": lead.budget or "Unspecified",
            "interest_level": lead.interest_level,
            "purchase_intent": lead.purchase_intent,
            "site_visit_status": lead.site_visit_status,
            "human_escalation": lead.human_requested,
            "opted_out": lead.opted_out,
            "language": lead.language,
            "recommended_next_action": (
                "Schedule immediate phone callback" if lead.human_requested else
                "Prepare site visit welcome package" if lead.site_visit_status == "confirmed" else
                "Send brochure and pricing sheet" if lead.email else
                "Qualify budget and configuration requirements"
            )
        })
    finally:
        db.close()
