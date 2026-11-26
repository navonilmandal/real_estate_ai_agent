"""Offline candidate predictor for Stage 4 real-estate XGBoost models (not auto-promoted)."""

from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import numpy as np
import pandas as pd

from app.ml.real_estate.model_manager import load_real_estate_candidate


class RealEstateLeadPredictor:
    """Offline predictor loading from `models/real_estate_lead_scoring/` candidate registry."""

    def __init__(self, xgb_model: Any, preprocessing_pipeline: Any, metadata: Dict[str, Any]) -> None:
        self.model = xgb_model
        self.preprocessing_pipeline = preprocessing_pipeline
        self.metadata = metadata
        self.version = metadata.get("model_version", "unknown")

    @classmethod
    def from_saved_candidate(
        cls,
        version: Optional[str] = None,
        models_dir: Optional[Union[str, Path]] = None,
    ) -> "RealEstateLeadPredictor":
        art = load_real_estate_candidate(version=version, models_dir=models_dir)
        return cls(
            xgb_model=art["xgb_model"],
            preprocessing_pipeline=art["preprocessing_pipeline"],
            metadata=art["metadata"],
        )

    def predict_proba(self, df: pd.DataFrame) -> np.ndarray:
        if df.empty:
            return np.array([], dtype=float)
        X_trans = self.preprocessing_pipeline.transform(df)
        probs = np.asarray(self.model.predict_proba(X_trans)[:, 1], dtype=float)
        return np.clip(probs, 0.0, 1.0)

    def predict_records(self, records: Union[Dict[str, Any], List[Dict[str, Any]], pd.DataFrame]) -> List[Dict[str, Any]]:
        df = records.copy() if isinstance(records, pd.DataFrame) else pd.DataFrame([records] if isinstance(records, dict) else records)
        probs = self.predict_proba(df)
        return [
            {
                "conversion_probability": round(float(p), 6),
                "model_version": self.version,
                "model_status": self.metadata.get("model_status", "candidate_unpromoted"),
            }
            for p in probs
        ]
