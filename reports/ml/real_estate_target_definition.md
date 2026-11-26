# Northstar AI — Real-Estate Target Definition (`Stage 4`)

## 1. Controlled Lifecycle Outcomes (`lead_outcomes`)

All real-estate funnel milestones and terminal outcomes are persisted in `lead_outcomes` (`app/db/outcome_repository.py`) using a strict controlled vocabulary (`CONTROLLED_OUTCOME_TYPES`):

| Category | Controlled `outcome_type` | Description | Verified Sale? |
| --- | --- | --- | --- |
| **Intermediate Funnel** | `qualified` | Lead verified as genuine prospective buyer | `False` |
| **Intermediate Funnel** | `site_visit_requested` | Explicit request for Gurugram site visit | `False` |
| **Intermediate Funnel** | `site_visit_booked` | Confirmed 60-minute Experience Centre appointment | `False` |
| **Intermediate Funnel** | `site_visit_completed` | Lead physically attended the scheduled site visit | `False` |
| **Intermediate Funnel** | `negotiation` | Active commercial negotiation / unit hold | `False` |
| **Positive Terminal** | `converted` | Verified property booking / closed sale | `True` (enforced) |
| **Negative Terminal** | `lost` | Disengaged, bought elsewhere, or closed-lost | `False` |
| **Negative Terminal** | `disqualified` | Invalid / non-viable / spam / outside criteria | `False` |

Controlled sources (`CONTROLLED_OUTCOME_SOURCES`): `admin_manual`, `crm_sync`, `scheduling_workflow`, `sales_executive`, `system_audit`.

## 2. Primary Target: `is_converted`

Resolved strictly via `OutcomeRepository.resolve_conversion_label(...)` and `app/ml/real_estate/label_builder.py` for each `(lead_id, observation_time)` within an `observation_window_days = 90` horizon:

1. **`is_converted = 1` (Positive):** An active `converted` outcome (`is_verified_sale = True`) occurs **strictly after** `observation_time` and `<= observation_time + 90 days`.
2. **`is_converted = 0` (Negative):** No conversion occurs in the window, AND an active terminal negative outcome (`lost` or `disqualified`) occurs **strictly after** `observation_time` and `<= observation_time + 90 days`.
3. **`is_converted = None` (Excluded / Right-Censored):**
   - Lead already reached a terminal state (`converted`, `lost`, `disqualified`) at or before `observation_time` (`already_terminal_before_observation`).
   - Only intermediate milestones exist (`qualified`, `site_visit_booked`, `site_visit_completed`, `negotiation`), OR no outcome exists yet (`unlabelled_no_outcome`).
   - Window has not yet matured (`observation_time + 90 days > snapshot_time`) without a terminal outcome (`right_censored_window_open`).
   - Cancelled site visits (`site_visit_cancelled`) are **never** equated to `converted` and are not auto-labelled as terminal sales `lost` unless an explicit `lost`/`disqualified` outcome is recorded.

## 3. Secondary Target: `site_visit_completed`

To support intermediate funnel modeling as real site-visit check-in volume matures:

- **`site_visit_completed = 1`** when an active `site_visit_completed` (or `converted`) outcome occurs strictly after `observation_time` within the observation window.
- **`site_visit_completed = 0`** only when a terminal `lost` or `disqualified` outcome occurs without a prior completed visit.
- **`site_visit_completed = None`** when unresolved or when a booking was only scheduled (`site_visit_booked`) without confirmed completion.

## 4. Audit Trail & Corrections

Outcome records are never silently mutated in place:

- Calling `OutcomeRepository.correct_outcome(...)` marks the previous record `outcome_status = "superseded"` and inserts a new active `LeadOutcomeModel` row linking `supersedes_outcome_id` to the replaced `outcome_id`, preserving `recorded_by`, `recorded_at`, `source`, and `notes`.
- Label construction queries **only** `outcome_status == "active"` rows.
