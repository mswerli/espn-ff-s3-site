"""Auction draft value: each pick's started VOR vs. what its price should buy.
See .claude/DESIGN-draft-value.md."""
import math
import statistics
from collections import defaultdict

import pandas as pd

from league_reports.acquisitions import DRAFT, prepare_acquisitions
from league_reports.player_value import replacement_levels
from league_reports.projection import shrunk_per_start
from league_reports.reports.acquisition_mix import load_acquisition_partials, load_acquisition_partials_cached

PICK_COLUMNS = ["Season", "Owner", "Player", "Position", "Bid", "Started Weeks",
                "Started Points", "VOR", "Expected VOR", "Surplus", "VOR per $",
                "VOR per Start", "Projected VOR per Start"]
GRADE_COLUMNS = ["Season", "Owner", "Picks", "Spent", "VOR", "Expected VOR", "Surplus", "Avg Surplus", "Signal"]
CURVE_COLUMNS = ["Position", "Tier", "Picks", "Mean VOR", "Median VOR", "P25 VOR", "P75 VOR", "VOR <= 0 %",
                 "< 8 Starts %", "Mean Residual", "Residual SE", "Seasons +", "Seasons -"]
FIT_COLUMNS = ["Season", "Picks", "Spent", "Intercept", "Slope"]
POSITION_PRICE_COLUMNS = ["Position", "Picks", "Baseline", "Expected VOR at $1", "Expected VOR per Extra $"]
POSITION_ORDER = ["QB", "RB", "WR", "TE", "K", "D/ST"]
TIERS = [(1, "$1"), (5, "$2-5"), (15, "$6-15"), (30, "$16-30"), (math.inf, "$31+")]
SHORT_SEASON_STARTS = 8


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


def season_key(row):
    return row["season"]


def ols_fits(rows, key, flat_ok=False):
    """{key: (a, b)} from an OLS fit of value = a + b * bid per group. A group with
    fewer than 2 distinct bids raises, or gets (mean value, 0) when flat_ok."""
    bids, values = defaultdict(list), defaultdict(list)
    for r in rows:
        bids[key(r)].append(r["bid"])
        values[key(r)].append(r["value"])
    fits = {}
    for group in bids:
        if len(set(bids[group])) < 2:
            if not flat_ok:
                raise ValueError(f"cannot price {group}")
            fits[group] = (statistics.mean(values[group]), 0.0)
            continue
        fit = statistics.linear_regression(bids[group], values[group])
        fits[group] = (fit.intercept, fit.slope)
    return fits


def season_fits(pick_rows):
    """{season: (a, b)} per-season draft price fit."""
    return ols_fits(pick_rows, season_key)


def add_surplus(rows, fits, key=season_key):
    """fits: {key: (a, b)}; expected = a + b * bid."""
    out = []
    for r in rows:
        a, b = fits[key(r)]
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


def per_start_columns(row):
    """F9 output columns for a pick or pickup row."""
    per_start, projected = shrunk_per_start(row["value"], row["started_weeks"], row["position"])
    return {"VOR per Start": None if per_start is None else round(per_start, 2),
            "Projected VOR per Start": None if projected is None else round(projected, 2)}


def bid_tier(bid):
    return next(label for upper, label in TIERS if bid <= upper)


def price_curve(rows):
    """One dict per (position, tier): VOR spread, bust rates and residual vs the season fit."""
    cells = defaultdict(list)
    for r in rows:
        cells[(r["position"], bid_tier(r["bid"]))].append(r)
    tier_order = {label: i for i, (_, label) in enumerate(TIERS)}

    out = []
    for (position, tier), cell in sorted(cells.items(), key=lambda kv: (kv[0][0], tier_order[kv[0][1]])):
        values = [r["value"] for r in cell]
        residuals = [r["surplus"] for r in cell]
        n = len(cell)
        p25, _, p75 = statistics.quantiles(values, n=4, method="inclusive") if n > 1 else values * 3
        by_season = defaultdict(list)
        for r in cell:
            by_season[r["season"]].append(r["surplus"])
        season_means = [statistics.mean(v) for v in by_season.values()]
        out.append({
            "position": position, "tier": tier, "picks": n,
            "mean": statistics.mean(values), "median": statistics.median(values), "p25": p25, "p75": p75,
            "no_value_rate": sum(v <= 0 for v in values) / n,
            "short_rate": sum(r["started_weeks"] < SHORT_SEASON_STARTS for r in cell) / n,
            "mean_residual": statistics.mean(residuals),
            "residual_se": statistics.stdev(residuals) / math.sqrt(n) if n > 1 else None,
            "seasons_pos": sum(m > 0 for m in season_means),
            "seasons_neg": sum(m < 0 for m in season_means),
        })
    return out


def position_prices(pick_rows, levels, seasons):
    """Per position (plus "All"): picks, mean replacement level over seasons, and the
    VOR-on-bid fit as expected VOR at $1 (a + b) and per extra $ (b). Picks with no
    known position count only toward "All"."""
    fits = ols_fits(pick_rows, lambda r: r["position"], flat_ok=True)
    pooled = ols_fits(pick_rows, lambda r: "All", flat_ok=True)["All"]
    baselines = defaultdict(list)
    for (season, _, pos), level in levels.items():
        if season in seasons:
            baselines[pos].append(level)

    rank = {p: i for i, p in enumerate(POSITION_ORDER)}
    positions = sorted((p for p in fits if p), key=lambda p: (rank.get(p, len(rank)), p))
    out = []
    for pos in positions + ["All"]:
        a, b = pooled if pos == "All" else fits[pos]
        out.append({
            "position": pos,
            "picks": sum(pos in ("All", r["position"]) for r in pick_rows),
            "baseline": statistics.mean(baselines[pos]) if baselines.get(pos) else None,
            "at_one": a + b,
            "per_dollar": b,
        })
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
        **per_start_columns(r),
    } for r in rows], columns=PICK_COLUMNS).sort_values("Surplus", ascending=False)

    grades_df = pd.DataFrame([{
        "Season": g["season"], "Owner": g["owner"], "Picks": g["picks"], "Spent": g["spent"],
        "VOR": round(g["value"], 2), "Expected VOR": round(g["expected"], 2), "Surplus": round(g["surplus"], 2),
        "Avg Surplus": round(g["avg_surplus"], 2), "Signal": g["signal"],
    } for g in add_signal(manager_grades(rows), surplus_sds(rows))], columns=GRADE_COLUMNS)
    return picks_df, grades_df


def merge_draft_price_partials(partials, closed_before=None):
    """Acquisition partials -> (curve_df, fits_df). The curve pools seasons before
    closed_before (an in-progress season drags VOR down); fits cover every season."""
    picks = auction_picks([d for p in partials for d in p.get("draft", [])])
    if not picks:
        return pd.DataFrame(columns=CURVE_COLUMNS), pd.DataFrame(columns=FIT_COLUMNS)

    rows = priced_picks(picks, partials)
    fits = season_fits(rows)
    fits_df = pd.DataFrame([{
        "Season": season, "Picks": sum(r["season"] == season for r in rows),
        "Spent": sum(r["bid"] for r in rows if r["season"] == season),
        "Intercept": round(a, 2), "Slope": round(b, 3),
    } for season, (a, b) in sorted(fits.items())], columns=FIT_COLUMNS)

    closed = [r for r in rows if closed_before is None or r["season"] < closed_before]
    curve_df = pd.DataFrame([{
        "Position": c["position"], "Tier": c["tier"], "Picks": c["picks"],
        "Mean VOR": round(c["mean"], 2), "Median VOR": round(c["median"], 2),
        "P25 VOR": round(c["p25"], 2), "P75 VOR": round(c["p75"], 2),
        "VOR <= 0 %": round(100 * c["no_value_rate"], 1), "< 8 Starts %": round(100 * c["short_rate"], 1),
        "Mean Residual": round(c["mean_residual"], 2),
        "Residual SE": None if c["residual_se"] is None else round(c["residual_se"], 2),
        "Seasons +": c["seasons_pos"], "Seasons -": c["seasons_neg"],
    } for c in price_curve(closed)], columns=CURVE_COLUMNS)
    return curve_df, fits_df


def merge_position_price_partials(partials, closed_before):
    """Acquisition partials -> position price table, pooled over auction seasons
    before closed_before (an in-progress season's VOR is still accumulating)."""
    picks = auction_picks([d for p in partials for d in p.get("draft", [])])
    rows = [r for r in priced_picks(picks, partials) if r["season"] < closed_before] if picks else []
    if not rows:
        return pd.DataFrame(columns=POSITION_PRICE_COLUMNS)

    levels = replacement_levels([r for p in partials for r in p.get("started", [])])
    prices = position_prices(rows, levels, {r["season"] for r in rows})
    return pd.DataFrame([{
        "Position": c["position"], "Picks": c["picks"],
        "Baseline": None if c["baseline"] is None else round(c["baseline"], 1),
        "Expected VOR at $1": round(c["at_one"], 1), "Expected VOR per Extra $": round(c["per_dollar"], 2),
    } for c in prices], columns=POSITION_PRICE_COLUMNS)


def build_draft_value_v2(league_id, years, current_year, swid, espn_s2, owner_map=None):
    """Local, uncached path."""
    return merge_draft_value_partials(load_acquisition_partials(league_id, years, current_year, swid, espn_s2, owner_map))


def build_position_prices_v2(league_id, years, current_year, swid, espn_s2, owner_map=None):
    """Local, uncached path."""
    return merge_position_price_partials(
        load_acquisition_partials(league_id, years, current_year, swid, espn_s2, owner_map), current_year)


def build_draft_reports_v2_cached(league_id, years, current_year, swid, espn_s2, bucket, owner_map=None):
    """Lambda path: (picks_df, position_prices_df) from one load of the cached partials."""
    partials = load_acquisition_partials_cached(league_id, years, current_year, swid, espn_s2, bucket, owner_map)
    picks_df, _grades_df = merge_draft_value_partials(partials)
    return picks_df, merge_position_price_partials(partials, current_year)
