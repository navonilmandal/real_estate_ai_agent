"""Isolated Stage 4 tests: outcomes, interaction events, point-in-time features, readiness gate, training, SHAP, and admin APIs."""

import datetime
import json
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.api.auth import create_access_token, hash_password
from app.db.database import Base, get_db
from app.db.interaction_repository import InteractionEventRepository
from app.db.models import (
    AdminUserModel,
    LeadInteractionEventModel,
    LeadModel,
    LeadOutcomeModel,
    SiteVisitBookingModel,
    WorkerModel,
)
from app.db.outcome_repository import OutcomeRepository
from app.db.repositories import ChatHistoryRepository, EscalationRepository, FollowUpRepository, LeadRepository
from app.main import app
from app.ml.config import ml_config
from app.ml.real_estate.config import real_estate_ml_config
from app.ml.real_estate.data_validation import assess_real_estate_dataset_readiness
from app.ml.real_estate.explain import RealEstateExplainer
from app.ml.real_estate.feature_engineering import build_point_in_time_features
from app.ml.real_estate.label_builder import build_labels_for_observations
from app.ml.real_estate.predict import RealEstateLeadPredictor
from app.ml.real_estate.train import chronological_grouped_split, train_real_estate_candidate


@pytest.fixture()
def isolated_db(tmp_path: Path):
    """Provide an isolated per-test SQLite database without touching northstar_sales.db."""
    db_file = tmp_path / "stage4_test.db"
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
            password_hash=hash_password("stage4_test_pass"),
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


def _seed_lead(session, lead_id: str, session_id: str, created_at: datetime.datetime, **kwargs) -> LeadModel:
    lead = LeadModel(
        lead_id=lead_id,
        session_id=session_id,
        created_at=created_at,
        updated_at=created_at,
        configuration=kwargs.get("configuration", "3 BHK"),
        budget=kwargs.get("budget", "2.95 crore"),
        language=kwargs.get("language", "en"),
        interest_level=kwargs.get("interest_level", "medium"),
        purchase_intent=kwargs.get("purchase_intent", "exploring"),
        site_visit_status=kwargs.get("site_visit_status", "none"),
        opted_out=kwargs.get("opted_out", False),
    )
    session.add(lead)
    session.commit()
    return lead


def test_outcome_lifecycle_duplicate_guard_and_audit_correction(isolated_db):
    session, _ = isolated_db
    t0 = datetime.datetime(2026, 8, 1, 10, 0, 0)
    lead = _seed_lead(session, "NS-L-STAGE4-001", "session-s4-001", t0)

    # Unsupported type rejected
    with pytest.raises(ValueError, match="Invalid outcome_type"):
        OutcomeRepository.record_outcome(session, lead.lead_id, "maybe_later", recorded_by="admin")

    # Intermediate booking milestone is not a verified sale
    sv = OutcomeRepository.record_outcome(
        session,
        lead.lead_id,
        "site_visit_booked",
        recorded_by="admin",
        outcome_date=t0 + datetime.timedelta(hours=12),
    )
    assert sv.is_verified_sale is False
    assert OutcomeRepository.resolve_conversion_label(
        session, lead.lead_id, observation_time=t0 + datetime.timedelta(hours=6), snapshot_time=t0 + datetime.timedelta(days=120)
    )["label"] is None

    # Terminal converted enforces verified sale
    conv = OutcomeRepository.record_outcome(
        session,
        lead.lead_id,
        "converted",
        recorded_by="admin",
        outcome_date=t0 + datetime.timedelta(days=15),
    )
    assert conv.is_verified_sale is True
    assert conv.outcome_status == "active"

    # Same-day duplicate active outcome returns existing idempotently (no second row created)
    dup = OutcomeRepository.record_outcome(
        session,
        lead.lead_id,
        "converted",
        recorded_by="admin",
        outcome_date=t0 + datetime.timedelta(days=15, hours=2),
    )
    assert dup.outcome_id == conv.outcome_id

    # Verified sale flag rejected for non-converted outcome
    with pytest.raises(ValueError, match="is_verified_sale"):
        OutcomeRepository.record_outcome(
            session,
            lead.lead_id,
            "negotiation",
            recorded_by="admin",
            outcome_date=t0 + datetime.timedelta(days=5),
            is_verified_sale=True,
        )

    # Audit-trailed correction supersedes previous outcome
    corrected = OutcomeRepository.correct_outcome(
        session,
        outcome_id=conv.outcome_id,
        new_outcome_type="lost",
        recorded_by="admin",
        new_outcome_date=t0 + datetime.timedelta(days=18),
        notes="Deal fell through during financing",
    )
    session.refresh(conv)
    assert conv.outcome_status == "superseded"
    assert corrected.outcome_status == "active"
    assert corrected.outcome_type == "lost"
    assert corrected.is_verified_sale is False
    assert corrected.supersedes_outcome_id == conv.outcome_id

    resolved = OutcomeRepository.resolve_conversion_label(
        session,
        lead.lead_id,
        observation_time=t0 + datetime.timedelta(hours=24),
        observation_window_days=90,
        snapshot_time=t0 + datetime.timedelta(days=120),
    )
    assert resolved["label"] == 0


def test_label_builder_censoring_and_booking_non_conversion(isolated_db):
    session, _ = isolated_db
    t0 = datetime.datetime(2026, 8, 1, 9, 0, 0)

    # Lead 1: confirmed booking only -> NOT converted (None)
    l1 = _seed_lead(session, "NS-L-LBL-1", "session-lbl-1", t0)
    worker = WorkerModel(
        name="Test Exec",
        email="exec@test.local",
        phone="9876543210",
        is_active=True,
    )
    session.add(worker)
    session.flush()
    session.add(
        SiteVisitBookingModel(
            booking_id="BK-TEST-1",
            lead_id=l1.lead_id,
            worker_id=worker.id,
            session_id=l1.session_id,
            phone="9876543210",
            visit_date="2026-08-05",
            visit_time="11:00",
            status="confirmed",
            created_at=t0 + datetime.timedelta(hours=30),
        )
    )
    OutcomeRepository.record_outcome(
        session, l1.lead_id, "site_visit_booked", recorded_by="admin", outcome_date=t0 + datetime.timedelta(hours=30)
    )

    # Lead 2: right-censored (recent lead within open 90d window) -> None
    t_recent = datetime.datetime(2026, 11, 20, 9, 0, 0)
    _seed_lead(session, "NS-L-LBL-2", "session-lbl-2", t_recent)

    # Lead 3: already terminal before observation -> None
    l3 = _seed_lead(session, "NS-L-LBL-3", "session-lbl-3", t0)
    OutcomeRepository.record_outcome(
        session, l3.lead_id, "converted", recorded_by="admin", outcome_date=t0 + datetime.timedelta(hours=2)
    )

    # Lead 4: genuine converted after observation -> 1
    l4 = _seed_lead(session, "NS-L-LBL-4", "session-lbl-4", t0)
    OutcomeRepository.record_outcome(
        session, l4.lead_id, "converted", recorded_by="admin", outcome_date=t0 + datetime.timedelta(days=10)
    )
    session.commit()

    obs_df = pd.DataFrame(
        [
            {"lead_id": l1.lead_id, "observation_time": t0 + datetime.timedelta(hours=24)},
            {"lead_id": "NS-L-LBL-2", "observation_time": t_recent + datetime.timedelta(hours=24)},
            {"lead_id": l3.lead_id, "observation_time": t0 + datetime.timedelta(hours=24)},
            {"lead_id": l4.lead_id, "observation_time": t0 + datetime.timedelta(hours=24)},
        ]
    )
    outcomes_df = pd.read_sql_query("SELECT * FROM lead_outcomes", session.bind)
    labelled = build_labels_for_observations(
        obs_df, outcomes_df, observation_window_days=90, snapshot_time=datetime.datetime(2026, 12, 1)
    ).set_index("lead_id")

    assert pd.isna(labelled.loc[l1.lead_id, "is_converted"])
    assert labelled.loc[l1.lead_id, "label_status"] == "unlabelled_unresolved"
    assert pd.isna(labelled.loc["NS-L-LBL-2", "is_converted"])
    assert pd.isna(labelled.loc[l3.lead_id, "is_converted"])
    assert labelled.loc[l3.lead_id, "label_status"] == "already_terminal_before_observation"
    assert int(labelled.loc[l4.lead_id, "is_converted"]) == 1


def test_interaction_events_deduplication_zero_pii_and_hooks(isolated_db):
    session, _ = isolated_db
    lead = LeadRepository.get_or_create(session, "session-hook-001")

    # Chat message hook captures non-PII price/detail/reply flags without saving message text
    ChatHistoryRepository.add_message(
        session,
        session_id=lead.session_id,
        sender="user",
        content="What is the 3 BHK price and floor plan?",
    )
    EscalationRepository.create_callback(
        session, session_id=lead.session_id, phone="9999999999", lead_id=lead.lead_id, reason="callback"
    )
    FollowUpRepository.create_followup(
        session, session_id=lead.session_id, scheduled_date="2026-09-01", lead_id=lead.lead_id, notes="check_in"
    )

    # Manual duplicate dedupe_scope should return existing event without duplicating row
    ev1 = InteractionEventRepository.record_event(
        session, lead.lead_id, "negotiation_started", dedupe_scope="unit_hold_1"
    )
    ev2 = InteractionEventRepository.record_event(
        session, lead.lead_id, "negotiation_started", dedupe_scope="unit_hold_1"
    )
    assert ev1 is not None and ev2 is not None and ev1.event_id == ev2.event_id

    events = InteractionEventRepository.get_events_for_lead(session, lead.lead_id)
    etypes = {e.event_type for e in events}
    assert {"initial_enquiry", "customer_replied", "price_enquiry", "property_details_requested", "callback_requested", "followup_scheduled", "negotiation_started"}.issubset(etypes)
    assert not hasattr(LeadInteractionEventModel, "message")
    assert not hasattr(LeadInteractionEventModel, "raw_text")


def test_point_in_time_feature_leakage_guard_and_forbidden_columns():
    t0 = datetime.datetime(2026, 8, 10, 12, 0, 0)
    obs = t0 + datetime.timedelta(hours=24)

    leads_df = pd.DataFrame(
        [
            {
                "lead_id": "L-PIT-1",
                "session_id": "session-pit-1",
                "created_at": t0,
                "configuration": "2 BHK",
                "budget": "1.5 crore",
                "preferred_location": "Sector 79, Gurugram",
                "purchase_timeline": "3 months",
                "language": "en",
                "lead_source": "Website Assistant",
                "is_test_session": False,
            }
        ]
    )
    events_pre = pd.DataFrame(
        [
            {"lead_id": "L-PIT-1", "event_type": "price_enquiry", "event_timestamp": t0 + datetime.timedelta(hours=5)},
            # Post-observation event MUST NOT leak into features:
            {"lead_id": "L-PIT-1", "event_type": "negotiation_started", "event_timestamp": obs + datetime.timedelta(hours=2)},
            {"lead_id": "L-PIT-1", "event_type": "price_enquiry", "event_timestamp": obs + datetime.timedelta(days=5)},
        ]
    )
    outcomes_df = pd.DataFrame(
        [
            {"lead_id": "L-PIT-1", "outcome_type": "site_visit_completed", "outcome_status": "active", "outcome_date": obs + datetime.timedelta(days=3)}
        ]
    )

    feats = build_point_in_time_features(leads_df, events_df=events_pre, outcomes_df=outcomes_df, observation_offset_hours=24)
    row = feats.iloc[0]
    assert int(row["total_interactions"]) == 1
    assert int(row["pricing_enquiries_count"]) == 1
    assert int(row["negotiation_started_before_obs"]) == 0
    assert int(row["site_visit_completed_before_obs"]) == 0
    assert float(row["budget_crore_estimate"]) == 1.5
    assert row["configuration_group"] == "2 BHK"

    feature_cols = set(real_estate_ml_config.numeric_features + real_estate_ml_config.categorical_features)
    for bad_col in real_estate_ml_config.forbidden_leakage_columns:
        assert bad_col not in feature_cols


def test_readiness_gate_blocks_unlabelled_db_and_allows_isolated_training_only(isolated_db, tmp_path: Path):
    session, _ = isolated_db
    t0 = datetime.datetime(2026, 7, 1, 10, 0, 0)
    _seed_lead(session, "NS-L-UNLBL-1", "session-unlbl-1", t0)

    reports_dir = tmp_path / "reports_blocked"
    models_dir = tmp_path / "models_blocked"
    res_blocked = train_real_estate_candidate(
        db=session,
        exclude_test_sessions=True,
        allow_research_baseline=False,
        models_dir=models_dir,
        reports_dir=reports_dir,
        root_reports_dir=reports_dir,
    )
    assert res_blocked["trained"] is False
    assert res_blocked["reason"] == "insufficient_verified_real_estate_outcomes"

    # Seed 50 chronologically ordered synthetic real-estate test-only leads inside isolated tmp DB
    for idx in range(50):
        lid = f"NS-L-SYN-{idx:03d}"
        created = t0 + datetime.timedelta(days=idx)
        is_pos = idx % 2 == 0
        _seed_lead(
            session,
            lid,
            f"session-syn-{idx:03d}",
            created,
            configuration="3 BHK" if is_pos else "2 BHK",
            budget="2.95 crore" if is_pos else "1.35 crore",
        )
        InteractionEventRepository.record_event(
            session,
            lid,
            "price_enquiry" if is_pos else "customer_stopped_responding",
            event_timestamp=created + datetime.timedelta(hours=3),
            dedupe_scope=f"init_{idx}",
        )
        OutcomeRepository.record_outcome(
            session,
            lid,
            "converted" if is_pos else "lost",
            recorded_by="admin",
            outcome_date=created + datetime.timedelta(days=12),
        )

    readiness = assess_real_estate_dataset_readiness(db=session, exclude_test_sessions=True)
    assert readiness["readiness_tiers"]["research_baseline_ready"] is True
    assert readiness["labelled_total"] == 50

    train_reports = tmp_path / "reports_ok"
    train_models = tmp_path / "models_ok"
    res_ok = train_real_estate_candidate(
        db=session,
        exclude_test_sessions=True,
        allow_research_baseline=True,
        models_dir=train_models,
        reports_dir=train_reports,
        root_reports_dir=train_reports,
        version="re_v_test_001",
    )
    assert res_ok["trained"] is True
    meta = json.loads((train_models / "re_v_test_001" / "model_metadata.json").read_text(encoding="utf-8"))
    assert meta["approved_for_production"] is False
    assert meta["model_status"] == "candidate_unpromoted"

    # Predictor + native SHAP work strictly against isolated candidate
    predictor = RealEstateLeadPredictor.from_saved_candidate(version="re_v_test_001", models_dir=train_models)
    preds = predictor.predict_records(
        {
            **{f: 0 for f in real_estate_ml_config.numeric_features},
            "configuration_group": "3 BHK",
            "budget_tier_inr": "2.5Cr_to_4.0Cr",
            "language": "en",
            "lead_source": "Website Assistant",
        }
    )
    assert len(preds) == 1
    assert 0.0 <= preds[0]["conversion_probability"] <= 1.0

    explainer = RealEstateExplainer.from_saved_candidate(version="re_v_test_001", models_dir=train_models)
    exp = explainer.explain_instance(
        {
            **{f: 0 for f in real_estate_ml_config.numeric_features},
            "configuration_group": "3 BHK",
            "budget_tier_inr": "2.5Cr_to_4.0Cr",
            "language": "en",
            "lead_source": "Website Assistant",
        }
    )
    assert "causal_disclaimer" in exp

    # Confirm Stage 1 prototype registry remains completely untouched
    s1_registry = json.loads((ml_config.models_dir / "registry.json").read_text(encoding="utf-8"))
    assert s1_registry["latest_version"] == "v_20261126_134059"


def test_chronological_grouped_split_preserves_order_and_lead_disjointness():
    base = datetime.datetime(2026, 1, 1)
    rows = []
    for i in range(20):
        rows.append({"lead_id": f"L-{i:02d}", "created_at": base + datetime.timedelta(days=i), "is_converted": i % 2})
    df = pd.DataFrame(rows)
    splits = chronological_grouped_split(df)

    tr_ids = set(splits["train"]["lead_id"])
    va_ids = set(splits["val"]["lead_id"])
    te_ids = set(splits["test"]["lead_id"])
    assert tr_ids.isdisjoint(va_ids) and tr_ids.isdisjoint(te_ids) and va_ids.isdisjoint(te_ids)
    assert splits["train"]["created_at"].max() < splits["val"]["created_at"].min()
    assert splits["val"]["created_at"].max() < splits["test"]["created_at"].min()


def test_outcome_and_readiness_admin_apis_require_auth_and_work(isolated_db, admin_headers):
    session, _ = isolated_db
    lead = _seed_lead(session, "NS-L-API-001", "session-api-001", datetime.datetime(2026, 9, 1, 10, 0, 0))
    client = TestClient(app)

    # Auth enforcement
    assert client.post(f"/api/admin/leads/{lead.lead_id}/outcomes", json={"outcome_type": "qualified"}).status_code == 401
    assert client.get(f"/api/admin/leads/{lead.lead_id}/outcomes").status_code == 401
    assert client.get("/api/admin/ml/real-estate/readiness").status_code == 401

    # Record outcome via API
    r_post = client.post(
        f"/api/admin/leads/{lead.lead_id}/outcomes",
        headers=admin_headers,
        json={"outcome_type": "converted", "notes": "Signed agreement"},
    )
    assert r_post.status_code == 201
    created = r_post.json()
    assert created["is_verified_sale"] is True
    assert created["recorded_by"] == "admin"

    # Correct outcome via API
    r_patch = client.patch(
        f"/api/admin/outcomes/{created['outcome_id']}/correct",
        headers=admin_headers,
        json={"new_outcome_type": "lost", "notes": "Cancelled before allotment"},
    )
    assert r_patch.status_code == 200
    assert r_patch.json()["supersedes_outcome_id"] == created["outcome_id"]

    # History returns both active and superseded records
    r_hist = client.get(f"/api/admin/leads/{lead.lead_id}/outcomes", headers=admin_headers)
    assert r_hist.status_code == 200
    assert r_hist.json()["total"] == 2

    # Readiness API returns honest telemetry
    r_ready = client.get("/api/admin/ml/real-estate/readiness", headers=admin_headers)
    assert r_ready.status_code == 200
    ready_data = r_ready.json()
    assert ready_data["readiness_tiers"]["data_collection_ready"] is True
    assert ready_data["readiness_tiers"]["production_deployment_ready"] is False
