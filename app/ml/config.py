"""Configuration, feature allowlists, leakage exclusions, and split settings for Lead Scoring ML."""

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List


PROJECT_ROOT: Path = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class MLConfig:
    """Centralized configuration for Stage 1 offline dataset validation, training, and evaluation."""

    dataset_name: str = "Quillon Auto Group CRM (Lead.parquet)"
    dataset_path: Path = field(
        default_factory=lambda: Path(
            os.getenv(
                "ML_LEAD_DATASET_PATH",
                str(PROJECT_ROOT / "data" / "raw" / "quillon_crm" / "data" / "Lead.parquet"),
            )
        )
    )
    models_dir: Path = field(
        default_factory=lambda: Path(
            os.getenv("ML_MODELS_DIR", str(PROJECT_ROOT / "models" / "lead_scoring"))
        )
    )
    reports_dir: Path = field(
        default_factory=lambda: Path(
            os.getenv("ML_REPORTS_DIR", str(PROJECT_ROOT / "reports" / "ml"))
        )
    )

    target_column: str = "IsConverted"
    timestamp_column: str = "CreatedDate"
    random_seed: int = 42

    # Chronological boundaries (UTC ISO dates) justified by snapshot right-censoring analysis:
    # 2023-01 .. 2026-07 cohorts are 100% matured (0 Open/Working leads).
    # 2026-08 .. 2026-10 contains right-censored active leads before the 2026-10-01 snapshot.
    train_end_date: str = "2026-01-01"
    val_end_date: str = "2026-05-01"
    test_end_date: str = "2026-08-01"

    # Strict prediction-time allowlist (17 raw columns)
    allowed_raw_features: List[str] = field(
        default_factory=lambda: [
            "LeadSource",
            "Rating",
            "City",
            "State",
            "PostalCode",
            "Showroom__c",
            "Vehicle_Interest__c",
            "Condition_Interest__c",
            "Purchase_Timeline__c",
            "Budget_Range__c",
            "Trade_In__c",
            "Payment_Preference__c",
            "Prequalified__c",
            "Preferred_Contact_Method__c",
            "Distance_Miles__c",
            "HasOptedOutOfEmail",
            "CreatedDate",
        ]
    )

    # Explicit exclusion list with leakage / PII justification (14 raw columns)
    excluded_features: Dict[str, str] = field(
        default_factory=lambda: {
            "Id": "Unique CRM record identifier; zero predictive generalization.",
            "FirstName": "Personally Identifiable Information (PII); excluded by policy.",
            "LastName": "Personally Identifiable Information (PII); excluded by policy.",
            "Email": "Personal contact PII; excluded by policy.",
            "MobilePhone": "Personal contact PII; excluded by policy.",
            "ConvertedDate": "Post-outcome field; populated exclusively when IsConverted is True.",
            "ConvertedAccountId": "Post-outcome CRM foreign key; populated only after conversion.",
            "ConvertedContactId": "Post-outcome CRM foreign key; populated only after conversion.",
            "ConvertedOpportunityId": "Post-outcome CRM foreign key; populated only after conversion.",
            "Status": "Post-outcome workflow state; 'Closed - Converted' maps 1:1 to IsConverted=True.",
            "Lost_Reason__c": "Post-outcome disposition; populated exclusively when IsConverted=False.",
            "LastModifiedDate": "Post-creation lifecycle timestamp; updated at close/conversion (median 1.76d converted vs 14.76d lost).",
            "LastActivityDate": "Post-creation outreach timestamp; reflects outcome timing and is null only on non-converted leads.",
            "OwnerId": "Deterministic CRM workflow leakage; 411 owners have 100% conversion and 174 owners have 0% conversion.",
        }
    )

    # Model metadata
    model_name: str = "northstar_lead_conversion_xgboost"
    min_category_frequency: float = 0.002


ml_config = MLConfig()
