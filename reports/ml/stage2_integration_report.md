# Stage 2 Integration Report — Live Lead Prediction & Northstar Integration

## 1. Overview
Stage 2 integrates the immutable Stage 1 XGBoost Lead Conversion model (`v_20261126_134059`) into **Northstar AI — Real Estate AI Sales Assistant** for offline/prototype lead propensity scoring, prediction history persistence, controlled lifecycle triggers, admin-only APIs, and on-demand SHAP explainability.

> **Important Prototype Disclaimer:** Scores are labeled **`Prototype Lead Propensity Score`** (`automotive_crm_derived_lead_propensity`) because the underlying XGBoost model was trained on Quillon Auto Group synthetic automotive CRM data (`Lead.parquet`) and has not yet been calibrated or validated on real Northstar Gurugram residential sales conversions.

---

## 2. Inspected Northstar Lead Architecture
- **Lead State (`leads` / `LeadModel`)**: Tracks `lead_id` (`NS-L-...`), `session_id`, PII (`name`, `phone`, `email`), property preferences (`configuration`, `budget`), qualification signals (`interest_level`, `purchase_intent`, `language`), workflow flags (`site_visit_requested`, `site_visit_status`, `human_requested`, `opted_out`), and timestamps (`created_at`, `updated_at`).
- **Related Behavioral Tables**: `site_visit_bookings`, `human_callbacks`, `follow_ups`, `chat_messages`.
- **Auth**: Existing admin JWT bearer token authentication via `get_current_admin` (`app/api/auth.py`).

---

## 3. Feature Mapping & Domain Mismatch Handling
Implemented in [`app/ml/live_feature_extractor.py`](../../app/ml/live_feature_extractor.py):

### Available & Semantically Valid Mappings (6 / 17 Stage 1 Raw Features)
| Stage 1 Feature | Northstar Source | Mapping Method | Limitations |
| --- | --- | --- | --- |
| `CreatedDate` | `LeadModel.created_at` | UTC ISO-8601 timestamp | Intake clock patterns come from US auto CRM traffic |
| `Rating` | `LeadModel.interest_level` | `high->Hot`, `medium->Warm`, `low->Cold` | Northstar defaults leads to `medium` (`Warm`), whereas Quillon leaves 72.5% null |
| `Purchase_Timeline__c` | `purchase_intent`, `site_visit_requested`, `site_visit_status` | Confirmed/requested visit or `ready` -> `Immediately`; `evaluating` -> `1-3 Months`; `exploring` -> `3-6 Months`; `browsing` -> `Just Browsing` | Real-estate cycles are longer than dealership cycles |
| `HasOptedOutOfEmail` | `LeadModel.opted_out` | Direct boolean | Exact semantic match |
| `LeadSource` | Digital assistant channel | Fixed `"Website"` (`Walk-In` is never fabricated) | All AI chat/voice leads share the digital channel |
| `Preferred_Contact_Method__c` | `LeadModel.human_requested` | `"Phone"` when human callback requested, else `None` (`Missing`) | Only reflects explicit escalation requests |

### Unavailable / Semantically Incompatible Features (Left as `None` / Missing)
- **Automotive / Product / Budget Mismatch**: `Vehicle_Interest__c` (never mapped to `2 BHK`/`3 BHK`), `Condition_Interest__c`, `Showroom__c`, `Trade_In__c`, `Budget_Range__c` (Gurugram INR Crore budgets are incompatible with Quillon USD car buckets `$20k-$55k+`), `Payment_Preference__c`, `Prequalified__c`.
- **Geographic Mismatch**: `City`, `State`, `PostalCode`, `Distance_Miles__c` (left `None` so Stage 1 imputes/encodes cleanly without fabricating US locations).
- **Strict PII Exclusion**: `lead_id`, `session_id`, `name`, `email`, and `phone` are never passed to the model or stored inside `feature_snapshot`.

---

## 4. Database Changes (`LeadPredictionModel`)
- Added additive table `lead_predictions` in `app/db/models.py` (automatically created by existing `Base.metadata.create_all` in `init_db()` and `migrate_db()` without modifying existing tables or losing existing rows).
- Repository [`app/db/prediction_repository.py`](../../app/db/prediction_repository.py) provides:
  - Historical storage tied to `leads.lead_id` with `model_version`, `prediction_timestamp`, `prediction_source`, `feature_hash` (deduplication), privacy-safe `feature_snapshot`, and lazy cached `explanation_summary`.
  - Paginated listing, per-lead latest retrieval, per-lead history retrieval, and safe handling for missing leads.

---

## 5. Model Loading, Triggers, & Monitoring
- **Prediction Service ([`app/ml/prediction_service.py`](../../app/ml/prediction_service.py))**:
  - Thread-safe lazy singleton loads the latest valid version (`v_20261126_134059`) once via `app/ml/model_manager.py`, validates `feature_schema.json`, caches `LeadConversionPredictor` & lazy `LeadConversionExplainer`, and tracks prediction counts, failure counts, and timestamps.
  - Never trains/retrains at startup.
- **Controlled Triggers**:
  - Triggered asynchronously/non-blocking via `safe_trigger_prediction` ONLY on meaningful lifecycle events: new lead creation (`lead_created`), changes to behavioral/intent lead columns (`lead_updated`), site visit booking confirmation (`site_visit_booked`), booking cancellation (`site_visit_cancelled`), and follow-up scheduling (`followup_scheduled`).
  - Minor chat messages or PII-only updates (`name`/`email`/`phone`) do **not** trigger redundant inference.
  - Booking triggers run **after** `BEGIN IMMEDIATE` transactions commit to prevent SQLite write lock contention.
  - All ML errors are caught and logged so lead creation, chat, and scheduling never fail if ML artifacts are missing or corrupted.

---

## 6. Admin-Only APIs (`app/api/lead_prediction.py`)
All endpoints require `Depends(get_current_admin)` (existing JWT admin auth) and never expose customer PII:
- `GET /api/admin/ml/status`
- `GET /api/admin/ml/feature-mapping`
- `GET /api/admin/ml/metrics`
- `GET /api/admin/leads/predictions?latest_only=true&limit=50&offset=0`
- `GET /api/admin/leads/{lead_id}/prediction`
- `GET /api/admin/leads/{lead_id}/prediction/history?limit=50&offset=0`
- `POST /api/admin/leads/{lead_id}/prediction/refresh`
- `GET /api/admin/leads/{lead_id}/prediction/explain?top_k=6`

---

## 7. SHAP Explanation Behavior
- Reuses Stage 1 `LeadConversionExplainer` (`shap.TreeExplainer`) strictly on demand when an admin calls `/api/admin/leads/{lead_id}/prediction/explain`.
- Uses the exact same `extract_northstar_features` + Stage 1 `preprocessing_pipeline`.
- Caches explanations inside `lead_predictions.explanation_summary` keyed by `model_version` + `feature_hash`.
- Explicitly flags `explanation_validity: "limited_cross_domain"` and notes that SHAP values represent statistical associations on synthetic auto CRM data, not causality.

---

## 8. Limitations Before Stage 3
1. **Cross-Domain Calibration**: Propensity scores reflect Quillon auto CRM priors (`6 / 17` raw features populated) until real Northstar sales outcomes are collected for domain-native retraining.
2. **UI Presentation**: Stage 2 intentionally omits UI widgets; Stage 3 will surface scores, timelines, and prototype disclaimers inside the admin dashboard.
