"""Stage 3 Lead Conversion Intelligence backend API and frontend JS UI tests."""

import datetime
import json
import shutil
import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.api.auth import create_access_token, hash_password
from app.db.database import Base, get_db
from app.db.models import AdminUserModel, LeadModel, SiteVisitBookingModel, WorkerModel
from app.db.prediction_repository import PredictionRepository
from app.db.repositories import LeadRepository
from app.main import app
from app.ml.prediction_service import LeadPredictionService


@pytest.fixture()
def isolated_stage3_db(tmp_path: Path):
    db_file = tmp_path / "stage3_test.db"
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
    db = TestingSessionLocal()
    db.add(
        AdminUserModel(
            username="admin",
            password_hash=hash_password("stage3_admin_pw"),
            role="admin",
        )
    )
    garry = WorkerModel(
        name="Garry",
        email="garry.stage3@northstarhomes.internal",
        phone="+91-DEMO-00001",
        is_active=True,
    )
    db.add(garry)
    db.commit()
    db.refresh(garry)

    # Seed 3 leads: (1) high-score booked with Garry, (2) callback follow-up with lower score, (3) unscored lead
    lead1 = LeadModel(
        lead_id="NS-L-HIGH01",
        session_id="sess-s3-1",
        name="Aarav Mehta",
        email="aarav@example.com",
        phone="9876500001",
        configuration="3 BHK",
        budget="2.95 crore",
        interest_level="high",
        purchase_intent="site_visit",
        site_visit_requested=True,
        site_visit_status="confirmed",
        human_requested=False,
        opted_out=False,
    )
    lead2 = LeadModel(
        lead_id="NS-L-FUP002",
        session_id="sess-s3-2",
        name="Meera Kapoor",
        email="meera@example.com",
        phone="9876500002",
        configuration="2 BHK",
        budget="1.5 crore",
        interest_level="low",
        purchase_intent="exploring",
        site_visit_requested=False,
        site_visit_status="none",
        human_requested=True,
        opted_out=False,
    )
    lead3 = LeadModel(
        lead_id="NS-L-UNSC03",
        session_id="sess-s3-3",
        name="Vikram Joshi",
        configuration="3 BHK",
        interest_level="medium",
        purchase_intent="browsing",
    )
    db.add_all([lead1, lead2, lead3])
    db.commit()

    booking1 = SiteVisitBookingModel(
        booking_id="NS-SV-S301",
        lead_id=lead1.lead_id,
        worker_id=garry.id,
        session_id=lead1.session_id,
        customer_name=lead1.name,
        phone="9876500001",
        visit_date="2026-12-20",
        visit_time="11:00",
        start_time="11:00",
        end_time="12:00",
        booking_token="NS-TK-S301",
        status="confirmed",
    )
    db.add(booking1)
    db.commit()

    PredictionRepository.create_prediction(
        db=db,
        lead_id=lead1.lead_id,
        score=0.736,
        model_version="v_20261126_134059",
        prediction_source="site_visit_booked",
        feature_hash="hash_s3_1",
        deduplicate=False,
    )
    PredictionRepository.create_prediction(
        db=db,
        lead_id=lead2.lead_id,
        score=0.285,
        model_version="v_20261126_134059",
        prediction_source="lead_updated",
        feature_hash="hash_s3_2",
        deduplicate=False,
    )

    try:
        yield db
    finally:
        db.close()
        app.dependency_overrides.clear()
        engine.dispose()


@pytest.fixture()
def admin_headers():
    token = create_access_token({"sub": "admin", "role": "admin"})
    return {"Authorization": f"Bearer {token}"}


def test_stage3_backend_search_filter_sort_pagination_and_privacy(isolated_stage3_db, admin_headers):
    client = TestClient(app)

    # Unauthenticated blocked
    assert client.get("/api/admin/leads/predictions").status_code == 401

    # Invalid filter/sort returns 400
    assert client.get("/api/admin/leads/predictions?status_filter=bogus", headers=admin_headers).status_code == 400
    assert client.get("/api/admin/leads/predictions?sort_by=bogus", headers=admin_headers).status_code == 400

    # All leads (2 scored + 1 unavailable) sorted by score_desc
    resp = client.get("/api/admin/leads/predictions?sort_by=score_desc&limit=2&offset=0", headers=admin_headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 3
    assert len(body["items"]) == 2
    assert body["items"][0]["lead_id"] == "NS-L-HIGH01"
    assert body["items"][0]["assigned_executive"] == "Garry"
    assert body["items"][0]["prediction_status"] == "available"
    assert body["items"][0]["score_percentage"] == pytest.approx(73.6, abs=0.1)
    assert body["items"][1]["lead_id"] == "NS-L-FUP002"

    # Privacy check: never expose raw feature_snapshot, email, or phone in predictions table
    raw_dump = json.dumps(body)
    assert "feature_snapshot" not in raw_dump
    assert "aarav@example.com" not in raw_dump
    assert "9876500001" not in raw_dump

    # Filter: unavailable returns NS-L-UNSC03
    unavail = client.get("/api/admin/leads/predictions?status_filter=unavailable", headers=admin_headers).json()
    assert unavail["total"] == 1
    assert unavail["items"][0]["lead_id"] == "NS-L-UNSC03"
    assert unavail["items"][0]["prediction_status"] == "unavailable"
    assert unavail["items"][0]["score"] is None

    # Filter: followup returns NS-L-FUP002
    fup = client.get("/api/admin/leads/predictions?status_filter=followup", headers=admin_headers).json()
    assert fup["total"] == 1
    assert fup["items"][0]["lead_id"] == "NS-L-FUP002"
    assert fup["items"][0]["needs_followup"] is True

    # Search by lead name
    srch = client.get("/api/admin/leads/predictions?search=Aarav", headers=admin_headers).json()
    assert srch["total"] == 1
    assert srch["items"][0]["lead_id"] == "NS-L-HIGH01"


def test_stage3_explain_and_status_when_unavailable(tmp_path: Path, isolated_stage3_db, admin_headers):
    broken = LeadPredictionService(models_dir=tmp_path / "missing_models")
    with patch("app.api.lead_prediction.prediction_service", broken):
        client = TestClient(app)
        st = client.get("/api/admin/ml/status", headers=admin_headers)
        assert st.status_code == 200
        assert st.json()["model_loaded"] is False

        met = client.get("/api/admin/ml/metrics", headers=admin_headers)
        assert met.status_code == 503

        exp = client.get("/api/admin/leads/NS-L-HIGH01/prediction/explain", headers=admin_headers)
        assert exp.status_code == 503


def test_stage3_frontend_html_structure_and_disclaimers():
    html_text = Path("frontend/index.html").read_text(encoding="utf-8")
    assert 'data-subtab="lead-intelligence"' in html_text
    assert 'id="pane-lead-intelligence"' in html_text
    assert 'id="modal-lead-intelligence"' in html_text
    assert "Prototype Lead Propensity Score" in html_text
    assert "Experimental prototype score based on a cross-domain model trained on synthetic automotive CRM data." in html_text
    assert "Evaluation results on the automotive CRM test dataset." in html_text
    assert "These factors describe how the current model produced its experimental score." in html_text


def test_stage3_frontend_js_dom_behavior_via_node():
    """Execute frontend/lead_intelligence.js against a lightweight Node DOM harness."""
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("Node.js not available in PATH")

    js_test_script = r"""
const assert = require('assert');
const { createLeadIntelligenceController } = require('./frontend/lead_intelligence.js');

function makeElement(id) {
  return {
    id,
    value: '',
    textContent: '',
    innerHTML: '',
    disabled: false,
    style: { display: 'none' },
    className: '',
    listeners: {},
    attributes: {},
    addEventListener(evt, cb) { this.listeners[evt] = cb; },
    getAttribute(k) { return this.attributes[k] || null; },
    setAttribute(k, v) { this.attributes[k] = String(v); },
  };
}

const ids = [
  'li-search-input', 'li-status-filter', 'li-sort-by', 'btn-refresh-lead-intel',
  'li-list-alert', 'tbody-lead-intelligence', 'li-pagination-info', 'btn-li-prev', 'btn-li-next',
  'li-model-avail-badge', 'li-model-unavailable-msg', 'li-model-meta-grid', 'li-metrics-grid',
  'li-model-version', 'li-model-dataset', 'li-model-coverage', 'li-model-pred-count',
  'li-metric-roc', 'li-metric-pr', 'li-metric-prec', 'li-metric-rec', 'li-metric-f1', 'li-metric-brier',
  'modal-lead-intelligence', 'btn-close-li-modal', 'li-modal-title', 'li-modal-subtitle',
  'li-modal-score', 'li-modal-tier', 'li-modal-version', 'li-modal-timestamp', 'li-modal-source',
  'btn-li-modal-refresh', 'li-cross-domain-badge', 'li-shap-status', 'li-shap-columns',
  'li-shap-positive', 'li-shap-negative', 'li-history-status', 'tbody-li-history'
];

const elements = {};
for (const id of ids) elements[id] = makeElement(id);
elements['li-status-filter'].value = 'all';
elements['li-sort-by'].value = 'updated_desc';

const doc = {
  getElementById: (id) => elements[id] || null,
  addEventListener: () => {},
};

function makeResp(ok, status, data) {
  return { ok, status, json: async () => data };
}

(async () => {
  let mode = 'normal';
  const calls = [];
  const adminFetch = async (url) => {
    calls.push(url);
    if (mode === 'error') {
      return makeResp(false, 500, { detail: 'Simulated server failure' });
    }
    if (mode === 'unavailable' && url.includes('/api/admin/ml/status')) {
      return makeResp(true, 200, {
        model_loaded: false,
        active_model_version: null,
        load_error: 'Artifacts missing',
        feature_mapping_availability: { available_and_valid: 6, total_stage1_features: 17 }
      });
    }
    if (url.startsWith('/api/admin/leads/predictions')) {
      return makeResp(true, 200, {
        total: 2, limit: 20, offset: 0,
        items: [
          {
            lead_id: 'NS-L-101', lead_name: 'Aarav Mehta', lead_status: 'Site Visit Confirmed',
            configuration: '3 BHK', needs_followup: false, assigned_executive: 'Garry',
            score: 0.736, score_percentage: 73.6, model_version: 'v_20261126_134059',
            prediction_status: 'available', prediction_source: 'site_visit_booked',
            prediction_timestamp: '2026-11-26T12:00:00Z'
          },
          {
            lead_id: 'NS-L-102', lead_name: 'Vikram Joshi', lead_status: 'Exploring',
            configuration: '2 BHK', needs_followup: true, assigned_executive: 'Unassigned',
            score: null, score_percentage: null, model_version: null,
            prediction_status: 'unavailable', prediction_source: null, prediction_timestamp: null
          }
        ]
      });
    }
    if (url.includes('/api/admin/ml/status')) {
      return makeResp(true, 200, {
        model_loaded: true,
        active_model_version: 'v_20261126_134059',
        dataset_origin: 'Quillon Auto Group CRM (Lead.parquet)',
        feature_mapping_availability: { available_and_valid: 6, total_stage1_features: 17 },
        prediction_count: 14, prediction_failure_count: 0
      });
    }
    if (url.includes('/api/admin/ml/metrics')) {
      return makeResp(true, 200, {
        metrics: { final_test: { roc_auc: 0.8401, pr_auc: 0.8133, precision: 0.838, recall: 0.5502, f1_score: 0.6642, brier_score: 0.1466 } }
      });
    }
    if (url.endsWith('/prediction')) {
      return makeResp(true, 200, {
        score: 0.736, score_percentage: 73.6, model_version: 'v_20261126_134059',
        prediction_timestamp: '2026-11-26T12:00:00Z', prediction_source: 'site_visit_booked', prediction_status: 'success'
      });
    }
    if (url.includes('/prediction/explain')) {
      return makeResp(true, 200, {
        explanation_validity: 'limited_cross_domain',
        top_positive_factors: [{ feature: 'Rating_Hot', feature_value: 1.0, shap_value: 0.94 }],
        top_negative_factors: [{ feature: 'LeadSource_Walk-In', feature_value: 0.0, shap_value: -0.36 }]
      });
    }
    if (url.includes('/prediction/history')) {
      return makeResp(true, 200, {
        history: [
          { score: 0.736, score_percentage: 73.6, model_version: 'v_20261126_134059', prediction_source: 'site_visit_booked', prediction_status: 'success', prediction_timestamp: '2026-11-26T12:00:00Z' }
        ]
      });
    }
    return makeResp(false, 404, { detail: 'Not found' });
  };

  const ctrl = createLeadIntelligenceController({ adminFetch, doc, showToast: () => {} });

  // 1. Load panel: list + missing prediction + model metrics
  await ctrl.loadPanel();
  const tbodyHtml = elements['tbody-lead-intelligence'].innerHTML;
  assert(tbodyHtml.includes('Aarav Mehta'), 'Lead name rendered');
  assert(tbodyHtml.includes('73.6 / 100'), 'Prototype score rendered');
  assert(tbodyHtml.includes('Prediction not available'), 'Missing prediction rendered gracefully');
  assert(tbodyHtml.includes('Needs Follow-up'), 'Follow-up indicator rendered');
  assert.strictEqual(elements['li-metric-roc'].textContent, '0.8401');
  assert.strictEqual(elements['li-model-avail-badge'].textContent, 'Prototype Model Available');

  // 2. Click score -> open modal + SHAP + history
  await ctrl.openLeadDetailsModal('NS-L-101', 'Aarav Mehta');
  assert.strictEqual(elements['modal-lead-intelligence'].style.display, 'flex');
  assert.strictEqual(elements['li-modal-score'].textContent, '73.6 / 100');
  assert.strictEqual(elements['li-cross-domain-badge'].style.display, 'inline-block');
  assert(elements['li-shap-positive'].innerHTML.includes('Interest Rating: Hot'), 'Positive SHAP rendered');
  assert(elements['li-shap-negative'].innerHTML.includes('Not an Auto Dealership Walk-In'), 'Negative SHAP rendered');
  assert(elements['tbody-li-history'].innerHTML.includes('site_visit_booked'), 'History rendered');

  // 3. Model unavailable state
  mode = 'unavailable';
  await ctrl.loadModelStatusAndMetrics();
  assert.strictEqual(elements['li-model-avail-badge'].textContent, 'Model Unavailable');
  assert.strictEqual(elements['li-model-unavailable-msg'].style.display, 'block');
  assert.strictEqual(elements['li-metrics-grid'].style.display, 'none');

  // 4. API failure resilience (must not throw or crash dashboard)
  mode = 'error';
  await ctrl.loadPredictionsList();
  assert.strictEqual(elements['li-list-alert'].style.display, 'block');
  assert(elements['li-list-alert'].textContent.includes('Simulated server failure'));

  console.log('NODE_FRONTEND_TESTS_OK');
})();
"""

    proc = subprocess.run(
        [node_bin, "-e", js_test_script],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"Node frontend test failed:\nSTDOUT:{proc.stdout}\nSTDERR:{proc.stderr}"
    assert "NODE_FRONTEND_TESTS_OK" in proc.stdout
