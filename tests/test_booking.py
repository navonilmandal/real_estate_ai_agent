import json
import pytest
from app.tools.booking import book_site_visit, get_booking_status, cancel_site_visit, reschedule_site_visit


def test_book_site_visit_missing_name():
    res_str = book_site_visit.invoke({
        "session_id": "test-session-missing-name",
        "name": "",
        "email": "test@example.com",
        "phone": "9876543210",
        "visit_date": "2026-08-25",
        "visit_time": "11:00"
    })
    res = json.loads(res_str)
    assert res["success"] is False
    assert "Missing customer name" in res["reason"]


def test_book_site_visit_missing_email():
    res_str = book_site_visit.invoke({
        "session_id": "test-session-missing-email",
        "name": "Rahul Test",
        "email": "",
        "phone": "9876543210",
        "visit_date": "2026-08-25",
        "visit_time": "11:00"
    })
    res = json.loads(res_str)
    assert res["success"] is False
    assert "Missing or invalid email" in res["reason"]


def test_book_site_visit_missing_phone():
    res_str = book_site_visit.invoke({
        "session_id": "test-session-1",
        "name": "Rahul Test",
        "email": "rahul@example.com",
        "phone": "",
        "visit_date": "2026-08-25",
        "visit_time": "11:00"
    })
    res = json.loads(res_str)
    assert res["success"] is False
    assert "Missing or invalid phone" in res["reason"]


def test_book_site_visit_success_and_token():
    res_str = book_site_visit.invoke({
        "session_id": "test-session-2",
        "name": "Rahul Test",
        "email": "rahul@example.com",
        "phone": "9876543210",
        "visit_date": "2026-08-25",
        "visit_time": "11:00",
        "configuration": "3 BHK"
    })
    res = json.loads(res_str)
    assert res["success"] is True
    assert res["booking_id"].startswith("NS-SV-")
    assert res["date"] == "2026-08-25"
    assert res["time"] == "11:00"

    # Test status lookup
    status_str = get_booking_status.invoke({"booking_id": res["booking_id"]})
    status_res = json.loads(status_str)
    assert status_res["found"] is True
    assert status_res["booking_id"] == res["booking_id"]
