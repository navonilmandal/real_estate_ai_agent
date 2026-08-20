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
