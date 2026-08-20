from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.db.repositories import LeadRepository
from app.schemas.lead import LeadResponse

router = APIRouter(prefix="/api", tags=["Leads"])


@router.get("/lead/{lead_id}", response_model=LeadResponse)
async def get_lead_endpoint(lead_id: str, db: Session = Depends(get_db)):
    lead = LeadRepository.get_by_lead_id(db, lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    return LeadResponse(
        lead_id=lead.lead_id,
        session_id=lead.session_id,
        name=lead.name,
        phone=lead.phone,
        email=lead.email,
        configuration=lead.configuration,
        budget=lead.budget,
        interest_level=lead.interest_level,
        purchase_intent=lead.purchase_intent,
        language=lead.language,
        site_visit_requested=lead.site_visit_requested,
        site_visit_status=lead.site_visit_status,
        human_requested=lead.human_requested,
        opted_out=lead.opted_out
    )
