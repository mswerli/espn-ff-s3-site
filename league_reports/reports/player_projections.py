"""Current-season player projections for waiver decisions.
See .claude/DESIGN-player-projections.md."""
from collections import defaultdict

import pandas as pd

from league_reports.acquisitions import prepare_acquisitions
from league_reports.projection import MAX_STARTS, reliability, shrunk_per_start

AVAILABLE = "Available"
PROJECTION_COLUMNS = ["Player", "Position", "Rostered By", "Starts", "Last Start Week",
                      "Recent VOR per Start", "Reliability", "Projected VOR per Start"]


def latest_rosters(rosters, season):
    """{player_id: team_id} from the season's latest roster week."""
    season_rosters = [r for r in rosters if r["season"] == season]
    if not season_rosters:
        return {}
    last_week = max(r["week"] for r in season_rosters)
    return {pid: r["team_id"] for r in season_rosters if r["week"] == last_week for pid in r["player_ids"]}


def player_projections(tagged_rows, season, rostered, owners, names):
    """One row per player started this season, best projection first.
    rostered: {player_id: team_id}; owners: {(season, team_id): owner}."""
    by_player = defaultdict(list)
    for r in tagged_rows:
        if r["season"] == season:
            by_player[r["player_id"]].append(r)

    out = []
    for player_id, rows in by_player.items():
        rows.sort(key=lambda r: r["week"])
        recent = rows[-MAX_STARTS:]
        position = rows[-1]["position"]
        per_start, projected = shrunk_per_start(sum(r["vor"] for r in recent), len(recent), position)
        team = rostered.get(player_id)
        out.append({
            "player": names.get(player_id) or rows[-1].get("name", str(player_id)),
            "position": position,
            "rostered_by": owners.get((season, team), "??") if team is not None else AVAILABLE,
            "starts": len(rows), "last_start_week": rows[-1]["week"],
            "recent_vor_per_start": per_start, "reliability": reliability(position, len(recent)),
            "projected": projected,
        })
    return sorted(out, key=lambda r: r["projected"], reverse=True)


def merge_player_projections_partials(partials, season):
    if not any(p["started"] for p in partials):
        return pd.DataFrame(columns=PROJECTION_COLUMNS)
    _, tagged, owners, names = prepare_acquisitions(partials)
    rostered = latest_rosters([r for p in partials for r in p.get("rosters", [])], season)
    return pd.DataFrame([{
        "Player": r["player"], "Position": r["position"], "Rostered By": r["rostered_by"],
        "Starts": r["starts"], "Last Start Week": r["last_start_week"],
        "Recent VOR per Start": round(r["recent_vor_per_start"], 2), "Reliability": r["reliability"],
        "Projected VOR per Start": round(r["projected"], 2),
    } for r in player_projections(tagged, season, rostered, owners, names)], columns=PROJECTION_COLUMNS)
