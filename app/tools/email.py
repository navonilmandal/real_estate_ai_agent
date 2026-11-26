import os
import json
import smtplib
import datetime
from typing import Optional
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
from langchain_core.tools import tool
from app.config import settings


def send_email_via_smtp(to_email: str, subject: str, body: str, ics_content: str = None) -> bool:
    try:
        msg = MIMEMultipart("mixed")
        msg["Subject"] = subject
        msg["From"] = settings.FROM_EMAIL or settings.SMTP_USERNAME
        msg["To"] = to_email

        body_multi = MIMEMultipart("alternative")
        text_part = MIMEText(body, "plain", "utf-8")
        html_part = MIMEText(f"<pre style='font-family: sans-serif; font-size: 14px;'>{body}</pre>", "html", "utf-8")
        body_multi.attach(text_part)
        body_multi.attach(html_part)
        msg.attach(body_multi)

        if ics_content:
            part = MIMEBase("text", "calendar", method="REQUEST", name="site_visit.ics")
            part.set_payload(ics_content.encode("utf-8"))
            encoders.encode_base64(part)
            part.add_header("Content-Disposition", "attachment; filename=site_visit.ics")
            msg.attach(part)

        if settings.SMTP_PORT == 465:
            server = smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT, timeout=12)
        else:
            server = smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=12)
            server.starttls()

        if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
            server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)

        server.sendmail(msg["From"], [to_email], msg.as_string())
        server.quit()
        return True
    except Exception as e:
        print(f"SMTP Email Error: {e}")
        return False


def save_email_mock(to_email: str, subject: str, body: str) -> str:
    log_dir = os.path.join("logs", "emails")
    os.makedirs(log_dir, exist_ok=True)
    timestamp = datetime.datetime.utcnow().strftime("%Y%m%d_%H%M%S_%f")
    filename = f"email_{timestamp}.txt"
    filepath = os.path.join(log_dir, filename)

    content = f"--- OUTGOING EMAIL ---\nDate: {datetime.datetime.utcnow().isoformat()}\nTo: {to_email}\nFrom: {settings.FROM_EMAIL}\nSubject: {subject}\n\nBody:\n{body}\n----------------------\n"
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)

    return filepath


@tool
def send_email(to_email: str, subject: str, body: str) -> str:
    """
    Send an email to a recipient (customer or specified email).
    Requires valid target email address, subject line, and body text.
    Returns explicit success/failure status. Never assume an email was sent without checking this tool's response.
    """
    if not to_email or "@" not in to_email:
        return json.dumps({
            "success": False,
            "reason": "Invalid or missing recipient email address."
        })

    mode = settings.EMAIL_MODE.lower()
    
    if mode == "smtp" and settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
        success = send_email_via_smtp(to_email, subject, body)
        if success:
            return json.dumps({
                "success": True,
                "mode": "smtp",
                "to": to_email,
                "subject": subject,
                "message": f"Email successfully delivered to {to_email} via SMTP."
            })
        else:
            return json.dumps({
                "success": False,
                "mode": "smtp",
                "reason": "SMTP server connection or authentication failed. Check SMTP credentials in .env."
            })
    else:
        # Mock mode fallback
        filepath = save_email_mock(to_email, subject, body)
        return json.dumps({
            "success": True,
            "mode": "mock",
            "to": to_email,
            "subject": subject,
            "log_path": filepath,
            "message": f"Email logged to mock email service at {filepath}."
        })


def generate_ics_calendar_file(
    booking_id: str,
    visit_date: str,
    start_time: str,
    end_time: str,
    customer_name: str,
    worker_name: str
) -> str:
    # Formats for iCal: YYYYMMDDTHHMMSS
    d_clean = visit_date.replace("-", "")
    s_clean = start_time.replace(":", "") + "00"
    e_clean = end_time.replace(":", "") + "00"
    dt_start = f"{d_clean}T{s_clean}"
    dt_end = f"{d_clean}T{e_clean}"

    ics_lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Northstar Homes//Site Visit Booking//EN",
        "METHOD:REQUEST",
        "BEGIN:VEVENT",
        f"UID:{booking_id}@northstarhomes.com",
        f"DTSTART:{dt_start}",
        f"DTEND:{dt_end}",
        f"SUMMARY:Site Visit to Northstar One (Sales Agent: {worker_name})",
        f"DESCRIPTION:Site Visit Booking for Northstar One in Sector 79, Gurugram. Client: {customer_name}. Assigned Agent: {worker_name}. Booking ID: {booking_id}",
        "LOCATION:Northstar One, Sector 79, Gurugram",
        "STATUS:CONFIRMED",
        "END:VEVENT",
        "END:VCALENDAR"
    ]
    return "\r\n".join(ics_lines)


def dispatch_booking_emails_for_worker(
    customer_email: Optional[str],
    customer_name: Optional[str],
    phone: str,
    visit_date: str,
    visit_time: str,
    start_time: str,
    end_time: str,
    booking_id: str,
    booking_token: str,
    lead_id: str,
    configuration: Optional[str],
    worker_name: str,
    worker_email: Optional[str] = None
):
    sales_email = settings.SALES_TEAM_EMAIL or settings.FROM_EMAIL or "sales@northstarhomes.com"
    location = "Sector 79, Gurugram"
    project = "Northstar One"

    ics_content = generate_ics_calendar_file(
        booking_id=booking_id,
        visit_date=visit_date,
        start_time=start_time,
        end_time=end_time,
        customer_name=customer_name or "Client",
        worker_name=worker_name
    )

    cust_sent = False
    cust_err = None
    sales_sent = False
    sales_err = None

    # 1. Send confirmation email to Customer (if valid email provided)
    if customer_email and "@" in customer_email and "." in customer_email:
        cust_subject = f"Booking Confirmed: Site Visit to {project} [Token: {booking_token}]"
        cust_body = (
            f"Dear {customer_name or 'Valued Client'},\n\n"
            f"Thank you for scheduling a site visit with Northstar Homes!\n\n"
            f"Here are your confirmed site visit details:\n"
            f"--------------------------------------------------\n"
            f"Unique Booking Token: {booking_token}\n"
            f"Booking ID: {booking_id}\n"
            f"Project: {project}\n"
            f"Location: {location}\n"
            f"Date of Visit: {visit_date}\n"
            f"Appointment Time: {start_time} - {end_time} (60 Minutes)\n"
            f"Preferred Configuration: {configuration or 'Standard Residential'}\n"
            f"Assigned Sales Agent: {worker_name}\n"
            f"Contact Phone: {phone}\n"
            f"--------------------------------------------------\n\n"
            f"Our representative {worker_name} will welcome you at the experience centre.\n\n"
            f"Warm regards,\n"
            f"Northstar Homes AI Sales Team"
        )
        mode = settings.EMAIL_MODE.lower()
        if mode == "smtp" and settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
            cust_sent = send_email_via_smtp(customer_email, cust_subject, cust_body, ics_content=ics_content)
            if not cust_sent:
                cust_err = f"SMTP dispatch to customer {customer_email} failed."
        else:
            save_email_mock(customer_email, cust_subject, cust_body)
            cust_sent = True
    else:
        cust_err = f"No valid customer email provided ('{customer_email}'). Confirmation email not sent."

    # 2. Send notification email to Sales Team / Worker
    sales_subject = f"🔥 NEW SITE VISIT BOOKING — {worker_name} [Token: {booking_token}]"
    sales_body = (
        f"NEW SITE VISIT BOOKING ALERT\n"
        f"==================================================\n"
        f"Booking Token: {booking_token}\n"
        f"Booking ID: {booking_id}\n"
        f"Lead ID: {lead_id}\n"
        f"Customer Name: {customer_name or 'Not specified'}\n"
        f"Customer Email: {customer_email or 'Not provided'}\n"
        f"Customer Phone: {phone}\n"
        f"Visit Date: {visit_date}\n"
        f"Visit Time: {start_time} - {end_time}\n"
        f"Project: {project}\n"
        f"Location: {location}\n"
        f"Interested Configuration: {configuration or 'Not specified'}\n"
        f"Assigned Sales Agent: {worker_name} ({worker_email or 'Internal'})\n"
        f"==================================================\n"
        f"Action Required: Please ensure {worker_name} is prepared for the client's arrival."
    )
    mode = settings.EMAIL_MODE.lower()
    if mode == "smtp" and settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
        sales_sent = send_email_via_smtp(sales_email, sales_subject, sales_body, ics_content=ics_content)
        if not sales_sent:
            sales_err = f"SMTP dispatch to internal sales {sales_email} failed."
    else:
        save_email_mock(sales_email, sales_subject, sales_body)
        sales_sent = True

    return {
        "customer_email_sent": cust_sent,
        "customer_email_error": cust_err,
        "sales_email_sent": sales_sent,
        "sales_email_error": sales_err,
        "customer_recipient": customer_email,
        "sales_recipient": sales_email
    }
