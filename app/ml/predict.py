"""Reusable offline Lead Conversion predictor and Stage 2 Northstar input adapter."""

import argparse
import datetime
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import numpy as np
import pandas as pd

from app.ml.config import ml_config
from app.ml.model_manager import load_model_artifacts

logger = logging.getLogger(__name__)


class NorthstarLeadAdapter:
    """
    Offline contract translating Northstar AI lead attributes into the Quillon-trained
    Stage 1 feature schema for future Stage 2 live scoring.

    Note: Stage 1 does NOT connect this adapter to Northstar's runtime API or DB.
    """

    INTEREST_TO_RATING = {
        "high": "Hot",
        "medium": "Warm",
        "low": "Cold",
    }

    INTENT_TO_TIMELINE = {
        "ready": "Immediately",
        "site_visit": "Immediately",
        "high": "1-3 Months",
        "evaluating": "1-3 Months",
        "exploring": "3-6 Months",
        "browsing": "Just Browsing",
    }

    @classmethod
    def to_model_record(cls, northstar_lead: Dict[str, Any]) -> Dict[str, Any]:
        """Map Northstar lead fields into the prediction-time allowlist dictionary."""
        interest = str(northstar_lead.get("interest_level") or "").strip().lower()
        intent = str(northstar_lead.get("purchase_intent") or "").strip().lower()
        site_visit_req = bool(northstar_lead.get("site_visit_requested", False))

        timeline = cls.INTENT_TO_TIMELINE.get(intent)
        if site_visit_req and not timeline:
            timeline = "Immediately"

        created_at = northstar_lead.get("created_at") or datetime.datetime.now(datetime.timezone.utc).isoformat()

        return {
            "LeadSource": northstar_lead.get("lead_source") or "Website",
            "Rating": cls.INTEREST_TO_RATING.get(interest),
            "City": northstar_lead.get("city") or "Gurugram",
            "State": northstar_lead.get("state") or "HR",
            "PostalCode": northstar_lead.get("postal_code") or "122004",
            "Showroom__c": northstar_lead.get("showroom") or "Northstar One Sector 79",
            "Vehicle_Interest__c": northstar_lead.get("configuration"),
            "Condition_Interest__c": "New",
            "Purchase_Timeline__c": timeline,
            "Budget_Range__c": cls._map_budget(northstar_lead.get("budget")),
            "Trade_In__c": None,
            "Payment_Preference__c": northstar_lead.get("payment_preference") or "Finance",
            "Prequalified__c": bool(northstar_lead.get("prequalified", False)),
            "Preferred_Contact_Method__c": northstar_lead.get("preferred_contact_method") or "Phone",
            "Distance_Miles__c": float(northstar_lead.get("distance_miles", 10.0)),
            "HasOptedOutOfEmail": bool(northstar_lead.get("opted_out", False)),
            "CreatedDate": created_at,
        }

    @staticmethod
    def _map_budget(budget_raw: Optional[str]) -> Optional[str]:
        if not budget_raw:
            return None
        text = str(budget_raw).lower()
        if any(tok in text for tok in ("3 cr", "3.5", "4 cr", "5 cr")):
            return "$55k+"
        if any(tok in text for tok in ("2 cr", "2.5", "2.95")):
            return "$40k-$55k"
        if any(tok in text for tok in ("1.5", "1.75", "1.8")):
            return "$30k-$40k"
        if any(tok in text for tok in ("1 cr", "1.2", "1.35")):
            return "$20k-$30k"
        return None


class LeadConversionPredictor:
    """Loads persisted preprocessing + XGBoost artifacts to score new lead records."""

    def __init__(
        self,
        model: Any,
        preprocessing_pipeline: Any,
        feature_schema: Dict[str, Any],
        metadata: Dict[str, Any],
        calibrator: Any = None,
    ) -> None:
        self.model = model
        self.preprocessing_pipeline = preprocessing_pipeline
        self.feature_schema = feature_schema
        self.metadata = metadata
        self.calibrator = calibrator
        self.version = metadata.get("model_version", "unknown")

    @classmethod
    def from_saved_model(
        cls,
        version: Optional[str] = None,
        models_dir: Optional[Union[str, Path]] = None,
    ) -> "LeadConversionPredictor":
        artifacts = load_model_artifacts(version=version, models_dir=models_dir)
        return cls(
            model=artifacts["model"],
            preprocessing_pipeline=artifacts["preprocessing_pipeline"],
            feature_schema=artifacts["feature_schema"],
            metadata=artifacts["metadata"],
            calibrator=artifacts.get("calibrator"),
        )

    def predict_proba(self, df: pd.DataFrame) -> np.ndarray:
        """Return calibrated (if fitted) conversion probabilities strictly within [0.0, 1.0]."""
        if df.empty:
            return np.array([], dtype=float)
        X_trans = self.preprocessing_pipeline.transform(df)
        raw_probs = np.asarray(self.model.predict_proba(X_trans)[:, 1], dtype=float)
        if self.calibrator is not None:
            probs = self.calibrator.predict_proba(raw_probs)
        else:
            probs = raw_probs
        return np.clip(probs, 0.0, 1.0)

    def predict_records(
        self,
        records: Union[Dict[str, Any], List[Dict[str, Any]], pd.DataFrame],
        threshold: float = 0.5,
    ) -> List[Dict[str, Any]]:
        """Score one or many lead dictionaries/rows and return structured predictions."""
        if isinstance(records, dict):
            df = pd.DataFrame([records])
        elif isinstance(records, list):
            df = pd.DataFrame(records)
        elif isinstance(records, pd.DataFrame):
            df = records.copy()
        else:
            raise TypeError("records must be a dict, list of dicts, or pandas DataFrame.")

        probs = self.predict_proba(df)
        results: List[Dict[str, Any]] = []
        for p in probs:
            prob_val = float(p)
            tier = "high" if prob_val >= 0.65 else ("medium" if prob_val >= 0.35 else "low")
            results.append(
                {
                    "conversion_probability": round(prob_val, 6),
                    "predicted_converted": bool(prob_val >= threshold),
                    "priority_tier": tier,
                    "model_version": self.version,
                }
            )
        return results

    def predict_northstar_lead(self, northstar_lead: Dict[str, Any]) -> Dict[str, Any]:
        """Offline helper demonstrating Stage 2 Northstar lead scoring interface."""
        mapped = NorthstarLeadAdapter.to_model_record(northstar_lead)
        return self.predict_records(mapped)[0]


def main() -> None:
    parser = argparse.ArgumentParser(description="Run offline Stage 1 prediction on a JSON record.")
    parser.add_argument("--version", type=str, default=None, help="Model version tag")
    parser.add_argument("--record-json", type=str, required=True, help="JSON object representing a lead")
    args = parser.parse_args()

    predictor = LeadConversionPredictor.from_saved_model(version=args.version)
    record = json.loads(args.record_json)
    print(json.dumps(predictor.predict_records(record)[0], indent=2))


if __name__ == "__main__":
    main()
