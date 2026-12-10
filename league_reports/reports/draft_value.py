"""Auction draft value: each pick's started VOR vs. what its price should buy.
See .claude/DESIGN-draft-value.md."""
from collections import defaultdict

import pandas as pd

from league_reports.cache import get_or_compute_year
from league_reports.espn_client import get_league
from league_reports.player_value import add_vor, replacement_levels
from league_reports.season_rows import counted_started_rows, owner_initials

PICK_COLUMNS = ["Season", "Owner", "Player", "Position", "Bid", "Started Weeks",
                "Started Points", "VOR", "Expected VOR", "Surplus", "VOR per $"]
GRADE_COLUMNS = ["Season", "Owner", "Picks", "Spent", "VOR", "Expected VOR", "Surplus"]


def auction_picks(picks):
    return [p for p in picks if p["bid"]]


def pick_values(picks, vor_rows):
    """One row per pick with the drafting team's started VOR that season."""
    started = defaultdict(list)
    positions = {}
    for r in vor_rows:
        started[(r["season"], r["team_id"], r["player_id"])].append(r)
        positions[r["player_id"]] = r["position"]

    rows = []
    for p in picks:
        weeks = started[(p["season"], p["team_id"], p["player_id"])]
        rows.append({
            **p,
            "position": positions.get(p["player_id"], ""),
            "started_weeks": len(weeks),
            "started_points": sum(r["points"] for r in weeks),
            "value": sum(r["vor"] for r in weeks),
        })
    return rows


def season_rates(pick_rows):
    """{season: league VOR per auction dollar}."""
    value, spent = defaultdict(float), defaultdict(float)
    for r in pick_rows:
        value[r["season"]] += r["value"]
        spent[r["season"]] += r["bid"]
    for season, dollars in spent.items():
        if dollars <= 0:
            raise ValueError(f"no auction dollars spent in {season}")
    return {season: value[season] / spent[season] for season in spent}


def add_surplus(pick_rows, rates):
    out = []
    for r in pick_rows:
        expected = r["bid"] * rates[r["season"]]
        out.append({
            **r,
            "expected": expected,
            "surplus": r["value"] - expected,
            "vor_per_dollar": r["value"] / max(r["bid"], 1),
        })
    return out


def manager_grades(pick_rows):
    """Per-owner totals per season plus an "All" season, best surplus first."""
    totals = defaultdict(lambda: {"picks": 0, "spent": 0, "value": 0.0, "expected": 0.0, "surplus": 0.0})
    for r in pick_rows:
        for season in (r["season"], "All"):
            t = totals[(season, r["owner"])]
            t["picks"] += 1
            t["spent"] += r["bid"]
            for k in ("value", "expected", "surplus"):
                t[k] += r[k]
    grades = [{"season": s, "owner": o, **t} for (s, o), t in totals.items()]
    return sorted(grades, key=lambda g: g["surplus"], reverse=True)


# --- ESPN, cache and merge ------------------------------------------------

def compute_draft_value_year(league_id, year, swid, espn_s2, current_year=None, bucket=None):
    """JSON-safe partial for one season: counted started rows plus auction picks."""
    league = get_league(league_id, year, swid, espn_s2)
    is_closed_year = current_year is not None and year < current_year
    started = counted_started_rows(league, league_id, year, is_closed_year, bucket)

    owners = {t.team_id: owner_initials(t) for t in league.teams}
    picks = auction_picks([
        {"season": year, "team_id": p.team.team_id, "owner": owners.get(p.team.team_id, "??"),
         "player_id": p.playerId, "player": p.playerName, "bid": p.bid_amount}
        for p in league.draft
    ])
    return {"started": started, "picks": picks}


def merge_draft_value_partials(partials):
    """VOR is computed here, across every season, because the replacement
    window rolls over season boundaries. Returns (picks_df, grades_df)."""
    started = [r for p in partials for r in p["started"]]
    picks = [r for p in partials for r in p["picks"]]
    if not picks:
        return pd.DataFrame(columns=PICK_COLUMNS), pd.DataFrame(columns=GRADE_COLUMNS)

    vor_rows = add_vor(started, replacement_levels(started))
    rows = pick_values(picks, vor_rows)
    rows = add_surplus(rows, season_rates(rows))

    picks_df = pd.DataFrame([{
        "Season": r["season"], "Owner": r["owner"], "Player": r["player"], "Position": r["position"],
        "Bid": r["bid"], "Started Weeks": r["started_weeks"], "Started Points": round(r["started_points"], 2),
        "VOR": round(r["value"], 2), "Expected VOR": round(r["expected"], 2),
        "Surplus": round(r["surplus"], 2), "VOR per $": round(r["vor_per_dollar"], 2),
    } for r in rows], columns=PICK_COLUMNS).sort_values("Surplus", ascending=False)

    grades_df = pd.DataFrame([{
        "Season": g["season"], "Owner": g["owner"], "Picks": g["picks"], "Spent": g["spent"],
        "VOR": round(g["value"], 2), "Expected VOR": round(g["expected"], 2), "Surplus": round(g["surplus"], 2),
    } for g in manager_grades(rows)], columns=GRADE_COLUMNS)
    return picks_df, grades_df


def build_draft_value_v2(league_id, years, current_year, swid, espn_s2):
    """Local, uncached path."""
    partials = []
    for year in years:
        print(f"Processing {year}...")
        try:
            partials.append(compute_draft_value_year(league_id, year, swid, espn_s2, current_year=current_year))
        except Exception as e:
            print(f"Failed to load {year}: {e}")
    return merge_draft_value_partials(partials)


def build_draft_value_v2_cached(league_id, years, current_year, swid, espn_s2, bucket):
    """Lambda path: closed seasons cached forever, current season always recomputed."""
    partials = []
    for year in years:
        is_closed = year < current_year
        try:
            partials.append(get_or_compute_year(
                bucket=bucket, league_id=league_id, report="draft_value", year=year, is_closed=is_closed,
                compute_fn=lambda y=year: compute_draft_value_year(
                    league_id, y, swid, espn_s2, current_year=current_year, bucket=bucket),
            ))
        except Exception as e:
            print(f"Failed to load {year}: {e}")
    return merge_draft_value_partials(partials)
