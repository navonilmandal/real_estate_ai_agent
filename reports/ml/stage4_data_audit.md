# Stage 4 Data Audit — Northstar AI Real-Estate Lead Lifecycle

## 1. Existing Data Sources Inspected

During Stage 4 auditing of `northstar_sales.db` and the Northstar AI codebase (`app/db/models.py`, `app/db/repositories.py`, `app/scheduling/scheduler.py`, `app/tools/booking.py`, `app/agent/`), the following operational tables were inspected:

| Table | Role in Northstar AI | Observed Row Count |
| --- | --- | ---: |
| `leads` | Core customer lead record & extracted chat state | 376 |
| `site_visit_bookings` | Transactional 60-minute Experience Centre bookings | 90 |
| `human_callbacks` | Escalated human sales callback requests | 20 |
| `follow_ups` | Scheduled follow-up reminders | 13 |
| `chat_messages` | Raw conversation turns (`user` / `agent`) | 930 |
| `workers` | Experience Centre sales executives | 10 |
| `worker_time_off` | Scheduled worker unavailability windows | 0 |
| `lead_predictions` | Stage 2 prototype ML propensity logs | 6 |
| `admin_users` | Authenticated admin accounts | 1 |

## 2. Interactive vs. Automated Test/Eval Session Breakdown

Inspection of `session_id` prefixes shows heavy historical pollution from automated test suites and LLM evaluation runs:

- **All `leads` rows (`exclude_test_sessions=False`):** `376` (`0` duplicate `lead_id`s, `0` invalid timestamps)
  - **Interactive (`session-*`) leads:** `10` (`2.66%`)
  - **Test/Eval-prefixed leads:** `366` (`97.34%`)
- **Monthly Cohort Distribution (Full / Interactive-Only):**
  - `2026-08`: `318` total leads / `3` interactive leads (`0` labelled)
  - `2026-11`: `58` total leads / `7` interactive leads (`0` labelled)
- **Lead Source Distribution:** All `376` existing records have `lead_source = "Website Assistant"`.

## 3. Available Lead Attributes & Missingness

On `LeadModel` (`leads`):

- **Identifiers & PII (excluded from ML features):** `lead_id`, `session_id`, `name`, `phone`, `email`
- **Profile & Preference Fields:** `configuration`, `budget`, `language` (`preferred_location`, `purchase_timeline`, and `lead_source` columns are not yet present on `LeadModel`; `preferred_location_gurugram` and `has_purchase_timeline` are derived from structured events/`purchase_intent`, and `lead_source` defaults to `"Website Assistant"`)
- **Mutable Lifecycle / Snapshot State (leakage-prone if read unguarded):** `interest_level`, `purchase_intent`, `site_visit_requested`, `site_visit_status`, `human_requested`, `opted_out`, `created_at`, `updated_at`

Observed missingness before training:

| Field | Null Count (All 376) | Null % (All 376) | Null Count (10 Interactive) | Null % (10 Interactive) |
| --- | ---: | ---: | ---: | ---: |
| `configuration` | 297 | 78.99% | 4 | 40.0% |
| `budget` | 343 | 91.22% | 6 | 60.0% |
| `interest_level` | 0 | 0.0% | 0 | 0.0% |
| `purchase_intent` | 0 | 0.0% | 0 | 0.0% |

## 4. Historical Outcomes & Critical Gaps Found

1. **Zero Verified Real-Estate Sale Labels:** Prior to Stage 4, Northstar had **no** dedicated conversion outcome table. `site_visit_bookings` contains `81` `confirmed` and `9` `cancelled` bookings (`0` completed check-ins), `human_callbacks` has `20` rows (all `requested`), and `follow_ups` has `13` rows (all `scheduled`).
2. **Site Visit Booking != Property Purchase:** A booked Experience Centre visit (`site_visit_status = "confirmed"`) is an early-funnel milestone, not a closed property sale (`is_converted`).
3. **No Structured Non-PII Interaction Event Log:** Chat engagement was previously stored only as free-text `chat_messages` (`538` user turns, `392` agent turns), with no timestamped structured behavioral event table (`price_enquiry`, `property_details_requested`, `customer_replied`, etc.).
4. **Mutable Lead Fields:** `interest_level`, `purchase_intent`, and `site_visit_status` on `leads` are overwritten in place on updates, making unguarded reads unsuitable for historical point-in-time ML training.

## 5. Stage 4 Data Collection Remediation Implemented

To close these gaps without disturbing existing chat, RAG, booking, or voice flows:

1. Added `lead_outcomes` (`LeadOutcomeModel`) & `OutcomeRepository` (`app/db/outcome_repository.py`) with controlled lifecycle stages, verified-sale flag, duplicate prevention, and audit-trailed corrections (`superseded` + `supersedes_outcome_id`).
2. Added `lead_interaction_events` (`LeadInteractionEventModel`) & `InteractionEventRepository` (`app/db/interaction_repository.py`) with deduplicated (`dedupe_key` SHA-256), privacy-safe structured events (zero chat message text or PII).
3. Wired non-blocking post-commit hooks into `LeadRepository`, `EscalationRepository`, `FollowUpRepository`, `ChatHistoryRepository`, and `SchedulingService`.
4. Added JWT-protected admin APIs (`app/api/outcomes.py`) to record/correct real-estate outcomes and monitor readiness (`GET /api/admin/ml/real-estate/readiness`).
