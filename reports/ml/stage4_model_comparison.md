# Stage 4 Model Comparison & Safe Replacement Strategy

## 1. Current Comparison Summary

| Dimension | Stage 1 Automotive Prototype (`v_20261126_134059`) | Stage 4 Real-Estate Candidate (`app/ml/real_estate/`) |
| --- | --- | --- |
| **Model Registry Path** | `models/lead_scoring/registry.json` | `models/real_estate_lead_scoring/candidate_registry.json` |
| **Training Dataset** | Quillon Auto Group CRM (`Lead.parquet`, 500,000 synthetic automotive rows) | Northstar Gurugram real-estate SQLite leads + audited `lead_outcomes` & `lead_interaction_events` |
| **Target Definition** | Automotive CRM `IsConverted` | Audited real-estate sale `is_converted` (verified `converted` vs `lost`/`disqualified` within 90d) |
| **Current Status** | **Active Prototype in Stage 2/3** | **Not Trained — Blocked by Readiness Gate** (`0` verified sales, `0` closed-lost outcomes) |
| **Observed Metrics** | `ROC-AUC = 0.840099`, `PR-AUC = 0.813288`, `Brier = 0.146635` (measured on Quillon automotive CRM test split — **not valid for real estate**) | Pending (`research_baseline_ready = False`, requires `>= 40` labelled leads with `>= 10` per class; `model_validation_ready = False`, requires `>= 200` with `>= 30` per class) |
| **Production Approval** | Experimental prototype only | `approved_for_production = False` |

## 2. Empirical Readiness Result on Live `northstar_sales.db`

Running `python -m app.ml.real_estate.data_validation --exclude-test-sessions` and `python -m app.ml.real_estate.train --exclude-test-sessions` on `2026-11-26` confirmed:

- **Interactive real-estate leads (`session-*`):** `10` (`3` from `2026-08`, `7` from `2026-11`), plus `366` test/eval leads when `--exclude-test-sessions` is omitted (`376` total).
- **Verified Positives (`converted`) / Negatives (`lost`/`disqualified`):** `0` / `0`.
- **Site Visit Bookings (`9` interactive / `90` total):** Left unlabelled because bookings are intermediate actions, not verified property purchases.
- **Outcome:** Training cleanly exited without producing a spurious model (`training skipped: insufficient_verified_real_estate_outcomes`), preserving Stage 1–3 runtime behavior.

## 3. Benchmarks & Model Selection Criteria (Once Labelled Data Matures)

When `python -m app.ml.real_estate.train` passes the readiness gate, the pipeline trains and compares three chronological benchmarks (`chronological_grouped_split`: 65% train / 15% val / 20% test, grouped by `lead_id` and sorted by `created_at`):

1. **Majority/Prior Baseline (`DummyClassifier(strategy="prior")`)**
2. **Regularized Linear Baseline (`LogisticRegression(max_iter=1000, class_weight="balanced")`)**
3. **Real-Estate XGBoost Classifier (`XGBClassifier`)** + real-estate-native SHAP `TreeExplainer` (`app/ml/real_estate/explain.py`)

## 4. Safe Prototype Replacement Protocol

Stage 4 **does not** overwrite `models/lead_scoring/` or auto-promote any model. Replacing the Stage 1 automotive prototype requires **all** of the following gates:

1. **Data Volume Gate (`production_deployment_ready`):** `>= 500` genuine non-test labelled leads (`>= 75` verified conversions and `>= 75` verified closed-lost/disqualified).
2. **Quantitative Outperformance Gate:** Candidate XGBoost must exceed both Dummy Prior and Logistic Regression on an untouched chronological hold-out cohort across `PR-AUC`, `ROC-AUC`, calibration (`Brier Score`), and top-decile lift (`Lift@10%` / `Lift@20%`).
3. **Leakage & Stability Audit:** Zero PII/identifier features, monotonic point-in-time feature cutoffs, and SHAP stability review.
4. **Manual Shadow Rollout & Promotion:** Verify offline candidate metrics under `models/real_estate_lead_scoring/`, update Stage 2 adapter/dashboard labels from "Prototype Automotive Propensity" to validated real-estate scoring only after explicit human sign-off (`approved_for_production = True`).
