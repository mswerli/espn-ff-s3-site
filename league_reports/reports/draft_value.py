"""Auction draft value: each pick's started VOR vs. what its price should buy.
See .claude/DESIGN-draft-value.md."""
from collections import defaultdict

COUNTED_TIERS = {"NONE", "WINNERS_BRACKET"}


def counted_team_weeks(schedule):
    """{week: {team_id}} for regular season and winners-bracket games only."""
    counted = defaultdict(set)
    for m in schedule:
        if m.get("playoffTierType", "NONE") not in COUNTED_TIERS:
            continue
        for side in ("home", "away"):
            if side in m:
                counted[m["matchupPeriodId"]].add(m[side]["teamId"])
    return dict(counted)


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
