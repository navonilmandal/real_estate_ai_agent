"""Configuration, readiness thresholds, feature lists, and candidate registry paths for Stage 4 Real Estate ML."""

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Tuple

PROJECT_ROOT: Path = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class RealEstateMLConfig:
    """Isolated configuration for Northstar real-estate dataset engineering & candidate training."""

    models_dir: Path = field(
        default_factory=lambda: Path(
            os.getenv("RE_ML_MODELS_DIR", str(PROJECT_ROOT / "models" / "real_estate_lead_scoring"))
        )
    )
    reports_dir: Path = field(
        default_factory=lambda: Path(
            os.getenv("RE_ML_REPORTS_DIR", str(PROJECT_ROOT / "reports" / "ml" / "real_estate"))
        )
    )
    root_reports_dir: Path = field(
        default_factory=lambda: Path(
            os.getenv("ML_REPORTS_DIR", str(PROJECT_ROOT / "reports" / "ml"))
        )
    )

    primary_target: str = "is_converted"
    secondary_target: str = "site_visit_completed"
    observation_window_days: int = 90
    default_observation_offset_hours: int = 24
    random_seed: int = 42

    # Dataset readiness thresholds
    min_research_total_labelled: int = 40
    min_research_per_class: int = 10
    min_validation_total_labelled: int = 200
    min_validation_per_class: int = 30
    min_production_total_labelled: int = 500
    min_production_per_class: int = 75

    # Prefixes used by automated tests/eval scripts so test pollution can be separated
    test_session_prefixes: Tuple[str, ...] = (
        "test",
        "eval",
        "verify",
        "concurrent",
        "dup",
        "browser-test",
        "api-booking",
        "chat-test",
        "sess-",
    )

    numeric_features: List[str] = field(
        default_factory=lambda: [
            "lead_age_hours",
            "has_configuration",
            "has_budget",
            "budget_crore_estimate",
            "has_purchase_timeline",
            "preferred_location_gurugram",
            "total_interactions",
            "pricing_enquiries_count",
            "property_detail_requests_count",
            "customer_replies_count",
            "followup_count",
            "callback_count",
            "hours_since_last_interaction",
            "interactions_last_7d",
            "interactions_last_30d",
            "site_visit_requested_before_obs",
            "site_visit_booked_count_before_obs",
            "site_visit_cancelled_count_before_obs",
            "site_visit_completed_before_obs",
            "negotiation_started_before_obs",
            "opted_out_before_obs",
            "created_hour",
            "created_dayofweek",
            "created_is_weekend",
        ]
    )

    categorical_features: List[str] = field(
        default_factory=lambda: [
            "configuration_group",
            "budget_tier_inr",
            "language",
            "lead_source",
        ]
    )

    forbidden_leakage_columns: Dict[str, str] = field(
        default_factory=lambda: {
            "lead_id": "Unique identifier; must not be used as predictive feature.",
            "session_id": "Session identifier; leaks test/eval run identity.",
            "name": "PII; excluded by policy.",
            "phone": "PII; excluded by policy.",
            "email": "PII; excluded by policy.",
            "is_converted": "Primary target label.",
            "site_visit_completed": "Secondary intermediate label.",
            "outcome_type": "Future terminal outcome type.",
            "outcome_date": "Future outcome timestamp.",
            "future_events_after_obs": "Any interaction occurring after observation_time.",
        }
    )


real_estate_ml_config = RealEstateMLConfig()
