"""Leakage-free row-level feature engineering for Quillon Lead Conversion prediction."""

from typing import Dict, List, Optional

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin

from app.ml.config import ml_config


NUMERIC_ENGINEERED_FEATURES: List[str] = [
    "distance_miles",
    "distance_log",
    "is_local_lead",
    "prequalified_flag",
    "opted_out_email_flag",
    "budget_tier_ord",
    "timeline_urgency_ord",
    "is_prequalified_urgent",
    "has_rating_specified",
    "has_vehicle_specified",
    "has_condition_specified",
    "has_timeline_specified",
    "has_budget_specified",
    "has_trade_in_specified",
    "profile_completeness_count",
    "created_hour",
    "created_dayofweek",
    "created_is_weekend",
    "created_month",
]

CATEGORICAL_ENGINEERED_FEATURES: List[str] = [
    "LeadSource",
    "Rating",
    "City",
    "State",
    "postal_prefix3",
    "Showroom__c",
    "Vehicle_Interest__c",
    "Condition_Interest__c",
    "Purchase_Timeline__c",
    "Budget_Range__c",
    "Trade_In__c",
    "Payment_Preference__c",
    "Preferred_Contact_Method__c",
]

BUDGET_ORDER_MAP: Dict[str, int] = {
    "Under $20k": 1,
    "$20k-$30k": 2,
    "$30k-$40k": 3,
    "$40k-$55k": 4,
    "$55k+": 5,
}

TIMELINE_URGENCY_MAP: Dict[str, int] = {
    "Just Browsing": 1,
    "3-6 Months": 2,
    "1-3 Months": 3,
    "Immediately": 4,
}


class LeadFeatureEngineer(BaseEstimator, TransformerMixin):
    """
    Stateless, leakage-safe transformer that enforces the prediction-time allowlist
    and generates stationary numeric + cleaned categorical features.

    All operations are row-independent so identical transformations apply during
    training, evaluation, and Stage 2 live prediction.
    """

    def __init__(self, allowed_raw_features: Optional[List[str]] = None) -> None:
        self.allowed_raw_features = allowed_raw_features

    def _effective_allowlist(self) -> List[str]:
        return (
            list(self.allowed_raw_features)
            if self.allowed_raw_features is not None
            else list(ml_config.allowed_raw_features)
        )

    def fit(self, X: pd.DataFrame, y=None) -> "LeadFeatureEngineer":
        allowlist = self._effective_allowlist()
        overlap = set(allowlist).intersection(ml_config.excluded_features.keys())
        if overlap:
            raise ValueError(f"Leakage guard triggered: excluded features present in allowlist: {sorted(overlap)}")
        self.feature_names_out_ = NUMERIC_ENGINEERED_FEATURES + CATEGORICAL_ENGINEERED_FEATURES
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        if not isinstance(X, pd.DataFrame):
            X = pd.DataFrame(X)

        allowlist = self._effective_allowlist()
        # Strictly slice to allowed columns only (prevents accidental Id/Status/OwnerId/Target leakage)
        safe_df = pd.DataFrame(index=X.index)
        for col in allowlist:
            if col in X.columns:
                safe_df[col] = X[col]
            else:
                safe_df[col] = np.nan

        out = pd.DataFrame(index=safe_df.index)

        # Numeric & behavioral intake signals
        dist = pd.to_numeric(safe_df["Distance_Miles__c"], errors="coerce").clip(lower=0.0)
        out["distance_miles"] = dist.astype(np.float32)
        out["distance_log"] = np.log1p(dist).astype(np.float32)
        out["is_local_lead"] = (dist <= 15.0).fillna(False).astype(np.float32)

        preq = safe_df["Prequalified__c"].fillna(False).astype(bool)
        opt_out = safe_df["HasOptedOutOfEmail"].fillna(False).astype(bool)
        out["prequalified_flag"] = preq.astype(np.float32)
        out["opted_out_email_flag"] = opt_out.astype(np.float32)

        budget_str = safe_df["Budget_Range__c"].astype("string")
        timeline_str = safe_df["Purchase_Timeline__c"].astype("string")
        out["budget_tier_ord"] = budget_str.map(BUDGET_ORDER_MAP).fillna(-1).astype(np.float32)
        out["timeline_urgency_ord"] = timeline_str.map(TIMELINE_URGENCY_MAP).fillna(0).astype(np.float32)
        out["is_prequalified_urgent"] = (preq & (out["timeline_urgency_ord"] >= 3)).astype(np.float32)

        # Explicit qualification completeness flags
        completeness_cols = {
            "has_rating_specified": "Rating",
            "has_vehicle_specified": "Vehicle_Interest__c",
            "has_condition_specified": "Condition_Interest__c",
            "has_timeline_specified": "Purchase_Timeline__c",
            "has_budget_specified": "Budget_Range__c",
            "has_trade_in_specified": "Trade_In__c",
        }
        completeness_sum = pd.Series(0.0, index=safe_df.index, dtype=np.float32)
        for feat_name, raw_col in completeness_cols.items():
            present = (
                safe_df[raw_col].notna()
                & (safe_df[raw_col].astype("string").str.strip() != "")
                & (safe_df[raw_col].astype("string") != "Missing")
            ).astype(np.float32)
            out[feat_name] = present
            completeness_sum = completeness_sum + present
        out["profile_completeness_count"] = completeness_sum

        # Stationary calendar intake features (avoid raw timestamp / year leakage)
        created = pd.to_datetime(safe_df["CreatedDate"], errors="coerce", utc=True)
        out["created_hour"] = created.dt.hour.astype(np.float32)
        out["created_dayofweek"] = created.dt.dayofweek.astype(np.float32)
        out["created_is_weekend"] = created.dt.dayofweek.isin([5, 6]).fillna(False).astype(np.float32)
        out["created_month"] = created.dt.month.astype(np.float32)

        # Cleaned categoricals
        postal = safe_df["PostalCode"].astype("string").fillna("Missing").str.strip()
        out["postal_prefix3"] = postal.str.slice(0, 3).replace({"": "Missing", "Mis": "Missing"}).astype(str)

        for cat_col in CATEGORICAL_ENGINEERED_FEATURES:
            if cat_col == "postal_prefix3":
                continue
            cleaned = (
                safe_df[cat_col]
                .astype("string")
                .fillna("Missing")
                .str.strip()
                .replace({"": "Missing", "<NA>": "Missing", "None": "Missing", "nan": "Missing"})
            )
            out[cat_col] = cleaned.astype(str)

        return out[NUMERIC_ENGINEERED_FEATURES + CATEGORICAL_ENGINEERED_FEATURES]

    def get_feature_names_out(self, input_features=None) -> np.ndarray:
        return np.array(NUMERIC_ENGINEERED_FEATURES + CATEGORICAL_ENGINEERED_FEATURES, dtype=object)
