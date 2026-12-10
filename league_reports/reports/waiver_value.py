"""Waiver/free-agent pickup value: started VOR after the add vs. what the FAAB
bid should buy. See .claude/DESIGN-waiver-value.md."""
from collections import defaultdict

import pandas as pd

from league_reports.cache import get_or_compute_year
from league_reports.espn_client import get_league
from league_reports.player_value import add_vor, replacement_levels
from league_reports.reports.draft_value import add_surplus, manager_grades, season_rates
from league_reports.season_rows import counted_started_rows, owner_initials
from league_reports.transaction_cache import get_transactions

PICKUP_TYPES = {"WAIVER": "Waiver", "FREEAGENT": "Free Agent"}

PICKUP_COLUMNS = ["Season", "Week", "Owner", "Player", "Position", "Type", "Bid", "Started Weeks",
                  "Started Points", "VOR", "Expected VOR", "Surplus", "VOR per $"]
GRADE_COLUMNS = ["Season", "Owner", "Pickups", "Spent", "VOR", "Expected VOR", "Surplus"]


def pickups(transactions, season, owners, names):
    """One row per ADD in an executed waiver/free-agent transaction."""
    rows = []
    for t in transactions:
        if t["type"] not in PICKUP_TYPES or t["status"] != "EXECUTED":
            continue
        for i in t["items"]:
            if i["type"] != "ADD":
                continue
            team_id = i["to_team_id"]
            rows.append({
                "season": season, "week": t["week"], "team_id": team_id,
                "owner": owners.get(team_id, "??"), "player_id": i["player_id"],
                "player": names.get(i["player_id"], ""), "type": PICKUP_TYPES[t["type"]], "bid": t["bid"],
            })
    return rows


def _stint_ends(pickup_rows):
    """End week (exclusive) for each pickup: the same team's next add of the
    same player that season, else open-ended."""
    by_key = defaultdict(list)
    for idx, p in enumerate(pickup_rows):
        by_key[(p["season"], p["team_id"], p["player_id"])].append(idx)
    ends = [float("inf")] * len(pickup_rows)
    for idxs in by_key.values():
        idxs.sort(key=lambda i: pickup_rows[i]["week"])
        for cur, nxt in zip(idxs, idxs[1:]):
            ends[cur] = pickup_rows[nxt]["week"]
    return ends


def pickup_values(pickup_rows, vor_rows):
    started = defaultdict(list)
    positions = {}
    for r in vor_rows:
        started[(r["season"], r["team_id"], r["player_id"])].append(r)
        positions[r["player_id"]] = r["position"]

    rows = []
    for p, end in zip(pickup_rows, _stint_ends(pickup_rows)):
        weeks = [r for r in started[(p["season"], p["team_id"], p["player_id"])]
                 if p["week"] <= r["week"] < end]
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

def compute_waiver_value_year(league_id, year, swid, espn_s2, current_year=None, bucket=None):
    """JSON-safe partial for one season: counted started rows plus pickups."""
    league = get_league(league_id, year, swid, espn_s2)
    is_closed_year = current_year is not None and year < current_year
    started = counted_started_rows(league, league_id, year, is_closed_year, bucket)
    transactions = get_transactions(league, league_id, year, bucket, is_closed=is_closed_year)
    owners = {t.team_id: owner_initials(t) for t in league.teams}
    return {"started": started, "pickups": pickups(transactions, year, owners, league.player_map)}


def merge_waiver_value_partials(partials):
    """VOR across every season (rolling window), then pickup values. Returns (pickups_df, grades_df)."""
    started = [r for p in partials for r in p["started"]]
    pickup_rows = [r for p in partials for r in p["pickups"]]
    if not pickup_rows:
        return pd.DataFrame(columns=PICKUP_COLUMNS), pd.DataFrame(columns=GRADE_COLUMNS)

    vor_rows = add_vor(started, replacement_levels(started))
    rows = pickup_values(pickup_rows, vor_rows)
    rows = add_surplus(rows, faab_rates(rows))

    pickups_df = pd.DataFrame([{
        "Season": r["season"], "Week": r["week"], "Owner": r["owner"], "Player": r["player"],
        "Position": r["position"], "Type": r["type"], "Bid": r["bid"], "Started Weeks": r["started_weeks"],
        "Started Points": round(r["started_points"], 2), "VOR": round(r["value"], 2),
        "Expected VOR": round(r["expected"], 2), "Surplus": round(r["surplus"], 2),
        "VOR per $": round(r["vor_per_dollar"], 2),
    } for r in rows], columns=PICKUP_COLUMNS).sort_values("Surplus", ascending=False)

    grades_df = pd.DataFrame([{
        "Season": g["season"], "Owner": g["owner"], "Pickups": g["picks"], "Spent": g["spent"],
        "VOR": round(g["value"], 2), "Expected VOR": round(g["expected"], 2), "Surplus": round(g["surplus"], 2),
    } for g in manager_grades(rows)], columns=GRADE_COLUMNS)
    return pickups_df, grades_df


def build_waiver_value_v2(league_id, years, current_year, swid, espn_s2):
    """Local, uncached path."""
    partials = []
    for year in years:
        print(f"Processing {year}...")
        try:
            partials.append(compute_waiver_value_year(league_id, year, swid, espn_s2, current_year=current_year))
        except Exception as e:
            print(f"Failed to load {year}: {e}")
    return merge_waiver_value_partials(partials)


def build_waiver_value_v2_cached(league_id, years, current_year, swid, espn_s2, bucket):
    """Lambda path: closed seasons cached forever, current season always recomputed."""
    partials = []
    for year in years:
        try:
            partials.append(get_or_compute_year(
                bucket=bucket, league_id=league_id, report="waiver_value", year=year,
                is_closed=year < current_year,
                compute_fn=lambda y=year: compute_waiver_value_year(
                    league_id, y, swid, espn_s2, current_year=current_year, bucket=bucket),
            ))
        except Exception as e:
            print(f"Failed to load {year}: {e}")
    return merge_waiver_value_partials(partials)
