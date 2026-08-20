import os
import json
import smtplib
import datetime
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
