"""Real-estate-native SHAP TreeExplainer module (separate from Stage 1 automotive SHAP)."""

from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import numpy as np
import pandas as pd

from app.ml.explain import _import_shap
from app.ml.real_estate.model_manager import load_real_estate_candidate


class RealEstateExplainer:
    """Computes SHAP attributions strictly on a real-estate-trained XGBoost candidate."""

    def __init__(self, xgb_model: Any, preprocessing_pipeline: Any, feature_names: List[str]) -> None:
        shap = _import_shap()
        self.shap = shap
        self.model = xgb_model
        self.preprocessing_pipeline = preprocessing_pipeline
        self.feature_names = list(feature_names)
        self.explainer = shap.TreeExplainer(self.model)

    @classmethod
    def from_saved_candidate(
        cls,
        version: Optional[str] = None,
        models_dir: Optional[Union[str, Path]] = None,
    ) -> "RealEstateExplainer":
        art = load_real_estate_candidate(version=version, models_dir=models_dir)
        return cls(
            xgb_model=art["xgb_model"],
            preprocessing_pipeline=art["preprocessing_pipeline"],
            feature_names=art["feature_schema"].get("transformed_feature_names", []),
        )

    def explain_instance(self, row: Union[Dict[str, Any], pd.DataFrame], top_k: int = 6) -> Dict[str, Any]:
        df = row.copy() if isinstance(row, pd.DataFrame) else pd.DataFrame([row])
        X_trans = self.preprocessing_pipeline.transform(df)
        prob = float(self.model.predict_proba(X_trans)[0, 1])

        vals = self.explainer.shap_values(X_trans)
        if isinstance(vals, list):
            s_arr = np.asarray(vals[-1], dtype=float)[0]
        else:
            s_arr = np.asarray(vals, dtype=float)
            s_arr = s_arr[0, :, -1] if s_arr.ndim == 3 else s_arr[0]

        contribs = [
            {
                "feature": fname,
                "feature_value": round(float(fval), 4),
                "shap_value": round(float(sval), 6),
                "direction": "positive" if sval >= 0 else "negative",
            }
            for fname, sval, fval in zip(self.feature_names, s_arr, X_trans[0])
        ]
        positives = sorted([c for c in contribs if c["shap_value"] > 0], key=lambda c: c["shap_value"], reverse=True)[:top_k]
        negatives = sorted([c for c in contribs if c["shap_value"] < 0], key=lambda c: c["shap_value"])[:top_k]

        return {
            "predicted_probability": round(prob, 6),
            "positive_contributors": positives,
            "negative_contributors": negatives,
            "causal_disclaimer": "SHAP attributions describe statistical model behavior, not causal effects.",
        }
