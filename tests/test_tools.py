import json
import pytest
from app.tools.lead import update_lead, get_lead
from app.tools.escalation import create_human_callback
from app.tools.email import send_email
from app.tools.followup import schedule_follow_up


def test_lead_tools():
    session_id = "test-tool-session"
    
    # Update lead
    res_str = update_lead.invoke({
        "session_id": session_id,
        "name": "Anish",
        "configuration": "3 BHK",
        "budget": "₹2 crore"
    })
    res = json.loads(res_str)
    assert res["status"] == "success"

    # Get lead
    lead_str = get_lead.invoke({"session_id": session_id})
    lead = json.loads(lead_str)
    assert lead["name"] == "Anish"
    assert lead["configuration"] == "3 BHK"
    assert lead["budget"] == "₹2 crore"


def test_human_callback_tool():
    res_str = create_human_callback.invoke({
        "session_id": "test-callback-session",
        "phone": "9876543210",
        "name": "Karan",
        "reason": "Wants to talk to human representative"
    })
    res = json.loads(res_str)
    assert res["success"] is True
    assert res["callback_id"].startswith("NS-HC-")
    assert res["phone"] == "9876543210"


def test_send_email_mock_tool():
    res_str = send_email.invoke({
        "to_email": "test@example.com",
        "subject": "Northstar One Details",
        "body": "Here are your project details."
    })
    res = json.loads(res_str)
    assert res["success"] is True
    assert res["to"] == "test@example.com"


def test_schedule_follow_up_tool():
    res_str = schedule_follow_up.invoke({
        "session_id": "test-followup-session",
        "scheduled_date": "2026-08-30",
        "notes": "Call customer back regarding 3 BHK availability"
    })
    res = json.loads(res_str)
    assert res["success"] is True
    assert res["followup_id"].startswith("NS-FU-")
