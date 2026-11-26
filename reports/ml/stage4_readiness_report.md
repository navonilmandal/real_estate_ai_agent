# Stage 4 Real-Estate Dataset Readiness Report

## 1. Readiness Gate Verdict

| Readiness Stage | Status | Criteria |
| --- | --- | --- |
| **Data Collection Ready** | YES | Schema, outcome audit table, and interaction event tracking active |
| **Research Baseline Ready** | NO | >= 40 labelled leads (>= 10/class) |
| **Model Validation Ready** | NO | >= 200 labelled leads (>= 30/class) |
| **Production Deployment Ready** | NO | >= 500 non-test labelled leads (>= 75/class) |

## 2. Empirical Dataset Summary

- **Total Lead Records:** 10 (Unique IDs: 10, Duplicate leads: 0)
- **Interactive (`session-*`) vs Test/Eval Sessions:** 10 interactive / 0 test-or-eval
- **Verified Positive (`converted`):** 0
- **Verified Negative (`lost`/`disqualified`):** 0
- **Unlabelled / Unresolved Leads:** 10
- **Observed Conversion Rate (labelled only):** N/A (0 labelled)
- **Bookings Recorded:** 9 (9 confirmed, 0 cancelled — bookings are **not** treated as property sales)
- **Structured Interaction Events:** 0 (Duplicate dedupe keys: 0)
- **Invalid Timestamps:** 0

## 3. Monthly Cohort Distribution

| Month | Leads | Converted (1) | Lost/Disqualified (0) | Unlabelled |
| --- | ---: | ---: | ---: | ---: |
| 2026-08 | 3 | 0 | 0 | 3 |
| 2026-11 | 7 | 0 | 0 | 7 |

## 4. Required Next Data Collection Steps

- Collect at least 40 labelled real-estate leads (>= 10 verified sales and >= 10 closed-lost) before attempting a research baseline.
- Collect at least 200 chronologically separated labelled leads (>= 30 per class) for reliable validation & model comparison.
- Production deployment requires >= 500 genuine (non-test) matured real-estate outcomes.
