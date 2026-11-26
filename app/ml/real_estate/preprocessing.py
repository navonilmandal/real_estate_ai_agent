"""Leakage-safe preprocessing pipeline for real-estate lead conversion models."""

from typing import List, Optional

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from app.ml.real_estate.config import real_estate_ml_config


class RealEstateFeatureSelector(BaseEstimator, TransformerMixin):
    """Strictly selects real-estate allowlist columns and blocks any leakage/PII fields."""

    def fit(self, X: pd.DataFrame, y=None) -> "RealEstateFeatureSelector":
        self.expected_columns_ = (
            list(real_estate_ml_config.numeric_features)
            + list(real_estate_ml_config.categorical_features)
        )
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        df = X if isinstance(X, pd.DataFrame) else pd.DataFrame(X)
        out = pd.DataFrame(index=df.index)
        for col in real_estate_ml_config.numeric_features:
            out[col] = pd.to_numeric(df[col], errors="coerce") if col in df.columns else np.nan
        for col in real_estate_ml_config.categorical_features:
            if col in df.columns:
                out[col] = (
                    df[col]
                    .astype("string")
                    .fillna("Missing")
                    .str.strip()
                    .replace({"": "Missing", "<NA>": "Missing", "None": "Missing", "nan": "Missing"})
                    .astype(str)
                )
            else:
                out[col] = "Missing"
        return out


def build_real_estate_preprocessor(min_frequency: Optional[float] = None) -> Pipeline:
    """Build reusable preprocessor supporting both Logistic Regression (scaled numerics) and XGBoost."""
    num_pipe = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
    )
    ohe_kwargs = {"handle_unknown": "infrequent_if_exist", "sparse_output": False, "dtype": np.float32}
    if min_frequency is not None:
        ohe_kwargs["min_frequency"] = min_frequency

    cat_pipe = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="constant", fill_value="Missing")),
            ("onehot", OneHotEncoder(**ohe_kwargs)),
        ]
    )

    ct = ColumnTransformer(
        transformers=[
            ("num", num_pipe, list(real_estate_ml_config.numeric_features)),
            ("cat", cat_pipe, list(real_estate_ml_config.categorical_features)),
        ],
        remainder="drop",
        verbose_feature_names_out=False,
    )

    return Pipeline(
        steps=[
            ("selector", RealEstateFeatureSelector()),
            ("column_transformer", ct),
        ]
    )


def get_real_estate_feature_names(fitted_pipeline: Pipeline) -> List[str]:
    ct: ColumnTransformer = fitted_pipeline.named_steps["column_transformer"]
    return [str(c) for c in ct.get_feature_names_out()]
