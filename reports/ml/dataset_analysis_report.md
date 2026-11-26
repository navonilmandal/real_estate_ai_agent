# Stage 1 Dataset Validation & Leakage Analysis Report

**Dataset:** Quillon Auto Group CRM (Lead.parquet)
**Rows:** 500,000 | **Columns:** 32 | **Duplicate Rows:** 0 | **Duplicate IDs:** 0
**Target Variable:** `IsConverted` (`bool`) — Positive Rate: **38.00%**

## 1. Target Distribution

| Class | Count | Share |
| --- | ---: | ---: |
| `False` | 309,993 | 62.00% |
| `True` | 190,007 | 38.00% |

## 2. Temporal Span & Right-Censoring Analysis

- **CreatedDate Range:** `2023-01-01 06:18:35+00:00` to `2026-10-01 03:58:59+00:00` (Invalid timestamps: 0)
- **Matured Cohort (`CreatedDate < 2026-08-01`):** 465,937 rows (0 open/working leads)
- **Right-Censored Snapshot Tail (`>= 2026-08-01`):** 34,063 rows (7,262 still `Open`/`Working` as of snapshot)

> **Split Decision:** Training, validation, and primary test evaluation use strictly chronological splits over the matured window (`< 2026-08-01`) so right-censored leads near the `2026-10-01` snapshot cutoff do not bias evaluation labels.

### Recent Monthly Trend

| Month | Leads | Conversion Rate | Still Open/Working |
| --- | ---: | ---: | ---: |
| 2026-01 | 10,113 | 38.36% | 0 |
| 2026-02 | 11,233 | 38.43% | 0 |
| 2026-03 | 16,856 | 37.96% | 0 |
| 2026-04 | 12,120 | 38.40% | 0 |
| 2026-05 | 15,540 | 39.59% | 0 |
| 2026-06 | 12,785 | 38.26% | 0 |
| 2026-07 | 13,914 | 37.52% | 0 |
| 2026-08 | 15,043 | 37.78% | 438 |
| 2026-09 | 18,732 | 34.22% | 6,593 |
| 2026-10 | 288 | 3.82% | 231 |

## 3. Missing Values & Column Profile

| Column | Dtype | Nulls | Null % | Unique Values | Disposition |
| --- | --- | ---: | ---: | ---: | --- |
| `Id` | `str` | 0 | 0.00% | 500,000 | EXCLUDED |
| `FirstName` | `str` | 0 | 0.00% | 690 | EXCLUDED |
| `LastName` | `str` | 0 | 0.00% | 1,000 | EXCLUDED |
| `Email` | `str` | 31,511 | 6.30% | 413,837 | EXCLUDED |
| `MobilePhone` | `str` | 39,219 | 7.84% | 414,474 | EXCLUDED |
| `City` | `str` | 0 | 0.00% | 48 | ALLOWED |
| `State` | `str` | 0 | 0.00% | 10 | ALLOWED |
| `PostalCode` | `str` | 0 | 0.00% | 384 | ALLOWED |
| `LeadSource` | `str` | 0 | 0.00% | 11 | ALLOWED |
| `Status` | `str` | 0 | 0.00% | 4 | EXCLUDED |
| `Rating` | `str` | 362,572 | 72.51% | 3 | ALLOWED |
| `OwnerId` | `str` | 0 | 0.00% | 585 | EXCLUDED |
| `Showroom__c` | `str` | 0 | 0.00% | 12 | ALLOWED |
| `Vehicle_Interest__c` | `str` | 132,877 | 26.58% | 22 | ALLOWED |
| `Condition_Interest__c` | `str` | 66,518 | 13.30% | 3 | ALLOWED |
| `Purchase_Timeline__c` | `str` | 174,613 | 34.92% | 4 | ALLOWED |
| `Budget_Range__c` | `str` | 224,563 | 44.91% | 5 | ALLOWED |
| `Trade_In__c` | `str` | 174,989 | 35.00% | 2 | ALLOWED |
| `Payment_Preference__c` | `str` | 0 | 0.00% | 4 | ALLOWED |
| `Prequalified__c` | `bool` | 0 | 0.00% | 2 | ALLOWED |
| `Preferred_Contact_Method__c` | `str` | 0 | 0.00% | 3 | ALLOWED |
| `Distance_Miles__c` | `float64` | 0 | 0.00% | 1,280 | ALLOWED |
| `IsConverted` | `bool` | 0 | 0.00% | 2 | TARGET |
| `ConvertedDate` | `object` | 309,993 | 62.00% | 1,359 | EXCLUDED |
| `ConvertedAccountId` | `str` | 309,993 | 62.00% | 181,084 | EXCLUDED |
| `ConvertedContactId` | `str` | 309,993 | 62.00% | 181,084 | EXCLUDED |
| `ConvertedOpportunityId` | `str` | 309,993 | 62.00% | 190,007 | EXCLUDED |
| `HasOptedOutOfEmail` | `bool` | 0 | 0.00% | 2 | ALLOWED |
| `Lost_Reason__c` | `str` | 197,269 | 39.45% | 7 | EXCLUDED |
| `CreatedDate` | `datetime64[us, UTC]` | 0 | 0.00% | 498,344 | ALLOWED |
| `LastModifiedDate` | `datetime64[us, UTC]` | 0 | 0.00% | 495,927 | EXCLUDED |
| `LastActivityDate` | `object` | 5,477 | 1.10% | 1,359 | EXCLUDED |

## 4. Data Leakage Audit Findings

- **`OwnerId` Deterministic Leakage:** Out of 585 unique owners, 411 have 100% conversion and 174 have 0% conversion (0 mixed). Excluded.
- **`Lost_Reason__c` Post-Outcome Leakage:** Populated on 302,731 rows with 0.00% conversion rate. Excluded.
- **`LastModifiedDate` Lifecycle Leakage:** Median days from `CreatedDate` is 1.762d for converted vs 14.758d for non-converted. Excluded.
- **`LastActivityDate` Lifecycle Leakage:** Median days from `CreatedDate` is 0.931d (converted) vs 9.14d (not converted); 5,477 nulls all non-converted. Excluded.

## 5. Excluded Columns & Justification

| Column | Reason |
| --- | --- |
| `Id` | Unique CRM record identifier; zero predictive generalization. |
| `FirstName` | Personally Identifiable Information (PII); excluded by policy. |
| `LastName` | Personally Identifiable Information (PII); excluded by policy. |
| `Email` | Personal contact PII; excluded by policy. |
| `MobilePhone` | Personal contact PII; excluded by policy. |
| `ConvertedDate` | Post-outcome field; populated exclusively when IsConverted is True. |
| `ConvertedAccountId` | Post-outcome CRM foreign key; populated only after conversion. |
| `ConvertedContactId` | Post-outcome CRM foreign key; populated only after conversion. |
| `ConvertedOpportunityId` | Post-outcome CRM foreign key; populated only after conversion. |
| `Status` | Post-outcome workflow state; 'Closed - Converted' maps 1:1 to IsConverted=True. |
| `Lost_Reason__c` | Post-outcome disposition; populated exclusively when IsConverted=False. |
| `LastModifiedDate` | Post-creation lifecycle timestamp; updated at close/conversion (median 1.76d converted vs 14.76d lost). |
| `LastActivityDate` | Post-creation outreach timestamp; reflects outcome timing and is null only on non-converted leads. |
| `OwnerId` | Deterministic CRM workflow leakage; 411 owners have 100% conversion and 174 owners have 0% conversion. |
