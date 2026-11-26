"""Isolated Stage 1 ML unit and pipeline tests using small synthetic fixtures."""

from pathlib import Path
from typing import Any, Dict

import numpy as np
import pandas as pd
import pytest

from app.ml.config import ml_config
from app.ml.data_loader import load_lead_dataset
from app.ml.data_validation import audit_feature_leakage, validate_lead_dataset
from app.ml.explain import LeadConversionExplainer
from app.ml.feature_engineering import LeadFeatureEngineer
from app.ml.model_manager import load_model_artifacts
from app.ml.predict import LeadConversionPredictor, NorthstarLeadAdapter
from app.ml.preprocessing import build_preprocessing_pipeline
from app.ml.train import chronological_split, train_pipeline


def make_synthetic_crm_df(n_rows: int = 240, seed: int = 42) -> pd.DataFrame:
    """Create a synthetic Quillon-schema DataFrame spanning train/val/test dates with realistic missingness."""
    rng = np.random.default_rng(seed)

    dates = pd.date_range("2025-10-01", periods=n_rows, freq="D", tz="UTC")
    sources = rng.choice(["Website", "Walk-In", "Phone Inquiry", "Social Media"], size=n_rows)
    ratings = rng.choice(["Hot", "Warm", "Cold", None], size=n_rows, p=[0.2, 0.2, 0.2, 0.4])
    timelines = rng.choice(["Immediately", "1-3 Months", "3-6 Months", None], size=n_rows)
    budgets = rng.choice(["Under $20k", "$20k-$30k", "$30k-$40k", "$55k+", None], size=n_rows)
    prequal = rng.choice([True, False], size=n_rows, p=[0.35, 0.65])
    distances = np.round(rng.uniform(0.5, 45.0, size=n_rows), 1)
    opt_out = rng.choice([False, True], size=n_rows, p=[0.9, 0.1])

    # Signal dependent strictly on prediction-time features
    score = (
        (sources == "Walk-In").astype(float) * 2.5
        + (sources == "Phone Inquiry").astype(float) * 0.9
        + (ratings == "Hot").astype(float) * 1.1
        + (timelines == "Immediately").astype(float) * 0.8
        + prequal.astype(float) * 0.6
        - (distances > 25.0).astype(float) * 0.7
        + rng.normal(0, 0.35, size=n_rows)
    )
    probs = 1.0 / (1.0 + np.exp(-score))
    is_converted = probs > 0.55

    df = pd.DataFrame(
        {
            "Id": [f"00Q{i:06d}" for i in range(n_rows)],
            "FirstName": ["Test"] * n_rows,
            "LastName": [f"User{i}" for i in range(n_rows)],
            "Email": [None if i % 7 == 0 else f"lead{i}@example.com" for i in range(n_rows)],
            "MobilePhone": [None if i % 9 == 0 else f"555000{i:04d}" for i in range(n_rows)],
            "City": rng.choice(["Austin", "Dallas", "Houston"], size=n_rows),
            "State": rng.choice(["TX", "CA"], size=n_rows),
            "PostalCode": rng.choice(["78701", "75201", "77001"], size=n_rows),
            "LeadSource": sources,
            "Status": np.where(is_converted, "Closed - Converted", "Closed - Not Converted"),
            "Rating": ratings,
            "OwnerId": np.where(is_converted, "OWN_CONV_1", "OWN_LOST_1"),
            "Showroom__c": rng.choice(["SHOW_A", "SHOW_B"], size=n_rows),
            "Vehicle_Interest__c": rng.choice(["VEH_1", "VEH_2", None], size=n_rows),
            "Condition_Interest__c": rng.choice(["New", "Used", None], size=n_rows),
            "Purchase_Timeline__c": timelines,
            "Budget_Range__c": budgets,
            "Trade_In__c": rng.choice(["Yes", "No", None], size=n_rows),
            "Payment_Preference__c": rng.choice(["Finance", "Cash", "Lease"], size=n_rows),
            "Prequalified__c": prequal,
            "Preferred_Contact_Method__c": rng.choice(["Phone", "Email", "Text"], size=n_rows),
            "Distance_Miles__c": distances,
            "IsConverted": is_converted,
            "ConvertedDate": np.where(is_converted, "2026-01-10", None),
            "ConvertedAccountId": np.where(is_converted, "ACC1", None),
            "ConvertedContactId": np.where(is_converted, "CON1", None),
            "ConvertedOpportunityId": np.where(is_converted, "OPP1", None),
            "HasOptedOutOfEmail": opt_out,
            "Lost_Reason__c": np.where(~is_converted, "Unresponsive", None),
            "CreatedDate": dates,
            "LastModifiedDate": dates + pd.to_timedelta(np.where(is_converted, 1, 14), unit="D"),
            "LastActivityDate": dates + pd.to_timedelta(np.where(is_converted, 1, 10), unit="D"),
        }
    )
    return df


def test_missing_dataset_raises_clear_error(tmp_path: Path):
    missing_file = tmp_path / "does_not_exist.parquet"
    with pytest.raises(FileNotFoundError, match="Lead dataset not found"):
        load_lead_dataset(missing_file)


def test_load_and_validate_synthetic_parquet(tmp_path: Path):
    df = make_synthetic_crm_df(60)
    pq_path = tmp_path / "Lead.parquet"
    df.to_parquet(pq_path, index=False)

    loaded = load_lead_dataset(pq_path)
    assert loaded.shape == (60, 32)
    report = validate_lead_dataset(loaded)
    assert report["status"] == "valid"
    assert report["overview"]["row_count"] == 60
    assert report["leakage_audit"]["empirical_leakage_checks"]["OwnerId"]["owners_with_mixed_outcomes"] == 0


def test_target_validation_rejects_missing_or_null_target():
    df = make_synthetic_crm_df(30)
    df_no_target = df.drop(columns=["IsConverted"])
    with pytest.raises(ValueError, match="missing"):
        validate_lead_dataset(df_no_target)

    df_null_target = df.copy()
    df_null_target["IsConverted"] = df_null_target["IsConverted"].astype(object)
    df_null_target.loc[0, "IsConverted"] = None
    with pytest.raises(ValueError, match="null"):
        validate_lead_dataset(df_null_target)


def test_leakage_prevention_blocks_excluded_columns():
    df = make_synthetic_crm_df(40)
    with pytest.raises(ValueError, match="Leakage violation"):
        audit_feature_leakage(df, allowed_features=["LeadSource", "Status"])

    fe = LeadFeatureEngineer().fit(df)
    transformed = fe.transform(df)
    for forbidden in ml_config.excluded_features:
        assert forbidden not in transformed.columns
    assert "IsConverted" not in transformed.columns

    # Flipping Status / OwnerId / Lost_Reason__c must not alter engineered features
    df_flipped = df.copy()
    df_flipped["Status"] = "Open - Not Contacted"
    df_flipped["OwnerId"] = "OTHER_OWNER"
    df_flipped["Lost_Reason__c"] = "Price Shopping"
    transformed_flipped = fe.transform(df_flipped)
    pd.testing.assert_frame_equal(transformed, transformed_flipped)


def test_missing_value_handling_and_pipeline_consistency():
    df = make_synthetic_crm_df(80)
    df.loc[0:4, "Distance_Miles__c"] = np.nan
    df.loc[0:4, "LeadSource"] = None
    df.loc[0:4, "PostalCode"] = None

    pipe = build_preprocessing_pipeline(min_category_frequency=0.05)
    X1 = pipe.fit_transform(df.iloc[:60])
    X2 = pipe.transform(df.iloc[60:])

    assert not np.isnan(X1).any()
    assert not np.isnan(X2).any()
    assert X1.shape[1] == X2.shape[1]


def test_chronological_split_has_zero_temporal_or_id_overlap():
    df = make_synthetic_crm_df(180)
    splits = chronological_split(
        df,
        train_end="2026-01-15",
        val_end="2026-02-20",
        test_end="2026-04-01",
    )
    tr, va, te = splits["train"], splits["val"], splits["test"]
    assert tr["CreatedDate"].max() < va["CreatedDate"].min()
    assert va["CreatedDate"].max() < te["CreatedDate"].min()
    assert set(tr["Id"]).isdisjoint(set(va["Id"]))
    assert set(tr["Id"]).isdisjoint(set(te["Id"]))
    assert set(va["Id"]).isdisjoint(set(te["Id"]))


def test_end_to_end_training_saving_prediction_and_shap(tmp_path: Path):
    df = make_synthetic_crm_df(260)
    pq_path = tmp_path / "Lead.parquet"
    df.to_parquet(pq_path, index=False)

    models_dir = tmp_path / "models"
    reports_dir = tmp_path / "reports"

    res1 = train_pipeline(
        dataset_path=pq_path,
        models_dir=models_dir,
        reports_dir=reports_dir,
        version="v_test_1",
        train_end="2026-02-15",
        val_end="2026-04-15",
        test_end="2026-07-01",
        skip_shap=False,
        fast_tuning=True,
        min_category_frequency=0.05,
    )

    assert res1["version"] == "v_test_1"
    v_dir = Path(res1["artifact_paths"]["version_dir"])
    assert (v_dir / "xgb_model.json").exists()
    assert (v_dir / "preprocessing_pipeline.joblib").exists()
    assert (v_dir / "feature_schema.json").exists()
    assert (v_dir / "model_metadata.json").exists()
    assert (v_dir / "evaluation_metrics.json").exists()
    assert (reports_dir / "model_evaluation_report.md").exists()
    assert (reports_dir / "shap_summary.png").exists()

    # Non-destructive versioning check: saving same version tag creates a suffixed dir instead of overwriting
    res2 = train_pipeline(
        dataset_path=pq_path,
        models_dir=models_dir,
        reports_dir=reports_dir,
        version="v_test_1",
        train_end="2026-02-15",
        val_end="2026-04-15",
        test_end="2026-07-01",
        skip_shap=True,
        fast_tuning=True,
        min_category_frequency=0.05,
    )
    assert res2["version"] != res1["version"]
    assert (models_dir / "v_test_1" / "xgb_model.json").exists()

    # Reload and predict
    artifacts = load_model_artifacts(version="v_test_1", models_dir=models_dir)
    assert artifacts["version"] == "v_test_1"

    predictor = LeadConversionPredictor.from_saved_model(version="v_test_1", models_dir=models_dir)
    sample_records = df.iloc[220:225].to_dict(orient="records")
    preds = predictor.predict_records(sample_records)
    assert len(preds) == 5
    for pred in preds:
        assert 0.0 <= pred["conversion_probability"] <= 1.0
        assert isinstance(pred["predicted_converted"], bool)
        assert pred["priority_tier"] in {"high", "medium", "low"}

    # Offline Stage 2 Northstar adapter check
    ns_pred = predictor.predict_northstar_lead(
        {
            "lead_id": "NS-L-DEMO",
            "configuration": "3 BHK",
            "budget": "2.95 Cr",
            "interest_level": "high",
            "purchase_intent": "site_visit",
            "site_visit_requested": True,
            "opted_out": False,
        }
    )
    assert 0.0 <= ns_pred["conversion_probability"] <= 1.0

    # SHAP explanation check
    explainer = LeadConversionExplainer.from_saved_model(version="v_test_1", models_dir=models_dir)
    explanation = explainer.explain_instance(sample_records[0], top_k=5)
    assert 0.0 <= explanation["predicted_probability"] <= 1.0
    assert len(explanation["top_contributing_features"]) == 5
    assert "not causal" in explanation["causal_disclaimer"].lower()
