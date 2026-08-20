import json
from typing import Optional
from langchain_core.tools import tool
from app.db.database import SessionLocal
from app.db.repositories import BookingRepository, LeadRepository
from app.config import settings
from app.tools.email import send_email_via_smtp, save_email_mock


ASSIGNED_SALES_AGENT = "Garry"


def generate_ics_calendar_file(booking_id: str, visit_date: str, visit_time: str, customer_name: str) -> str:
    ics_lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Northstar Homes//Site Visit Booking//EN",
        "METHOD:REQUEST",
        "BEGIN:VEVENT",
        f"UID:{booking_id}@northstarhomes.com",
        f"SUMMARY:Site Visit to Northstar One (Sales Agent: {ASSIGNED_SALES_AGENT})",
        f"DESCRIPTION:Site Visit Booking for Northstar One in Sector 79, Gurugram. Client: {customer_name}. Assigned Agent: {ASSIGNED_SALES_AGENT}. Token: {booking_id}",
        "LOCATION:Northstar One, Sector 79, Gurugram",
        "STATUS:CONFIRMED",
        "END:VEVENT",
        "END:VCALENDAR"
    ]
    return "\r\n".join(ics_lines)


def dispatch_booking_emails(
    customer_email: Optional[str],
    customer_name: Optional[str],
    phone: str,
    visit_date: str,
    visit_time: str,
    booking_id: str,
    lead_id: str,
    configuration: Optional[str]
):
    sales_email = settings.SALES_TEAM_EMAIL or settings.FROM_EMAIL or "sales@northstarhomes.com"
    location = "Sector 79, Gurugram"
    project = "Northstar One"
    agent_name = ASSIGNED_SALES_AGENT

    ics_content = generate_ics_calendar_file(
        booking_id=booking_id,
        visit_date=visit_date,
        visit_time=visit_time,
        customer_name=customer_name or "Client"
    )

    # 1. Send confirmation email to Customer (if email provided)
    if customer_email and "@" in customer_email:
        cust_subject = f"Booking Confirmed: Site Visit to {project} [Token: {booking_id}]"
        cust_body = (
            f"Dear {customer_name or 'Valued Client'},\n\n"
            f"Thank you for booking a site visit with Northstar Homes!\n\n"
            f"Here are your confirmed site visit details:\n"
            f"--------------------------------------------------\n"
            f"Unique Booking Token ID: {booking_id}\n"
            f"Project: {project}\n"
            f"Location: {location}\n"
            f"Date of Visit: {visit_date}\n"
            f"Time of Visit: {visit_time}\n"
            f"Preferred Configuration: {configuration or 'Standard Residential'}\n"
            f"Assigned Sales Agent: {agent_name}\n"
            f"Contact Phone: {phone}\n"
            f"--------------------------------------------------\n\n"
            f"Our representative {agent_name} will welcome you at the experience centre.\n\n"
            f"Warm regards,\n"
            f"Northstar Homes AI Sales Team"
        )
        
        mode = settings.EMAIL_MODE.lower()
        if mode == "smtp" and settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
            send_email_via_smtp(customer_email, cust_subject, cust_body, ics_content=ics_content)
        else:
            save_email_mock(customer_email, cust_subject, cust_body)

    # 2. Send notification email to Sales Team / User's Email
    sales_subject = f"🔥 NEW SITE VISIT BOOKING — Token {booking_id} (Lead {lead_id})"
    sales_body = (
        f"NEW SITE VISIT BOOKING ALERT\n"
        f"==================================================\n"
        f"Unique Booking Token ID: {booking_id}\n"
        f"Lead ID: {lead_id}\n"
        f"Customer Name: {customer_name or 'Not specified'}\n"
        f"Customer Email: {customer_email or 'Not provided'}\n"
        f"Customer Phone: {phone}\n"
        f"Visit Date: {visit_date}\n"
        f"Visit Time: {visit_time}\n"
        f"Project: {project}\n"
        f"Location: {location}\n"
        f"Interested Configuration: {configuration or 'Not specified'}\n"
        f"Assigned Sales Agent: {agent_name}\n"
        f"==================================================\n"
        f"Action Required: Please ensure {agent_name} is prepared for the client's arrival."
    )

    mode = settings.EMAIL_MODE.lower()
    if mode == "smtp" and settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
        send_email_via_smtp(sales_email, sales_subject, sales_body, ics_content=ics_content)
    else:
        save_email_mock(sales_email, sales_subject, sales_body)


@tool
def book_site_visit(
    session_id: str,
    name: str,
    email: str,
    phone: str,
    visit_date: str,
    visit_time: str,
    configuration: Optional[str] = None,
) -> str:
    """
    Book a site visit for Northstar One property.
    Requires MANDATORY fields: session_id, customer name, customer email, contact phone number, visit_date (YYYY-MM-DD), and visit_time (HH:MM).
    Automatically assigns Sales Agent Garry, dispatches confirmation emails with calendar .ics invites to customer and sales team with unique token NS-SV-XXXXXX.
    """
    if not name or not name.strip():
        return json.dumps({
            "success": False,
            "reason": "Missing customer name. Customer's full name is mandatory to confirm a site visit booking."
        })

    if not email or "@" not in email:
        return json.dumps({
            "success": False,
            "reason": "Missing or invalid email address. A valid customer email address is mandatory to send booking confirmation and token details."
        })

    if not phone or len(phone.strip()) < 8:
        return json.dumps({
            "success": False,
            "reason": "Missing or invalid phone number. A valid contact phone number is mandatory to confirm a site visit booking."
        })

    if not visit_date or not visit_time:
        return json.dumps({
            "success": False,
            "reason": "Missing visit date or time. Please specify preferred date and time."
        })

    db = SessionLocal()
    try:
        lead = LeadRepository.get_or_create(db, session_id)
        
        # Update lead with any provided details
        lead_updates = {
            "site_visit_requested": True,
            "site_visit_status": "confirmed"
        }
        if phone:
            lead_updates["phone"] = phone
        if name:
            lead_updates["name"] = name
        if email:
            lead_updates["email"] = email
        if configuration:
            lead_updates["configuration"] = configuration
        
        LeadRepository.update_lead(db, session_id, lead_updates)

        customer_email = email or lead.email
        customer_name = name or lead.name

        booking = BookingRepository.create_booking(
            db=db,
            session_id=session_id,
            phone=phone,
            visit_date=visit_date,
            visit_time=visit_time,
            lead_id=lead.lead_id,
            customer_name=customer_name,
            email=customer_email,
            configuration=configuration or lead.configuration,
        )

        # Dispatch automated confirmation emails to Customer and Sales Team
        dispatch_booking_emails(
            customer_email=customer_email,
            customer_name=customer_name,
            phone=phone,
            visit_date=visit_date,
            visit_time=visit_time,
            booking_id=booking.booking_id,
            lead_id=lead.lead_id,
            configuration=booking.configuration
        )

        return json.dumps({
            "success": True,
            "booking_id": booking.booking_id,
            "lead_id": lead.lead_id,
            "date": booking.visit_date,
            "time": booking.visit_time,
            "customer_name": customer_name or "Valued Client",
            "phone": booking.phone,
            "email": customer_email or "Not provided",
            "assigned_agent": ASSIGNED_SALES_AGENT,
            "project": "Northstar One",
            "location": "Sector 79, Gurugram",
            "configuration": booking.configuration or "Standard Residential",
            "email_status": "Confirmation emails dispatched to customer and sales team."
        })
    except Exception as e:
        return json.dumps({
            "success": False,
            "reason": f"Booking service unavailable: {str(e)}"
        })
    finally:
        db.close()


@tool
def get_booking_status(booking_id: str) -> str:
    """
    Retrieve details and status for an existing site visit booking ID (e.g. NS-SV-8F42K1).
    """
    db = SessionLocal()
    try:
        booking = BookingRepository.get_by_booking_id(db, booking_id)
        if not booking:
            return json.dumps({"found": False, "reason": "Booking ID not found."})
        return json.dumps({
            "found": True,
            "booking_id": booking.booking_id,
            "lead_id": booking.lead_id,
            "visit_date": booking.visit_date,
            "visit_time": booking.visit_time,
            "status": booking.status,
            "customer_name": booking.customer_name,
            "phone": booking.phone,
            "email": booking.email,
            "assigned_agent": ASSIGNED_SALES_AGENT,
        })
    finally:
        db.close()


@tool
def cancel_site_visit(booking_id: str) -> str:
    """
    Cancel an existing site visit booking by booking ID.
    """
    db = SessionLocal()
    try:
        booking = BookingRepository.get_by_booking_id(db, booking_id)
        if not booking:
            return json.dumps({"success": False, "reason": "Booking ID not found."})
        booking.status = "cancelled"
        db.commit()
        return json.dumps({"success": True, "booking_id": booking_id, "status": "cancelled"})
    finally:
        db.close()


@tool
def reschedule_site_visit(booking_id: str, new_date: str, new_time: str) -> str:
    """
    Reschedule an existing site visit booking to a new date and time.
    """
    db = SessionLocal()
    try:
        booking = BookingRepository.get_by_booking_id(db, booking_id)
        if not booking:
            return json.dumps({"success": False, "reason": "Booking ID not found."})
        booking.visit_date = new_date
        booking.visit_time = new_time
        booking.status = "rescheduled"
        db.commit()
        return json.dumps({
            "success": True,
            "booking_id": booking_id,
            "new_date": new_date,
            "new_time": new_time,
            "status": "rescheduled"
        })
    finally:
        db.close()
