"""Waiver/free-agent pickup value: started VOR after the add vs. what the FAAB
bid should buy. See .claude/DESIGN-waiver-value.md."""
from collections import defaultdict

import pandas as pd

from league_reports.acquisitions import PICKUP, prepare_acquisitions
from league_reports.reports.acquisition_mix import load_acquisition_partials, load_acquisition_partials_cached
from league_reports.reports.draft_value import (add_signal, add_surplus, manager_grades, no_intercept, per_start_columns, season_rates,
                                                surplus_sds)

PICKUP_COLUMNS = ["Season", "Week", "Owner", "Player", "Position", "Type", "Bid", "Started Weeks",
                  "Started Points", "VOR", "Expected VOR", "Surplus", "VOR per $",
                "VOR per Start", "Projected VOR per Start"]
GRADE_COLUMNS = ["Season", "Owner", "Pickups", "Spent", "VOR", "Expected VOR", "Surplus", "Avg Surplus", "Signal"]


def pickup_values(pickup_rows, tagged_rows):
    """Started VOR credited to each pickup: the claiming team's rows tagged
    Waiver/FA with that pickup's week, so a stint ends at the team's next
    acquisition of the player. A duplicate same-week pickup gets nothing."""
    started = defaultdict(list)
    positions = {}
    for r in tagged_rows:
        positions[r["player_id"]] = r["position"]
        if r["source"] == PICKUP:
            started[(r["season"], r["team_id"], r["player_id"], r["acquired_week"])].append(r)

    rows, seen = [], set()
    for p in pickup_rows:
        key = (p["season"], p["team_id"], p["player_id"], p["week"])
        weeks = [] if key in seen else started[key]
        seen.add(key)
        rows.append({
            **p,
            "position": positions.get(p["player_id"], ""),
            "started_weeks": len(weeks),
            "started_points": sum(r["points"] for r in weeks),
            "value": sum(r["vor"] for r in weeks),
        })
    return rows


def faab_rates(pickup_rows):
    """{season: VOR per FAAB dollar over paid pickups}; seasons without paid pickups get 0."""
    rates = season_rates([r for r in pickup_rows if r["bid"] > 0])
    return {r["season"]: rates.get(r["season"], 0.0) for r in pickup_rows}


# --- ESPN, cache and merge ------------------------------------------------

def merge_waiver_value_partials(partials):
    """Acquisition partials -> (pickups_df, grades_df), VOR across every season."""
    pickup_rows = [r for p in partials for r in p.get("pickups", [])]
    if not pickup_rows:
        return pd.DataFrame(columns=PICKUP_COLUMNS), pd.DataFrame(columns=GRADE_COLUMNS)

    _, tagged, owners, _ = prepare_acquisitions(partials)
    pickup_rows = [{**r, "owner": owners.get((r["season"], r["team_id"]), "??")} for r in pickup_rows]
    rows = pickup_values(pickup_rows, tagged)
    rows = add_surplus(rows, no_intercept(faab_rates(rows)))

    pickups_df = pd.DataFrame([{
        "Season": r["season"], "Week": r["week"], "Owner": r["owner"], "Player": r["player"],
        "Position": r["position"], "Type": r["type"], "Bid": r["bid"], "Started Weeks": r["started_weeks"],
        "Started Points": round(r["started_points"], 2), "VOR": round(r["value"], 2),
        "Expected VOR": round(r["expected"], 2), "Surplus": round(r["surplus"], 2),
        "VOR per $": round(r["vor_per_dollar"], 2), **per_start_columns(r),
    } for r in rows], columns=PICKUP_COLUMNS).sort_values("Surplus", ascending=False)

    grades_df = pd.DataFrame([{
        "Season": g["season"], "Owner": g["owner"], "Pickups": g["picks"], "Spent": g["spent"],
        "VOR": round(g["value"], 2), "Expected VOR": round(g["expected"], 2), "Surplus": round(g["surplus"], 2),
        "Avg Surplus": round(g["avg_surplus"], 2), "Signal": g["signal"],
    } for g in add_signal(manager_grades(rows), surplus_sds(rows))], columns=GRADE_COLUMNS)
    return pickups_df, grades_df


def build_waiver_value_v2(league_id, years, current_year, swid, espn_s2):
    """Local, uncached path."""
    return merge_waiver_value_partials(load_acquisition_partials(league_id, years, current_year, swid, espn_s2))


def build_waiver_value_v2_cached(league_id, years, current_year, swid, espn_s2, bucket):
    """Lambda path: shares the cached acquisition partials."""
    return merge_waiver_value_partials(
        load_acquisition_partials_cached(league_id, years, current_year, swid, espn_s2, bucket))
