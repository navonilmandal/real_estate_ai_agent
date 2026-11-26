# Stage 1 Model Evaluation Report — Lead Conversion XGBoost

**Model Version:** `v_20261126_134059`
**Split Strategy:** Chronological CreatedDate split (train < 2026-01-01, val < 2026-05-01, test < 2026-08-01)
**Calibration Method:** isotonic

## 1. Chronological Dataset Splits

| Split | Rows | Positive Rate | Date Range |
| --- | ---: | ---: | --- |
| train | 373,376 | 38.14% | `2023-01-01 06:18:35+00:00` to `2025-12-31 23:59:59+00:00` |
| val | 50,322 | 38.25% | `2026-01-01 00:01:30+00:00` to `2026-04-30 23:56:37+00:00` |
| test | 42,239 | 38.50% | `2026-05-01 00:05:52+00:00` to `2026-07-31 23:54:45+00:00` |

## 2. Test Set Model Comparison (Unseen Future Period)

| Metric | Baseline XGBoost | Tuned XGBoost (Raw) | Final Model |
| --- | ---: | ---: | ---: |
| Accuracy | 0.7864 | 0.7868 | **0.7858** |
| Precision | 0.8319 | 0.8291 | **0.8380** |
| Recall | 0.5580 | 0.5620 | **0.5502** |
| F1-Score | 0.6679 | 0.6699 | **0.6642** |
| ROC-AUC | 0.8399 | 0.8403 | **0.8401** |
| PR-AUC | 0.8187 | 0.8189 | **0.8133** |
| Log Loss | 0.4425 | 0.4421 | **0.4431** |
| Brier Score | 0.1466 | 0.1465 | **0.1466** |
| ECE (10 bins) | 0.0072 | 0.0049 | **0.0042** |

## 3. Final Model Confusion Matrix (Threshold = 0.50)

| Actual \ Predicted | Not Converted (0) | Converted (1) |
| --- | ---: | ---: |
| **Not Converted (0)** | 24,245 | 1,730 |
| **Converted (1)** | 7,316 | 8,948 |

### Classification Report

```text
precision    recall  f1-score   support

NotConverted       0.77      0.93      0.84     25975
   Converted       0.84      0.55      0.66     16264

    accuracy                           0.79     42239
   macro avg       0.80      0.74      0.75     42239
weighted avg       0.80      0.79      0.77     42239
```

## 4. Calibration Diagnostics (10 Uniform Bins)

| Mean Predicted Prob | Observed Positive Fraction |
| ---: | ---: |
| 0.0639 | 0.0573 |
| 0.1526 | 0.1542 |
| 0.2418 | 0.2429 |
| 0.3350 | 0.3327 |
| 0.4488 | 0.4408 |
| 0.5666 | 0.5501 |
| 0.6387 | 0.6524 |
| 0.7461 | 0.7582 |
| 0.8672 | 1.0000 |
| 1.0000 | 0.9995 |

## 5. Generated Plots

- `reports/ml/roc_curve.png`
- `reports/ml/pr_curve.png`
- `reports/ml/calibration_curve.png`
- `reports/ml/feature_importance.png`
- `reports/ml/shap_summary.png`
- `reports/ml/shap_bar_importance.png`
