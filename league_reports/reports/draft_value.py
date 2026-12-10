"""Auction draft value: each pick's started VOR vs. what its price should buy.
See .claude/DESIGN-draft-value.md."""
import math
import statistics
from collections import defaultdict

import pandas as pd

from league_reports.acquisitions import DRAFT, prepare_acquisitions
from league_reports.reports.acquisition_mix import load_acquisition_partials, load_acquisition_partials_cached

PICK_COLUMNS = ["Season", "Owner", "Player", "Position", "Bid", "Started Weeks",
                "Started Points", "VOR", "Expected VOR", "Surplus", "VOR per $"]
GRADE_COLUMNS = ["Season", "Owner", "Picks", "Spent", "VOR", "Expected VOR", "Surplus", "Avg Surplus", "Signal"]


def auction_picks(picks):
    return [p for p in picks if p.get("bid")]


def pick_values(picks, tagged_rows):
    """One row per pick with the drafting team's started VOR credited to the
    draft: it stops at that team's next acquisition of the player."""
    started = defaultdict(list)
    positions = {}
    for r in tagged_rows:
        positions[r["player_id"]] = r["position"]
        if r["source"] == DRAFT:
            started[(r["season"], r["team_id"], r["player_id"])].append(r)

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


def season_fits(pick_rows):
    """{season: (a, b)} from an OLS fit of value = a + b * bid per season."""
    bids, values = defaultdict(list), defaultdict(list)
    for r in pick_rows:
        bids[r["season"]].append(r["bid"])
        values[r["season"]].append(r["value"])
    fits = {}
    for season in bids:
        if len(set(bids[season])) < 2:
            raise ValueError(f"cannot price {season}")
        fit = statistics.linear_regression(bids[season], values[season])
        fits[season] = (fit.intercept, fit.slope)
    return fits


def no_intercept(rates):
    """{season: rate} -> {season: (0, rate)}, so add_surplus prices bid * rate."""
    return {season: (0.0, rate) for season, rate in rates.items()}


def add_surplus(rows, fits):
    """fits: {season: (a, b)}; expected = a + b * bid."""
    out = []
    for r in rows:
        a, b = fits[r["season"]]
        expected = a + b * r["bid"]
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


def surplus_sds(rows):
    """{season: sample SD of per-acquisition surplus}, plus "All"; None with fewer than 2 rows."""
    by_season = defaultdict(list)
    for r in rows:
        by_season[r["season"]].append(r["surplus"])
        by_season["All"].append(r["surplus"])
    return {s: statistics.stdev(v) if len(v) > 1 else None for s, v in by_season.items()}


def add_signal(grades, sds):
    """Adds avg_surplus and signal: Positive/Negative when |surplus| >= 2*SE
    (SE = league SD * sqrt(n)), else Noise."""
    out = []
    for g in grades:
        sd = sds.get(g["season"])
        se = sd * math.sqrt(g["picks"]) if sd is not None else None
        if se is None or abs(g["surplus"]) < 2 * se:
            signal = "Noise"
        else:
            signal = "Positive" if g["surplus"] > 0 else "Negative"
        out.append({**g, "avg_surplus": g["surplus"] / g["picks"], "signal": signal})
    return out


# --- ESPN, cache and merge ------------------------------------------------

def priced_picks(picks, partials):
    """Auction picks with owner, credited VOR and surplus against their season's fit.
    VOR is computed across every season because the replacement window rolls over."""
    _, tagged, owners, _ = prepare_acquisitions(partials)
    picks = [{**d, "owner": owners.get((d["season"], d["team_id"]), "??")} for d in picks]
    rows = pick_values(picks, tagged)
    return add_surplus(rows, season_fits(rows))


def merge_draft_value_partials(partials):
    """Acquisition partials -> (picks_df, grades_df)."""
    picks = auction_picks([d for p in partials for d in p.get("draft", [])])
    if not picks:
        return pd.DataFrame(columns=PICK_COLUMNS), pd.DataFrame(columns=GRADE_COLUMNS)

    rows = priced_picks(picks, partials)

    picks_df = pd.DataFrame([{
        "Season": r["season"], "Owner": r["owner"], "Player": r["player"], "Position": r["position"],
        "Bid": r["bid"], "Started Weeks": r["started_weeks"], "Started Points": round(r["started_points"], 2),
        "VOR": round(r["value"], 2), "Expected VOR": round(r["expected"], 2),
        "Surplus": round(r["surplus"], 2), "VOR per $": round(r["vor_per_dollar"], 2),
    } for r in rows], columns=PICK_COLUMNS).sort_values("Surplus", ascending=False)

    grades_df = pd.DataFrame([{
        "Season": g["season"], "Owner": g["owner"], "Picks": g["picks"], "Spent": g["spent"],
        "VOR": round(g["value"], 2), "Expected VOR": round(g["expected"], 2), "Surplus": round(g["surplus"], 2),
        "Avg Surplus": round(g["avg_surplus"], 2), "Signal": g["signal"],
    } for g in add_signal(manager_grades(rows), surplus_sds(rows))], columns=GRADE_COLUMNS)
    return picks_df, grades_df


def build_draft_value_v2(league_id, years, current_year, swid, espn_s2):
    """Local, uncached path."""
    return merge_draft_value_partials(load_acquisition_partials(league_id, years, current_year, swid, espn_s2))


def build_draft_value_v2_cached(league_id, years, current_year, swid, espn_s2, bucket):
    """Lambda path: shares the cached acquisition partials."""
    return merge_draft_value_partials(
        load_acquisition_partials_cached(league_id, years, current_year, swid, espn_s2, bucket))
