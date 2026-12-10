"""Waiver/free-agent pickup value: started VOR after the add vs. what the FAAB
bid should buy. See .claude/DESIGN-waiver-value.md."""
from collections import defaultdict

from league_reports.reports.draft_value import season_rates

PICKUP_TYPES = {"WAIVER": "Waiver", "FREEAGENT": "Free Agent"}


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
