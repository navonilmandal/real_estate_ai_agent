"""
Honest, privacy-safe feature adapter translating Northstar AI real-estate leads
into the Stage 1 Quillon-trained XGBoost prediction-time input schema.

CRITICAL DOMAIN INTEGRITY NOTE:
Stage 1 was trained on Quillon Auto Group (synthetic automotive dealership CRM).
Northstar AI is a Gurugram real-estate sales assistant. Incompatible automotive
fields (e.g. Vehicle_Interest__c, Condition_Interest__c, Showroom__c, Trade_In__c,
automotive USD Budget_Range__c) are explicitly left as missing (None / np.nan)
rather than fabricating mappings. PII (name, email, phone, lead_id, session_id)
is never passed to the predictive model.
"""

import datetime
import hashlib
import json
from typing import Any, Dict, List, Optional, Tuple

from app.ml.config import ml_config


INTEREST_TO_RATING: Dict[str, str] = {
    "high": "Hot",
    "medium": "Warm",
    "low": "Cold",
}

INTENT_TO_TIMELINE: Dict[str, str] = {
    "ready": "Immediately",
    "site_visit": "Immediately",
    "high": "1-3 Months",
    "evaluating": "1-3 Months",
    "exploring": "3-6 Months",
    "browsing": "Just Browsing",
}


FEATURE_AVAILABILITY_SPEC: List[Dict[str, Any]] = [
    {
        "stage1_feature": "CreatedDate",
        "northstar_source": "LeadModel.created_at",
        "mapping_method": "Direct UTC ISO-8601 timestamp mapping (fallback: current UTC time if null).",
        "available": True,
        "semantically_valid": True,
        "limitations": "Time-of-day / day-of-week intake patterns originate from US auto CRM traffic.",
    },
    {
        "stage1_feature": "Rating",
        "northstar_source": "LeadModel.interest_level",
        "mapping_method": "Ordinal map: high->Hot, medium->Warm, low->Cold, unknown->None (Missing).",
        "available": True,
        "semantically_valid": True,
        "limitations": "Northstar defaults new leads to 'medium', whereas Quillon leaves 72.5% of leads unrated.",
    },
    {
        "stage1_feature": "Purchase_Timeline__c",
        "northstar_source": "LeadModel.purchase_intent + LeadModel.site_visit_requested + LeadModel.site_visit_status",
        "mapping_method": "Urgency proxy: confirmed/requested site visit or ready->Immediately; evaluating->1-3 Months; exploring->3-6 Months; browsing->Just Browsing.",
        "available": True,
        "semantically_valid": True,
        "limitations": "Real-estate buying cycles are typically longer than automotive dealership purchase timelines.",
    },
    {
        "stage1_feature": "HasOptedOutOfEmail",
        "northstar_source": "LeadModel.opted_out",
        "mapping_method": "Direct boolean cast.",
        "available": True,
        "semantically_valid": True,
        "limitations": "Exact semantic match for opt-out consent.",
    },
    {
        "stage1_feature": "LeadSource",
        "northstar_source": "Northstar digital assistant intake channel",
        "mapping_method": "Fixed to 'Website' for AI web/voice assistant leads (Walk-In is never fabricated).",
        "available": True,
        "semantically_valid": True,
        "limitations": "All Northstar assistant leads currently share the same digital intake channel.",
    },
    {
        "stage1_feature": "Preferred_Contact_Method__c",
        "northstar_source": "LeadModel.human_requested",
        "mapping_method": "Mapped to 'Phone' when human callback requested; otherwise None (Missing) without inspecting PII.",
        "available": True,
        "semantically_valid": True,
        "limitations": "Only populated when explicit human phone callback is requested.",
    },
    {
        "stage1_feature": "Budget_Range__c",
        "northstar_source": "LeadModel.budget (INR Crore) — NOT mapped to USD car brackets",
        "mapping_method": "Mapped to None (Missing) because Gurugram INR Crore property budgets are incompatible with Quillon USD car brackets ($20k-$55k+).",
        "available": False,
        "semantically_valid": False,
        "limitations": "Incompatible currency and asset class; preserved only in observational Northstar context.",
    },
    {
        "stage1_feature": "Vehicle_Interest__c",
        "northstar_source": "LeadModel.configuration (2 BHK / 3 BHK / 4 BHK) — NOT mapped",
        "mapping_method": "Mapped to None (Missing); residential apartment types cannot be equated to automotive vehicle IDs.",
        "available": False,
        "semantically_valid": False,
        "limitations": "Automotive product IDs are incompatible with residential real estate.",
    },
    {
        "stage1_feature": "Condition_Interest__c",
        "northstar_source": "None",
        "mapping_method": "Mapped to None (Missing); New/Used/CPO vehicle condition does not apply.",
        "available": False,
        "semantically_valid": False,
        "limitations": "Domain-specific automotive attribute unavailable in Northstar.",
    },
    {
        "stage1_feature": "Showroom__c",
        "northstar_source": "None",
        "mapping_method": "Mapped to None (Missing); Quillon dealership IDs are incompatible with Sector 79 Gurugram.",
        "available": False,
        "semantically_valid": False,
        "limitations": "Dealership identifier incompatible with Northstar One.",
    },
    {
        "stage1_feature": "City",
        "northstar_source": "None (Northstar does not capture buyer origin city)",
        "mapping_method": "Mapped to None (Missing).",
        "available": False,
        "semantically_valid": False,
        "limitations": "Quillon OHE categories represent US cities.",
    },
    {
        "stage1_feature": "State",
        "northstar_source": "None",
        "mapping_method": "Mapped to None (Missing).",
        "available": False,
        "semantically_valid": False,
        "limitations": "Quillon OHE categories represent anonymized US states.",
    },
    {
        "stage1_feature": "PostalCode",
        "northstar_source": "None",
        "mapping_method": "Mapped to None (Missing).",
        "available": False,
        "semantically_valid": False,
        "limitations": "Quillon OHE prefixes represent US ZIP codes.",
    },
    {
        "stage1_feature": "Trade_In__c",
        "northstar_source": "None",
        "mapping_method": "Mapped to None (Missing); automotive trade-in does not exist in Northstar.",
        "available": False,
        "semantically_valid": False,
        "limitations": "Domain-specific automotive attribute.",
    },
    {
        "stage1_feature": "Payment_Preference__c",
        "northstar_source": "None",
        "mapping_method": "Mapped to None (Missing); Finance/Lease/Cash preference is not collected in Northstar.",
        "available": False,
        "semantically_valid": False,
        "limitations": "Not captured in current Northstar LeadModel.",
    },
    {
        "stage1_feature": "Prequalified__c",
        "northstar_source": "None",
        "mapping_method": "Mapped to None (handled cleanly by Stage 1 pipeline fillna(False) without fabricating prequalification).",
        "available": False,
        "semantically_valid": False,
        "limitations": "Home-loan prequalification is not yet collected in Northstar.",
    },
    {
        "stage1_feature": "Distance_Miles__c",
        "northstar_source": "None",
        "mapping_method": "Mapped to None (imputed with Stage 1 training median ~9.1 miles).",
        "available": False,
        "semantically_valid": False,
        "limitations": "Buyer distance to Sector 79 site is not yet captured.",
    },
]


def get_feature_mapping_report() -> Dict[str, Any]:
    """Return structured feature availability and semantic validity report."""
    available_count = sum(1 for item in FEATURE_AVAILABILITY_SPEC if item["available"])
    total_count = len(FEATURE_AVAILABILITY_SPEC)
    return {
        "total_stage1_raw_features": total_count,
        "available_and_semantically_valid_count": available_count,
        "unavailable_or_incompatible_count": total_count - available_count,
        "coverage_ratio": round(available_count / max(total_count, 1), 4),
        "pii_fields_excluded": ["lead_id", "session_id", "name", "email", "phone"],
        "domain_mismatch_notice": (
            "Stage 1 was trained on synthetic Quillon Auto Group CRM data. "
            "Only 6 of 17 prediction-time features have valid Northstar equivalents; "
            "incompatible automotive/geographic fields are left missing rather than fabricated."
        ),
        "mappings": FEATURE_AVAILABILITY_SPEC,
    }


def _read_attr_or_key(lead: Any, key: str, default: Any = None) -> Any:
    if isinstance(lead, dict):
        return lead.get(key, default)
    return getattr(lead, key, default)


def extract_northstar_features(
    lead: Any,
    behavioral_counts: Optional[Dict[str, int]] = None,
) -> Dict[str, Any]:
    """
    Convert a Northstar LeadModel (or lead dict) into:
      1) `model_input`: strict Stage 1 allowlist dict (zero PII/identifiers, honest missing values)
      2) `northstar_context`: privacy-safe observational summary (non-PII behavioral signals)
      3) `availability_summary`: counts of populated vs missing model inputs
      4) `feature_hash`: deterministic SHA-256 hash over model_input + key behavioral context
    """
    interest = str(_read_attr_or_key(lead, "interest_level") or "").strip().lower()
    intent = str(_read_attr_or_key(lead, "purchase_intent") or "").strip().lower()
    site_visit_requested = bool(_read_attr_or_key(lead, "site_visit_requested", False))
    site_visit_status = str(_read_attr_or_key(lead, "site_visit_status") or "none").strip().lower()
    human_requested = bool(_read_attr_or_key(lead, "human_requested", False))
    opted_out = bool(_read_attr_or_key(lead, "opted_out", False))
    created_at = _read_attr_or_key(lead, "created_at")

    if isinstance(created_at, datetime.datetime):
        if created_at.tzinfo is None:
            created_iso = created_at.replace(tzinfo=datetime.timezone.utc).isoformat()
        else:
            created_iso = created_at.astimezone(datetime.timezone.utc).isoformat()
    elif created_at:
        created_iso = str(created_at)
    else:
        created_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()

    rating = INTEREST_TO_RATING.get(interest)

    if site_visit_status == "confirmed" or site_visit_requested:
        timeline = "Immediately"
    else:
        timeline = INTENT_TO_TIMELINE.get(intent)

    contact_method = "Phone" if human_requested else None

    # Build strict Stage 1 allowlist record (every non-Northstar/incompatible field -> None)
    model_input: Dict[str, Any] = {
        "LeadSource": "Website",
        "Rating": rating,
        "City": None,
        "State": None,
        "PostalCode": None,
        "Showroom__c": None,
        "Vehicle_Interest__c": None,
        "Condition_Interest__c": None,
        "Purchase_Timeline__c": timeline,
        "Budget_Range__c": None,
        "Trade_In__c": None,
        "Payment_Preference__c": None,
        "Prequalified__c": None,
        "Preferred_Contact_Method__c": contact_method,
        "Distance_Miles__c": None,
        "HasOptedOutOfEmail": opted_out,
        "CreatedDate": created_iso,
    }

    # Verify strict schema alignment with Stage 1 config (exclude any unexpected keys)
    model_input = {col: model_input.get(col) for col in ml_config.allowed_raw_features}

    counts = behavioral_counts or {}
    northstar_context = {
        "configuration": _read_attr_or_key(lead, "configuration"),
        "budget": _read_attr_or_key(lead, "budget"),
        "interest_level": interest or None,
        "purchase_intent": intent or None,
        "language": _read_attr_or_key(lead, "language") or "english",
        "site_visit_requested": site_visit_requested,
        "site_visit_status": site_visit_status,
        "human_requested": human_requested,
        "opted_out": opted_out,
        "confirmed_bookings_count": int(counts.get("confirmed_bookings_count", 0)),
        "callback_count": int(counts.get("callback_count", 0)),
        "followup_count": int(counts.get("followup_count", 0)),
        "user_message_count": int(counts.get("user_message_count", 0)),
    }

    populated = [k for k, v in model_input.items() if v is not None]
    missing = [k for k, v in model_input.items() if v is None]

    # Hash privacy-safe state (exclude volatile CreatedDate seconds if identical? No, created_at is fixed per lead)
    hash_payload = json.dumps(
        {
            "model_input": model_input,
            "context_signals": {
                "configuration": northstar_context["configuration"],
                "budget": northstar_context["budget"],
                "site_visit_status": northstar_context["site_visit_status"],
                "human_requested": northstar_context["human_requested"],
                "opted_out": northstar_context["opted_out"],
            },
        },
        sort_keys=True,
        default=str,
    )
    feature_hash = hashlib.sha256(hash_payload.encode("utf-8")).hexdigest()[:24]

    return {
        "model_input": model_input,
        "northstar_context": northstar_context,
        "availability_summary": {
            "populated_features": populated,
            "missing_features": missing,
            "populated_count": len(populated),
            "missing_count": len(missing),
        },
        "feature_hash": feature_hash,
    }
