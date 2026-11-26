"""Isolated Stage 2 live prediction, persistence, trigger, and admin API tests."""

import datetime
import json
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.api.auth import create_access_token, hash_password
from app.db.database import Base, get_db
from app.db.models import AdminUserModel, LeadModel, LeadPredictionModel
from app.db.prediction_repository import PredictionRepository
from app.db.repositories import LeadRepository
from app.main import app
from app.ml.config import ml_config
from app.ml.live_feature_extractor import extract_northstar_features, get_feature_mapping_report
from app.ml.prediction_service import LeadPredictionService


@pytest.fixture()
def isolated_db(tmp_path: Path):
    """Provide a clean per-test SQLite database without touching northstar_sales.db."""
    db_file = tmp_path / "stage2_test.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def _override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    session = TestingSessionLocal()
    session.add(
        AdminUserModel(
            username="admin",
            password_hash=hash_password("test_admin_pass"),
            role="admin",
        )
    )
    session.commit()
    try:
        yield session, TestingSessionLocal
    finally:
        session.close()
        app.dependency_overrides.clear()
        engine.dispose()


@pytest.fixture()
def admin_headers():
    token = create_access_token({"sub": "admin", "role": "admin"})
    return {"Authorization": f"Bearer {token}"}


def test_01_and_02_model_loading_from_registry_and_version_validation():
    service = LeadPredictionService()
    loaded = service.ensure_loaded()
    assert loaded is True

    status_info = service.get_status()
    assert status_info["model_loaded"] is True
    assert status_info["active_model_version"] == "v_20261126_134059"
    assert status_info["artifact_validation_status"] == "valid"
    assert status_info["prediction_label"] == "Prototype Lead Propensity Score"


def test_03_04_05_northstar_feature_extraction_schema_and_missing_handling():
    lead = LeadModel(
        lead_id="NS-L-TEST01",
        session_id="sess-test-01",
        name="Rahul Sharma",
        email="rahul@example.com",
        phone="9876543210",
        configuration="3 BHK",
        budget="2.95 crore",
        interest_level="high",
        purchase_intent="site_visit",
        site_visit_requested=True,
        site_visit_status="confirmed",
        human_requested=True,
        opted_out=False,
        created_at=datetime.datetime(2026, 11, 20, 10, 30, 0),
    )

    extracted = extract_northstar_features(lead)
    model_input = extracted["model_input"]

    # Exact Stage 1 allowlist compatibility
    assert list(model_input.keys()) == ml_config.allowed_raw_features

    # Zero PII / identifiers in model input
    serialized = json.dumps(extracted)
    for pii in ("Rahul Sharma", "rahul@example.com", "9876543210", "NS-L-TEST01", "sess-test-01"):
        assert pii not in serialized

    # Honest mapping & incompatible field restraint
    assert model_input["Rating"] == "Hot"
    assert model_input["Purchase_Timeline__c"] == "Immediately"
    assert model_input["HasOptedOutOfEmail"] is False
    assert model_input["LeadSource"] == "Website"
    assert model_input["Preferred_Contact_Method__c"] == "Phone"
    # Incompatible auto/USD/location fields remain None (never fabricated)
    assert model_input["Vehicle_Interest__c"] is None
    assert model_input["Budget_Range__c"] is None
    assert model_input["Condition_Interest__c"] is None
    assert model_input["Trade_In__c"] is None
    assert model_input["Distance_Miles__c"] is None

    mapping_report = get_feature_mapping_report()
    assert mapping_report["total_stage1_raw_features"] == 17
    assert mapping_report["available_and_semantically_valid_count"] == 6


def test_06_07_08_09_prediction_output_persistence_and_history(isolated_db):
    db, _ = isolated_db
    service = LeadPredictionService()

    lead = LeadRepository.get_or_create(db, "sess-persist-1", trigger_prediction=False)
    res1 = service.predict_lead(lead=lead, db=db, source="lead_created", persist=True)
    assert 0.0 <= res1["score"] <= 1.0
    assert res1["score_percentage"] == pytest.approx(round(res1["score"] * 100.0, 2), abs=0.05)
    assert res1["model_version"] == "v_20261126_134059"
    assert res1["model_status"] == "prototype"
    assert res1["prediction_label"] == "Prototype Lead Propensity Score"
    assert res1["prediction_type"] == "automotive_crm_derived_lead_propensity"

    # Deduplication prevents identical duplicate rows on repeated identical calls
    res_dup = service.predict_lead(lead=lead, db=db, source="lead_created", persist=True, deduplicate=True)
    assert res_dup["prediction_id"] == res1["prediction_id"]
    assert PredictionRepository.count_by_lead_id(db, lead.lead_id) == 1

    # Meaningful lead update creates a second historical prediction record
    lead.interest_level = "high"
    lead.site_visit_requested = True
    lead.site_visit_status = "confirmed"
    db.commit()
    res2 = service.predict_lead(lead=lead, db=db, source="site_visit_booked", persist=True)
    assert res2["prediction_id"] != res1["prediction_id"]

    history = PredictionRepository.get_history_by_lead_id(db, lead.lead_id)
    assert len(history) == 2
    latest = PredictionRepository.get_latest_by_lead_id(db, lead.lead_id)
    assert latest.prediction_id == res2["prediction_id"]


def test_10_11_12_admin_endpoints_auth_refresh_and_shap(isolated_db, admin_headers):
    db, _ = isolated_db
    client = TestClient(app)

    lead = LeadRepository.get_or_create(db, "sess-api-1", trigger_prediction=False)
    LeadRepository.update_lead(
        db,
        "sess-api-1",
        {"configuration": "3 BHK", "budget": "2.95 Cr", "interest_level": "high", "purchase_intent": "site_visit"},
        trigger_prediction=False,
    )

    # Auth enforcement: unauthenticated requests rejected
    assert client.get("/api/admin/ml/status").status_code == 401
    assert client.get("/api/admin/leads/predictions").status_code == 401
    assert client.get(f"/api/admin/leads/{lead.lead_id}/prediction").status_code == 401
    assert client.post(f"/api/admin/leads/{lead.lead_id}/prediction/refresh").status_code == 401
    assert client.get(f"/api/admin/leads/{lead.lead_id}/prediction/explain").status_code == 401

    # Admin status & mapping & metrics
    r_status = client.get("/api/admin/ml/status", headers=admin_headers)
    assert r_status.status_code == 200
    assert r_status.json()["model_loaded"] is True

    r_map = client.get("/api/admin/ml/feature-mapping", headers=admin_headers)
    assert r_map.status_code == 200
    assert len(r_map.json()["mappings"]) == 17

    r_metrics = client.get("/api/admin/ml/metrics", headers=admin_headers)
    assert r_metrics.status_code == 200
    assert r_metrics.json()["metrics"]["final_test"]["roc_auc"] > 0.8

    # On-demand retrieval auto-creates initial prediction; manual refresh creates a new row
    r_get = client.get(f"/api/admin/leads/{lead.lead_id}/prediction", headers=admin_headers)
    assert r_get.status_code == 200
    assert 0.0 <= r_get.json()["score"] <= 1.0

    r_ref = client.post(f"/api/admin/leads/{lead.lead_id}/prediction/refresh", headers=admin_headers)
    assert r_ref.status_code == 200
    assert r_ref.json()["prediction_source"] == "manual_refresh"

    r_hist = client.get(f"/api/admin/leads/{lead.lead_id}/prediction/history", headers=admin_headers)
    assert r_hist.status_code == 200
    assert r_hist.json()["total"] == 2

    r_list = client.get("/api/admin/leads/predictions?latest_only=true", headers=admin_headers)
    assert r_list.status_code == 200
    assert r_list.json()["total"] == 1

    # SHAP explanation request (first call computes, second call returns cached)
    r_exp1 = client.get(f"/api/admin/leads/{lead.lead_id}/prediction/explain", headers=admin_headers)
    assert r_exp1.status_code == 200
    exp_body = r_exp1.json()
    assert exp_body["model_version"] == "v_20261126_134059"
    assert exp_body["explanation_validity"] == "limited_cross_domain"
    assert "not causal" in exp_body["causal_disclaimer"].lower()
    assert isinstance(exp_body["top_positive_factors"], list)
    assert isinstance(exp_body["top_negative_factors"], list)

    r_exp2 = client.get(f"/api/admin/leads/{lead.lead_id}/prediction/explain", headers=admin_headers)
    assert r_exp2.status_code == 200
    assert r_exp2.json()["cached"] is True


def test_13_model_unavailable_handling(tmp_path: Path, isolated_db, admin_headers):
    db, _ = isolated_db
    lead = LeadRepository.get_or_create(db, "sess-unavail", trigger_prediction=False)

    missing_dir = tmp_path / "empty_models"
    broken_service = LeadPredictionService(models_dir=missing_dir)
    assert broken_service.ensure_loaded() is False
    status_info = broken_service.get_status()
    assert status_info["model_loaded"] is False
    assert status_info["artifact_validation_status"] == "unavailable"

    with patch("app.api.lead_prediction.prediction_service", broken_service):
        client = TestClient(app)
        r_status = client.get("/api/admin/ml/status", headers=admin_headers)
        assert r_status.status_code == 200
        assert r_status.json()["model_loaded"] is False

        r_ref = client.post(f"/api/admin/leads/{lead.lead_id}/prediction/refresh", headers=admin_headers)
        assert r_ref.status_code == 503


def test_14_and_15_prediction_failure_never_breaks_lead_or_chat(isolated_db):
    db, TestingSessionLocal = isolated_db

    with patch("app.ml.prediction_service.safe_trigger_prediction", side_effect=RuntimeError("Simulated ML crash")):
        lead = LeadRepository.get_or_create(db, "sess-resilient-1")
        assert lead is not None
        updated = LeadRepository.update_lead(db, "sess-resilient-1", {"configuration": "2 BHK"})
        assert updated.configuration == "2 BHK"

    # Chat endpoint resilience even if ML trigger raises (isolated from production DB)
    with patch("app.ml.prediction_service.safe_trigger_prediction", side_effect=RuntimeError("Simulated ML crash")), \
         patch("app.agent.agent.SessionLocal", TestingSessionLocal):
        client = TestClient(app)
        LeadRepository.update_lead(db, "sess-chat-opted-out", {"opted_out": True}, trigger_prediction=False)
        resp = client.post("/api/chat", json={"session_id": "sess-chat-opted-out", "message": "Hello"})
        assert resp.status_code == 200
        assert "opted out" in resp.json()["message"].lower()


def test_16_existing_prediction_records_remain_accessible(isolated_db, admin_headers):
    db, _ = isolated_db
    lead = LeadRepository.get_or_create(db, "sess-hist-preserve", trigger_prediction=False)

    # Insert an older version historical prediction record directly
    old_rec = PredictionRepository.create_prediction(
        db=db,
        lead_id=lead.lead_id,
        score=0.41,
        model_version="v_historical_legacy",
        prediction_source="legacy_batch",
        feature_hash="legacy_hash_1",
        deduplicate=False,
    )
    assert old_rec is not None

    # Refresh with active v_20261126_134059 model
    client = TestClient(app)
    r_ref = client.post(f"/api/admin/leads/{lead.lead_id}/prediction/refresh", headers=admin_headers)
    assert r_ref.status_code == 200

    r_hist = client.get(f"/api/admin/leads/{lead.lead_id}/prediction/history", headers=admin_headers)
    assert r_hist.status_code == 200
    versions = [item["model_version"] for item in r_hist.json()["history"]]
    assert "v_historical_legacy" in versions
    assert "v_20261126_134059" in versions
