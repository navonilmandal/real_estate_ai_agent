"""Scikit-learn preprocessing pipeline for Lead Conversion XGBoost training and inference."""

from typing import List, Optional

import numpy as np
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from app.ml.config import ml_config
from app.ml.feature_engineering import (
    CATEGORICAL_ENGINEERED_FEATURES,
    NUMERIC_ENGINEERED_FEATURES,
    LeadFeatureEngineer,
)


def build_preprocessing_pipeline(
    min_category_frequency: Optional[float] = None,
) -> Pipeline:
    """
    Build an unfitted, reusable preprocessing pipeline:
      1) Stateless row-level allowlist enforcement & feature engineering
      2) Median imputation for numeric columns
      3) Constant imputation + frequency-thresholded OneHotEncoder for categorical columns
    """
    min_freq = (
        min_category_frequency
        if min_category_frequency is not None
        else ml_config.min_category_frequency
    )

    numeric_transformer = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
        ]
    )

    categorical_transformer = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="constant", fill_value="Missing")),
            (
                "onehot",
                OneHotEncoder(
                    handle_unknown="infrequent_if_exist",
                    min_frequency=min_freq,
                    sparse_output=False,
                    dtype=np.float32,
                ),
            ),
        ]
    )

    column_transformer = ColumnTransformer(
        transformers=[
            ("num", numeric_transformer, NUMERIC_ENGINEERED_FEATURES),
            ("cat", categorical_transformer, CATEGORICAL_ENGINEERED_FEATURES),
        ],
        remainder="drop",
        verbose_feature_names_out=False,
    )

    return Pipeline(
        steps=[
            ("feature_engineer", LeadFeatureEngineer()),
            ("column_transformer", column_transformer),
        ]
    )


def get_transformed_feature_names(fitted_pipeline: Pipeline) -> List[str]:
    """Extract ordered feature names from a fitted preprocessing pipeline."""
    ct: ColumnTransformer = fitted_pipeline.named_steps["column_transformer"]
    try:
        return [str(name) for name in ct.get_feature_names_out()]
    except Exception:
        return []


class ProbabilityCalibrator:
    """
    Post-hoc probability calibrator fitted strictly on validation predictions (never test).
    Supports 'platt' (logistic regression on log-odds) and 'isotonic' calibration.
    """

    def __init__(self, method: str = "isotonic") -> None:
        if method not in {"platt", "isotonic"}:
            raise ValueError(f"Unsupported calibration method '{method}'. Expected 'platt' or 'isotonic'.")
        self.method = method
        self._model = None

    def fit(self, raw_probs: np.ndarray, y_true: np.ndarray) -> "ProbabilityCalibrator":
        probs = np.clip(np.asarray(raw_probs, dtype=float), 1e-6, 1.0 - 1e-6)
        y_arr = np.asarray(y_true, dtype=int)

        if self.method == "isotonic":
            iso = IsotonicRegression(y_min=0.0, y_max=1.0, out_of_bounds="clip")
            iso.fit(probs, y_arr)
            self._model = iso
        else:
            logits = np.log(probs / (1.0 - probs)).reshape(-1, 1)
            lr = LogisticRegression(C=1.0, solver="lbfgs")
            lr.fit(logits, y_arr)
            self._model = lr
        return self

    def predict_proba(self, raw_probs: np.ndarray) -> np.ndarray:
        if self._model is None:
            raise RuntimeError("ProbabilityCalibrator has not been fitted yet.")
        probs = np.clip(np.asarray(raw_probs, dtype=float), 1e-6, 1.0 - 1e-6)
        if self.method == "isotonic":
            calibrated = self._model.predict(probs)
        else:
            logits = np.log(probs / (1.0 - probs)).reshape(-1, 1)
            calibrated = self._model.predict_proba(logits)[:, 1]
        return np.clip(np.asarray(calibrated, dtype=float), 0.0, 1.0)

