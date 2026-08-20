import json
from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.db.repositories import LeadRepository
from app.schemas.analytics import AnalyticsRequest, AnalyticsResponse
from app.tools.analytics import generate_conversation_summary, generate_lead_analytics

router = APIRouter(prefix="/api", tags=["Analytics"])


@router.post("/analytics", response_model=AnalyticsResponse)
async def analytics_endpoint(req: AnalyticsRequest, db: Session = Depends(get_db)):
    lead = LeadRepository.get_by_session_id(db, req.session_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Session or Lead not found")

    analytics_str = generate_lead_analytics.invoke({"session_id": req.session_id})
    summary_str = generate_conversation_summary.invoke({"session_id": req.session_id})
    
    analytics_data = json.loads(analytics_str)

    return AnalyticsResponse(
        lead_id=lead.lead_id,
        configuration=lead.configuration,
        budget=lead.budget,
        interest_level=lead.interest_level,
        purchase_intent=lead.purchase_intent,
        site_visit_status=lead.site_visit_status,
        human_escalation=lead.human_requested,
        follow_up_required=lead.human_requested or (lead.site_visit_status == "requested"),
        language=lead.language,
        summary=summary_str,
        recommended_next_action=analytics_data.get("recommended_next_action", "Follow up with customer")
    )
