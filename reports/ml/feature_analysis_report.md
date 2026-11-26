# Stage 1 Feature Engineering & Attribution Analysis Report

**Model Version:** `v_20261126_134059`

## 1. Top XGBoost Gain Feature Importances

| Rank | Feature | Average Gain | Split Count |
| ---: | --- | ---: | ---: |
| 1 | `LeadSource_Walk-In` | 6338.4092 | 151 |
| 2 | `Rating_Hot` | 2178.0134 | 80 |
| 3 | `Rating_Warm` | 418.5332 | 99 |
| 4 | `Purchase_Timeline__c_Just Browsing` | 254.6220 | 124 |
| 5 | `Purchase_Timeline__c_Immediately` | 250.3457 | 33 |
| 6 | `LeadSource_Third-Party Marketplace` | 217.3825 | 95 |
| 7 | `LeadSource_Phone Inquiry` | 180.4788 | 182 |
| 8 | `LeadSource_Social Media` | 179.2197 | 96 |
| 9 | `timeline_urgency_ord` | 149.8663 | 362 |
| 10 | `Rating_Cold` | 119.9009 | 111 |
| 11 | `Purchase_Timeline__c_3-6 Months` | 114.2958 | 89 |
| 12 | `has_rating_specified` | 93.5797 | 365 |
| 13 | `Rating_Missing` | 88.4000 | 57 |
| 14 | `LeadSource_Website` | 79.9855 | 55 |
| 15 | `LeadSource_Paid Search` | 61.4132 | 56 |
| 16 | `is_prequalified_urgent` | 52.7721 | 25 |
| 17 | `prequalified_flag` | 52.5608 | 157 |
| 18 | `LeadSource_Referral` | 37.1227 | 119 |
| 19 | `Preferred_Contact_Method__c_Email` | 36.7420 | 111 |
| 20 | `has_vehicle_specified` | 36.6556 | 29 |
| 21 | `LeadSource_Chat` | 32.9817 | 59 |
| 22 | `created_hour` | 29.6125 | 520 |
| 23 | `LeadSource_Repeat Customer` | 24.0602 | 86 |
| 24 | `is_local_lead` | 22.3081 | 2 |
| 25 | `LeadSource_OEM Referral` | 21.4143 | 59 |

## 2. Global SHAP Importance (Mean |SHAP| in Log-Odds)

> **Causal Disclaimer:** SHAP values quantify statistical model attributions conditional on correlated inputs and do **not** establish causal relationships.

| Rank | Feature | Mean |SHAP| |
| ---: | --- | ---: |
| 1 | `LeadSource_Walk-In` | 1.544726 |
| 2 | `Rating_Hot` | 0.225982 |
| 3 | `timeline_urgency_ord` | 0.198086 |
| 4 | `has_rating_specified` | 0.174512 |
| 5 | `Purchase_Timeline__c_Just Browsing` | 0.102228 |
| 6 | `LeadSource_Third-Party Marketplace` | 0.096295 |
| 7 | `LeadSource_Phone Inquiry` | 0.092336 |
| 8 | `prequalified_flag` | 0.074012 |
| 9 | `Preferred_Contact_Method__c_Email` | 0.071982 |
| 10 | `LeadSource_Social Media` | 0.071561 |
| 11 | `Rating_Warm` | 0.071031 |
| 12 | `distance_miles` | 0.063520 |
| 13 | `created_hour` | 0.045408 |
| 14 | `Purchase_Timeline__c_Immediately` | 0.043887 |
| 15 | `Rating_Cold` | 0.037604 |
| 16 | `Purchase_Timeline__c_3-6 Months` | 0.035383 |
| 17 | `Trade_In__c_Yes` | 0.032505 |
| 18 | `Trade_In__c_No` | 0.032325 |
| 19 | `LeadSource_Referral` | 0.030147 |
| 20 | `LeadSource_Paid Search` | 0.023588 |
| 21 | `Rating_Missing` | 0.021593 |
| 22 | `LeadSource_Chat` | 0.018064 |
| 23 | `created_dayofweek` | 0.015985 |
| 24 | `LeadSource_OEM Referral` | 0.014175 |
| 25 | `Budget_Range__c_Under $20k` | 0.013725 |
