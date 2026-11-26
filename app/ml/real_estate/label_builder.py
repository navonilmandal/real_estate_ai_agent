"""Point-in-time real-estate conversion label builder."""

import datetime
from typing import Any, Dict, Optional

import pandas as pd

from app.db.outcome_repository import NEGATIVE_TERMINAL_OUTCOMES, POSITIVE_TERMINAL_OUTCOMES


def _to_naive_utc(ts: Any) -> Optional[datetime.datetime]:
    if ts is None or pd.isna(ts):
        return None
    dt = pd.to_datetime(ts, errors="coerce", utc=True)
    if pd.isna(dt):
        return None
    return dt.tz_localize(None).to_pydatetime()


def build_labels_for_observations(
    observations_df: pd.DataFrame,
    outcomes_df: pd.DataFrame,
    observation_window_days: int = 90,
    snapshot_time: Optional[datetime.datetime] = None,
) -> pd.DataFrame:
    """
    Construct audited point-in-time targets for each `(lead_id, observation_time)`:
      - `is_converted`:
          1 iff an active `converted` outcome (`is_verified_sale=True`) occurred strictly after
          `observation_time` and within `observation_window_days`.
          0 iff an active `lost` or `disqualified` outcome occurred strictly after
          `observation_time` and within `observation_window_days` (with no conversion).
          None (pd.NA / NaN) when unresolved, right-censored, or already terminal at observation_time.
      - `site_visit_completed`:
          1 iff an active `site_visit_completed` (or `converted`) occurred after `observation_time`;
          0 iff terminal negative without completed site visit; else None.
    """
    if observations_df.empty:
        return observations_df.copy()

    snap_dt = _to_naive_utc(snapshot_time) or datetime.datetime.utcnow()

    active_outcomes = pd.DataFrame()
    if outcomes_df is not None and not outcomes_df.empty:
        active_outcomes = outcomes_df[outcomes_df["outcome_status"] == "active"].copy()
        if not active_outcomes.empty:
            active_outcomes["outcome_dt"] = active_outcomes["outcome_date"].apply(_to_naive_utc)
            active_outcomes = active_outcomes.dropna(subset=["outcome_dt"]).sort_values("outcome_dt")

    outcomes_by_lead: Dict[str, pd.DataFrame] = {}
    if not active_outcomes.empty:
        for lid, grp in active_outcomes.groupby("lead_id"):
            outcomes_by_lead[str(lid)] = grp

    results = []
    for _, row in observations_df.iterrows():
        lead_id = str(row["lead_id"])
        obs_dt = _to_naive_utc(row["observation_time"])
        if obs_dt is None:
            results.append(
                {
                    "is_converted": None,
                    "site_visit_completed": None,
                    "label_status": "invalid_observation_timestamp",
                    "terminal_outcome_type": None,
                    "terminal_outcome_date": None,
                }
            )
            continue

        lead_outcomes = outcomes_by_lead.get(lead_id)
        if lead_outcomes is None or lead_outcomes.empty:
            results.append(
                {
                    "is_converted": None,
                    "site_visit_completed": None,
                    "label_status": "unlabelled_no_outcome",
                    "terminal_outcome_type": None,
                    "terminal_outcome_date": None,
                }
            )
            continue

        prior_terminal = lead_outcomes[
            (lead_outcomes["outcome_dt"] <= obs_dt)
            & (
                lead_outcomes["outcome_type"].isin(POSITIVE_TERMINAL_OUTCOMES)
                | lead_outcomes["outcome_type"].isin(NEGATIVE_TERMINAL_OUTCOMES)
            )
        ]
        if not prior_terminal.empty:
            results.append(
                {
                    "is_converted": None,
                    "site_visit_completed": None,
                    "label_status": "already_terminal_before_observation",
                    "terminal_outcome_type": prior_terminal.iloc[-1]["outcome_type"],
                    "terminal_outcome_date": prior_terminal.iloc[-1]["outcome_dt"],
                }
            )
            continue

        window_end = obs_dt + datetime.timedelta(days=observation_window_days)
        future = lead_outcomes[
            (lead_outcomes["outcome_dt"] > obs_dt) & (lead_outcomes["outcome_dt"] <= window_end)
        ]

        sv_completed_rows = future[
            (future["outcome_type"] == "site_visit_completed")
            | ((future["outcome_type"] == "converted") & (future["is_verified_sale"] == True))
        ]
        sv_label: Optional[int] = 1 if not sv_completed_rows.empty else None

        conv_rows = future[(future["outcome_type"] == "converted") & (future["is_verified_sale"] == True)]
        lost_rows = future[future["outcome_type"].isin(NEGATIVE_TERMINAL_OUTCOMES)]

        if not conv_rows.empty:
            first_conv = conv_rows.iloc[0]
            results.append(
                {
                    "is_converted": 1,
                    "site_visit_completed": 1,
                    "label_status": "labelled_positive",
                    "terminal_outcome_type": "converted",
                    "terminal_outcome_date": first_conv["outcome_dt"],
                }
            )
        elif not lost_rows.empty:
            first_lost = lost_rows.iloc[0]
            results.append(
                {
                    "is_converted": 0,
                    "site_visit_completed": 1 if sv_label == 1 else 0,
                    "label_status": "labelled_negative",
                    "terminal_outcome_type": first_lost["outcome_type"],
                    "terminal_outcome_date": first_lost["outcome_dt"],
                }
            )
        else:
            status_str = "right_censored_unresolved" if snap_dt < window_end else "unlabelled_unresolved"
            results.append(
                {
                    "is_converted": None,
                    "site_visit_completed": sv_label,
                    "label_status": status_str,
                    "terminal_outcome_type": None,
                    "terminal_outcome_date": None,
                }
            )

    out_df = observations_df.copy().reset_index(drop=True)
    label_df = pd.DataFrame(results)
    for col in label_df.columns:
        out_df[col] = label_df[col]
    return out_df
