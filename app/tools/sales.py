import json
from typing import Optional
from langchain_core.tools import tool
from app.config import settings
from app.tools.email import send_email_via_smtp, save_email_mock


@tool
def send_sales_notification(
    event_type: str,
    lead_id: str,
    customer_name: Optional[str] = None,
    phone: Optional[str] = None,
    email: Optional[str] = None,
    configuration: Optional[str] = None,
    budget: Optional[str] = None,
    summary: Optional[str] = None,
    recommended_action: Optional[str] = None,
) -> str:
    """
    Send an urgent or qualified lead notification to the internal Northstar Sales Team email.
    Used for site visit confirmations, human callback requests, high-intent leads, or custom escalation requests.
    """
    target_email = settings.SALES_TEAM_EMAIL or "sales@northstarhomes.com"
    subject = f"🔥 Sales Alert [{event_type.upper()}] — Lead {lead_id}"

    body_lines = [
        f"NORTHSTAR HOMES SALES NOTIFICATION",
        f"=====================================",
        f"Event Type: {event_type}",
        f"Lead ID: {lead_id}",
        f"Customer Name: {customer_name or 'Not specified'}",
        f"Phone: {phone or 'Not provided'}",
        f"Email: {email or 'Not provided'}",
        f"Interested Config: {configuration or 'Not specified'}",
        f"Budget: {budget or 'Not specified'}",
        f"",
        f"Conversation Summary:",
        f"{summary or 'N/A'}",
        f"",
        f"Recommended Next Action:",
        f"{recommended_action or 'Follow up with lead within SLA'}",
    ]
    body = "\n".join(body_lines)

    mode = settings.EMAIL_MODE.lower()
    if mode == "smtp" and settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
        success = send_email_via_smtp(target_email, subject, body)
        return json.dumps({
            "sent": success,
            "target": target_email,
            "event_type": event_type,
            "lead_id": lead_id,
            "mode": "smtp"
        })
    else:
        path = save_email_mock(target_email, subject, body)
        return json.dumps({
            "sent": True,
            "target": target_email,
            "event_type": event_type,
            "lead_id": lead_id,
            "mode": "mock",
            "log_path": path
        })
