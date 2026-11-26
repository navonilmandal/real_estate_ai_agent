"""Point-in-time real-estate feature engineering (strictly <= observation_time, zero PII)."""

import datetime
import re
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from app.ml.real_estate.config import real_estate_ml_config


def _to_naive_utc(ts: Any) -> Optional[datetime.datetime]:
    if ts is None or pd.isna(ts):
        return None
    dt = pd.to_datetime(ts, errors="coerce", utc=True)
    if pd.isna(dt):
        return None
    return dt.tz_localize(None).to_pydatetime()


def parse_inr_budget_crore(budget_str: Optional[str]) -> Tuple[Optional[float], str]:
    """Parse Gurugram INR budget text (e.g. '2.95 crore', '1.5 cr', '85 lakh') into Crores and tier."""
    if not budget_str or pd.isna(budget_str):
        return None, "Missing"
    text = str(budget_str).strip().lower()
    if not text or text in {"not set", "none", "nan"}:
        return None, "Missing"

    m = re.search(r"(\d+(?:\.\d+)?)", text)
    if not m:
        return None, "Unknown"
    val = float(m.group(1))
    if "lakh" in text or "lac" in text:
        crore = val / 100.0
    else:
        crore = val

    if crore < 1.5:
        tier = "Under_1.5Cr"
    elif crore < 2.5:
        tier = "1.5Cr_to_2.5Cr"
    elif crore < 4.0:
        tier = "2.5Cr_to_4.0Cr"
    else:
        tier = "4.0Cr_Plus"
    return round(crore, 3), tier


def normalize_configuration_group(cfg: Optional[str]) -> str:
    if not cfg or pd.isna(cfg):
        return "Missing"
    text = str(cfg).upper().strip()
    if "4" in text:
        return "4 BHK"
    if "3" in text:
        return "3 BHK"
    if "2" in text:
        return "2 BHK"
    return "Other"


def build_point_in_time_features(
    leads_df: pd.DataFrame,
    events_df: Optional[pd.DataFrame] = None,
    bookings_df: Optional[pd.DataFrame] = None,
    callbacks_df: Optional[pd.DataFrame] = None,
    followups_df: Optional[pd.DataFrame] = None,
    outcomes_df: Optional[pd.DataFrame] = None,
    observation_offset_hours: int = real_estate_ml_config.default_observation_offset_hours,
) -> pd.DataFrame:
    """
    Construct strictly point-in-time real-estate features per lead at `observation_time`:
      observation_time = created_at + observation_offset_hours.

    CRITICAL LEAKAGE GUARD:
      Only events, bookings, callbacks, followups, and intermediate outcomes with
      timestamp <= observation_time are included. Post-observation events are excluded.
      No PII (name, email, phone, session_id) enters feature columns.
    """
    if leads_df.empty:
        return pd.DataFrame()

    ev_df = events_df.copy() if events_df is not None and not events_df.empty else pd.DataFrame()
    if not ev_df.empty:
        ev_df["evt_dt"] = ev_df["event_timestamp"].apply(_to_naive_utc)
        ev_df = ev_df.dropna(subset=["evt_dt"])

    bk_df = bookings_df.copy() if bookings_df is not None and not bookings_df.empty else pd.DataFrame()
    if not bk_df.empty:
        bk_df["bk_dt"] = bk_df["created_at"].apply(_to_naive_utc)
        bk_df = bk_df.dropna(subset=["bk_dt"])

    cb_df = callbacks_df.copy() if callbacks_df is not None and not callbacks_df.empty else pd.DataFrame()
    if not cb_df.empty:
        cb_df["cb_dt"] = cb_df["created_at"].apply(_to_naive_utc)
        cb_df = cb_df.dropna(subset=["cb_dt"])

    fu_df = followups_df.copy() if followups_df is not None and not followups_df.empty else pd.DataFrame()
    if not fu_df.empty:
        fu_df["fu_dt"] = fu_df["created_at"].apply(_to_naive_utc)
        fu_df = fu_df.dropna(subset=["fu_dt"])

    out_df = outcomes_df.copy() if outcomes_df is not None and not outcomes_df.empty else pd.DataFrame()
    if not out_df.empty:
        out_df = out_df[out_df["outcome_status"] == "active"].copy()
        out_df["out_dt"] = out_df["outcome_date"].apply(_to_naive_utc)
        out_df = out_df.dropna(subset=["out_dt"])

    rows: List[Dict[str, Any]] = []
    for _, lead in leads_df.iterrows():
        lead_id = str(lead["lead_id"])
        session_id = str(lead.get("session_id") or "")
        created_dt = _to_naive_utc(lead.get("created_at"))
        if created_dt is None:
            continue

        obs_dt = _to_naive_utc(lead.get("observation_time")) or (
            created_dt + datetime.timedelta(hours=observation_offset_hours)
        )

        # Slice strictly <= obs_dt
        l_ev = (
            ev_df[(ev_df["lead_id"] == lead_id) & (ev_df["evt_dt"] <= obs_dt)]
            if not ev_df.empty
            else pd.DataFrame()
        )
        l_bk = (
            bk_df[((bk_df["lead_id"] == lead_id) | (bk_df["session_id"] == session_id)) & (bk_df["bk_dt"] <= obs_dt)]
            if not bk_df.empty
            else pd.DataFrame()
        )
        l_cb = (
            cb_df[((cb_df["lead_id"] == lead_id) | (cb_df["session_id"] == session_id)) & (cb_df["cb_dt"] <= obs_dt)]
            if not cb_df.empty
            else pd.DataFrame()
        )
        l_fu = (
            fu_df[((fu_df["lead_id"] == lead_id) | (fu_df["session_id"] == session_id)) & (fu_df["fu_dt"] <= obs_dt)]
            if not fu_df.empty
            else pd.DataFrame()
        )
        l_out = (
            out_df[(out_df["lead_id"] == lead_id) & (out_df["out_dt"] <= obs_dt)]
            if not out_df.empty
            else pd.DataFrame()
        )

        # Profile fields (zero PII)
        cfg_group = normalize_configuration_group(lead.get("configuration"))
        budget_cr, budget_tier = parse_inr_budget_crore(lead.get("budget"))
        has_timeline = bool(
            lead.get("purchase_intent") and str(lead.get("purchase_intent")).strip().lower() not in {"", "exploring"}
        ) or (not l_ev.empty and bool((l_ev["event_type"] == "purchase_timeline_shared").any()))

        # Engagement strictly <= obs_dt
        total_interactions = int(len(l_ev))
        pricing_count = int((l_ev["event_type"] == "price_enquiry").sum()) if not l_ev.empty else 0
        prop_details_count = int((l_ev["event_type"] == "property_details_requested").sum()) if not l_ev.empty else 0
        replies_count = int((l_ev["event_type"] == "customer_replied").sum()) if not l_ev.empty else 0
        loc_pref = 1 if (not l_ev.empty and (l_ev["event_type"] == "location_preference_shared").any()) else 0

        if not l_ev.empty:
            last_ev_dt = l_ev["evt_dt"].max()
            hours_since_last = max(0.0, (obs_dt - last_ev_dt).total_seconds() / 3600.0)
            cutoff_7d = obs_dt - datetime.timedelta(days=7)
            cutoff_30d = obs_dt - datetime.timedelta(days=30)
            int_7d = int((l_ev["evt_dt"] >= cutoff_7d).sum())
            int_30d = int((l_ev["evt_dt"] >= cutoff_30d).sum())
        else:
            hours_since_last = (obs_dt - created_dt).total_seconds() / 3600.0
            int_7d = 0
            int_30d = 0

        # Funnel flags strictly <= obs_dt
        sv_req_flag = 1 if (not l_ev.empty and (l_ev["event_type"] == "site_visit_requested").any()) else 0
        sv_booked_cnt = int((l_bk["status"] != "cancelled").sum()) if not l_bk.empty else 0
        sv_cancel_cnt = int((l_bk["status"] == "cancelled").sum()) if not l_bk.empty else 0
        sv_completed_before = (
            1
            if (
                (not l_out.empty and (l_out["outcome_type"] == "site_visit_completed").any())
                or (not l_ev.empty and (l_ev["event_type"] == "site_visit_completed").any())
            )
            else 0
        )
        negotiation_before = (
            1
            if (
                (not l_out.empty and (l_out["outcome_type"] == "negotiation").any())
                or (not l_ev.empty and (l_ev["event_type"] == "negotiation_started").any())
            )
            else 0
        )
        opted_out_before = 1 if (not l_ev.empty and (l_ev["event_type"] == "opted_out").any()) else 0

        rows.append(
            {
                # Metadata keys (dropped by preprocessor, used strictly for splitting & labelling)
                "lead_id": lead_id,
                "created_at": created_dt,
                "observation_time": obs_dt,
                # Numeric point-in-time features
                "lead_age_hours": round(max(0.0, (obs_dt - created_dt).total_seconds() / 3600.0), 3),
                "has_configuration": 1 if cfg_group != "Missing" else 0,
                "has_budget": 1 if budget_cr is not None else 0,
                "budget_crore_estimate": budget_cr if budget_cr is not None else np.nan,
                "has_purchase_timeline": 1 if has_timeline else 0,
                "preferred_location_gurugram": loc_pref,
                "total_interactions": total_interactions,
                "pricing_enquiries_count": pricing_count,
                "property_detail_requests_count": prop_details_count,
                "customer_replies_count": replies_count,
                "followup_count": int(len(l_fu)),
                "callback_count": int(len(l_cb)),
                "hours_since_last_interaction": round(float(hours_since_last), 3),
                "interactions_last_7d": int_7d,
                "interactions_last_30d": int_30d,
                "site_visit_requested_before_obs": sv_req_flag,
                "site_visit_booked_count_before_obs": sv_booked_cnt,
                "site_visit_cancelled_count_before_obs": sv_cancel_cnt,
                "site_visit_completed_before_obs": sv_completed_before,
                "negotiation_started_before_obs": negotiation_before,
                "opted_out_before_obs": opted_out_before,
                "created_hour": int(created_dt.hour),
                "created_dayofweek": int(created_dt.weekday()),
                "created_is_weekend": 1 if created_dt.weekday() >= 5 else 0,
                # Categorical point-in-time features
                "configuration_group": cfg_group,
                "budget_tier_inr": budget_tier,
                "language": str(lead.get("language") or "english").strip().lower(),
                "lead_source": "Website Assistant",
            }
        )

    return pd.DataFrame(rows)
