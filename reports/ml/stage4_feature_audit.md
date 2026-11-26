# Stage 4 Feature Audit & Leakage Prevention Report

## 1. Point-in-Time Observation Design

To eliminate post-outcome leakage in real-estate lead scoring (`app/ml/real_estate/feature_engineering.py`), every training/validation/evaluation row is anchored at an explicit cut-off:

$$\text{observation\_time} = \text{created\_at} + 24\text{ hours}$$

(`default_observation_offset_hours = 24` in `app/ml/real_estate/config.py`).

All dynamic behavioral counts, interaction recency metrics, booking histories, callbacks, follow-ups, and intermediate milestones are filtered strictly with:

$$\text{event\_timestamp} \le \text{observation\_time}$$

Events, bookings, or outcomes occurring after `observation_time` are completely invisible during feature construction.

## 2. Candidate Real-Estate Features (`28` Raw Inputs)

### Numeric Features (`24`)
1. `lead_age_hours`: Hours elapsed from `created_at` to `observation_time`.
2. `has_configuration`: Binary indicator (`configuration` present).
3. `has_budget`: Binary indicator (`budget` present).
4. `budget_crore_estimate`: Parsed INR budget in Crores (e.g., `1.5 crore` -> `1.5`, `85 lakh` -> `0.85`).
5. `has_purchase_timeline`: Binary indicator (`purchase_timeline` present).
6. `preferred_location_gurugram`: Binary indicator for Gurugram / Sector 79 preference.
7. `total_interactions`: Count of `lead_interaction_events` with `event_timestamp <= observation_time`.
8. `pricing_enquiries_count`: Count of `price_enquiry` events before cutoff.
9. `property_detail_requests_count`: Count of `property_details_requested` events before cutoff.
10. `customer_replies_count`: Count of `customer_replied` events before cutoff.
11. `followup_count`: Count of `follow_ups` / `followup_scheduled` prior to cutoff.
12. `callback_count`: Count of `human_callbacks` / `callback_requested` prior to cutoff.
13. `hours_since_last_interaction`: Recency in hours at `observation_time` (NaN -> median-imputed inside train fit).
14. `interactions_last_7d`: Interaction event count in `[observation_time - 7d, observation_time]`.
15. `interactions_last_30d`: Interaction event count in `[observation_time - 30d, observation_time]`.
16. `site_visit_requested_before_obs`: Binary flag for `site_visit_requested` prior to cutoff.
17. `site_visit_booked_count_before_obs`: Confirmed/prior bookings created `<= observation_time`.
18. `site_visit_cancelled_count_before_obs`: Cancelled booking events prior to cutoff.
19. `site_visit_completed_before_obs`: Intermediate `site_visit_completed` outcome recorded `<= observation_time`.
20. `negotiation_started_before_obs`: Intermediate `negotiation` / `negotiation_started` prior to cutoff.
21. `opted_out_before_obs`: `opted_out` event recorded `<= observation_time`.
22. `created_hour`: UTC hour of lead creation (`0–23`).
23. `created_dayofweek`: Day of week (`0–6`).
24. `created_is_weekend`: Binary weekend flag.

### Categorical Features (`4`)
1. `configuration_group`: `2 BHK`, `3 BHK`, `4 BHK`, `Other`, `Missing`
2. `budget_tier_inr`: `Under_1.5Cr`, `1.5Cr_to_2.5Cr`, `2.5Cr_to_4.0Cr`, `4.0Cr_Plus`, `Unknown`, `Missing`
3. `language`: Lead language (`en`, `hi`, etc.)
4. `lead_source`: Normalized channel source

## 3. Excluded Leakage & PII Columns (`forbidden_leakage_columns`)

| Column / Source | Exclusion Reason |
| --- | --- |
| `lead_id` | Unique row identifier; memorization risk |
| `session_id` | Encodes test/eval run identity (`session-*` vs `test*`) |
| `name`, `phone`, `email` | Direct customer PII; prohibited by privacy policy |
| `is_converted`, `site_visit_completed` | Prediction targets |
| `outcome_type`, `outcome_date` | Future terminal outcome leakage |
| `future_events_after_obs` | Events strictly after `observation_time` |
| Mutable `leads.interest_level`, `purchase_intent`, `site_visit_status` | Overwritten in place without history timestamps in `leads`; intentionally excluded from point-in-time predictive features |

## 4. Preprocessing Discipline

`app/ml/real_estate/preprocessing.py` fits `SimpleImputer(strategy="median")` + `StandardScaler()` for numeric features and `SimpleImputer(strategy="constant", fill_value="Missing")` + `OneHotEncoder(handle_unknown="ignore")` for categorical features **strictly on the chronological training split**—preventing train/validation/test distribution leakage.
