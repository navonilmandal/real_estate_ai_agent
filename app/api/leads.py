import re
from fastapi import APIRouter, HTTPException, Depends, status
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.db.repositories import LeadRepository
from app.schemas.lead import LeadResponse

router = APIRouter(prefix="/api", tags=["Leads"])

EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")


class EmailSubmitRequest(BaseModel):
    session_id: str
    email: str


class EmailSubmitResponse(BaseModel):
    success: bool
    email: str
    lead_id: str
    message: str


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


@router.post("/lead/email", response_model=EmailSubmitResponse)
async def submit_lead_email_endpoint(req: EmailSubmitRequest, db: Session = Depends(get_db)):
    """
    Dedicated customer email submission endpoint.
    Trims whitespace, validates RFC format, and associates verified email with lead session.
    """
    cleaned_email = req.email.strip() if req.email else ""
    if not cleaned_email or not EMAIL_REGEX.match(cleaned_email):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid email format. Please provide a valid email address (e.g. name@example.com)."
        )

    # Ensure lead exists for session
    lead = LeadRepository.get_or_create(db, req.session_id)
    updated_lead = LeadRepository.update_lead(db, req.session_id, {"email": cleaned_email})

    return EmailSubmitResponse(
        success=True,
        email=cleaned_email,
        lead_id=updated_lead.lead_id,
        message=f"Email address '{cleaned_email}' successfully saved for lead {updated_lead.lead_id}."
    )
