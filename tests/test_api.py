import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "Northstar" in data["service"]


def test_chat_endpoint_validation():
    response = client.post("/api/chat", json={"session_id": "test-api-session", "message": ""})
    assert response.status_code == 400


def test_booking_api_endpoints():
    # Create booking via API
    payload = {
        "session_id": "api-booking-session",
        "phone": "9998887770",
        "visit_date": "2026-09-01",
        "visit_time": "14:00",
        "name": "API Test User",
        "email": "api_user@example.com",
        "configuration": "3 BHK"
    }
    res = client.post("/api/booking", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert data["booking_id"].startswith("NS-SV-")

    # Fetch booking via API
    booking_id = data["booking_id"]
    get_res = client.get(f"/api/booking/{booking_id}")
    assert get_res.status_code == 200
    get_data = get_res.json()
    assert get_data["found"] is True
    assert get_data["booking_id"] == booking_id


def test_submit_lead_email_endpoint():
    # Valid submission
    res = client.post("/api/lead/email", json={
        "session_id": "test-email-sess-1",
        "email": "  rahul.test@example.com  "
    })
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert data["email"] == "rahul.test@example.com"
    assert data["lead_id"].startswith("NS-L-")

    # Verify retrieval
    lead_res = client.get(f"/api/lead/{data['lead_id']}")
    assert lead_res.status_code == 200
    assert lead_res.json()["email"] == "rahul.test@example.com"

    # Invalid email formats
    bad_res1 = client.post("/api/lead/email", json={"session_id": "test-email-sess-1", "email": "notanemail"})
    assert bad_res1.status_code == 400

    bad_res2 = client.post("/api/lead/email", json={"session_id": "test-email-sess-1", "email": "   "})
    assert bad_res2.status_code == 400


def test_booking_available_slots():
    res = client.get("/api/booking/available-slots?date=2026-12-15")
    assert res.status_code == 200
    slots = res.json()
    assert len(slots) == 10
    start_times = [s["start_time"] for s in slots]
    assert start_times == ["09:00", "10:00", "11:00", "12:00", "13:00", "14:00", "15:00", "16:00", "17:00", "18:00"]
    assert all("is_available" in s for s in slots)


def test_booking_missing_email_rejected():
    res = client.post("/api/booking/create", json={
        "session_id": "sess-no-email-user",
        "phone": "9998887771",
        "visit_date": "2026-12-15",
        "visit_time": "15:00",
        "name": "No Email User",
        "email": ""  # empty email and no prior lead email
    })
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is False
    assert "email address is mandatory" in data["reason"].lower()
