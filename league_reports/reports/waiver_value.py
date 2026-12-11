"""Waiver/free-agent pickup value: started VOR after the add vs. what a pickup
at that bid and point in the season typically returns. See
.claude/DESIGN-waiver-value.md and .claude/DESIGN-faab-week-bands.md."""
from collections import defaultdict

import pandas as pd

from league_reports.acquisitions import PICKUP, prepare_acquisitions
from league_reports.reports.acquisition_mix import load_acquisition_partials, load_acquisition_partials_cached
from league_reports.reports.draft_value import (add_signal, add_surplus, manager_grades, ols_fits, per_start_columns,
                                                surplus_sds)

PICKUP_COLUMNS = ["Season", "Week", "Owner", "Player", "Position", "Type", "Bid", "Started Weeks",
                  "Started Points", "VOR", "Expected VOR", "Surplus", "VOR per $",
                "VOR per Start", "Projected VOR per Start"]
GRADE_COLUMNS = ["Season", "Owner", "Pickups", "Spent", "VOR", "Expected VOR", "Surplus", "Avg Surplus", "Signal",
                 "K/DST Surplus", "Other Surplus"]
WEEK_BANDS = [(4, "1-4"), (9, "5-9"), (float("inf"), "10+")]
STREAMING_POSITIONS = {"K", "D/ST"}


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


def week_band(week):
    """Weeks <= 4 (incl. week-0 preseason adds), 5-9, 10+: bids only buy value early (analyst R3)."""
    return next(label for upper, label in WEEK_BANDS if week <= upper)


def band_key(row):
    return row["season"], week_band(row["week"])


def streaming_split(grades, rows):
    """Adds kdst_surplus / other_surplus per (season, owner) grade, incl. "All"."""
    kdst = defaultdict(float)
    for r in rows:
        if r["position"] in STREAMING_POSITIONS:
            for season in (r["season"], "All"):
                kdst[(season, r["owner"])] += r["surplus"]
    return [{**g, "kdst_surplus": kdst[(g["season"], g["owner"])],
             "other_surplus": g["surplus"] - kdst[(g["season"], g["owner"])]} for g in grades]


# --- ESPN, cache and merge ------------------------------------------------

def merge_waiver_value_partials(partials):
    """Acquisition partials -> (pickups_df, grades_df), VOR across every season."""
    pickup_rows = [r for p in partials for r in p.get("pickups", [])]
    if not pickup_rows:
        return pd.DataFrame(columns=PICKUP_COLUMNS), pd.DataFrame(columns=GRADE_COLUMNS)

    _, tagged, owners, _ = prepare_acquisitions(partials)
    pickup_rows = [{**r, "owner": owners.get((r["season"], r["team_id"]), "??")} for r in pickup_rows]
    rows = pickup_values(pickup_rows, tagged)
    rows = add_surplus(rows, ols_fits(rows, band_key, flat_ok=True), key=band_key)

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
        "K/DST Surplus": round(g["kdst_surplus"], 2), "Other Surplus": round(g["other_surplus"], 2),
    } for g in streaming_split(add_signal(manager_grades(rows), surplus_sds(rows)), rows)], columns=GRADE_COLUMNS)
    return pickups_df, grades_df


def build_waiver_value_v2(league_id, years, current_year, swid, espn_s2, owner_map=None):
    """Local, uncached path."""
    return merge_waiver_value_partials(load_acquisition_partials(league_id, years, current_year, swid, espn_s2, owner_map))


def build_waiver_value_v2_cached(league_id, years, current_year, swid, espn_s2, bucket, owner_map=None):
    """Lambda path: shares the cached acquisition partials."""
    return merge_waiver_value_partials(
        load_acquisition_partials_cached(league_id, years, current_year, swid, espn_s2, bucket, owner_map))
