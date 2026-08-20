import json
from typing import Optional
from langchain_core.tools import tool
from app.db.database import SessionLocal
from app.db.repositories import FollowUpRepository, LeadRepository


@tool
def schedule_follow_up(
    session_id: str,
    scheduled_date: str,
    notes: Optional[str] = None
) -> str:
    """
    Schedule a follow-up call or outreach for a lead.
    Requires session_id and scheduled_date (e.g. YYYY-MM-DD or 'Next Saturday').
    """
    db = SessionLocal()
    try:
        lead = LeadRepository.get_or_create(db, session_id)
        followup = FollowUpRepository.create_followup(
            db=db,
            session_id=session_id,
            scheduled_date=scheduled_date,
            lead_id=lead.lead_id,
            notes=notes
        )
        return json.dumps({
            "success": True,
            "followup_id": followup.followup_id,
            "lead_id": lead.lead_id,
            "scheduled_date": scheduled_date,
            "status": "scheduled"
        })
    except Exception as e:
        return json.dumps({
            "success": False,
            "reason": f"Follow-up scheduling error: {str(e)}"
        })
    finally:
        db.close()
