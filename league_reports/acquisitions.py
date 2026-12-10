"""How each player reached each team: draft, waiver/FA pickup, or trade.

Trades are detected from week-to-week roster snapshots (ESPN's own trade
records are incomplete). See .claude/DESIGN-acquisition-mix.md.
"""
from bisect import bisect_right
from collections import defaultdict

DRAFT, PICKUP, TRADE, OTHER = "Draft", "Waiver/FA", "Trade", "Other"


def detect_trades(rosters, pickups, draft=()):
    """[{season, week, team_ids, moves: [{player_id, from_team_id, to_team_id}]}].
    A player appearing on a new team counts as traded unless that team picked
    him up after he was last seen on his previous team. Draft picks seed each
    player's team (at week -1, before week-0 preseason pickups), so preseason
    trades are caught in week 1."""
    drafted = defaultdict(list)
    for d in draft:
        drafted[(d["season"], d["team_id"])].append(d["player_id"])
    rosters = [{"season": s, "week": -1, "team_id": t, "player_ids": ids}
               for (s, t), ids in drafted.items()] + list(rosters)

    pickup_weeks = defaultdict(list)
    for p in pickups:
        pickup_weeks[(p["season"], p["team_id"], p["player_id"])].append(p["week"])

    grouped = defaultdict(list)
    last_seen = {}
    for snap in sorted(rosters, key=lambda r: (r["season"], r["week"])):
        season, week, team = snap["season"], snap["week"], snap["team_id"]
        for player in snap["player_ids"]:
            prev = last_seen.get((season, player))
            last_seen[(season, player)] = (team, week)
            if prev is None or prev[0] == team:
                continue
            prev_team, prev_week = prev
            if any(prev_week < w <= week for w in pickup_weeks[(season, team, player)]):
                continue
            key = (season, week, frozenset((prev_team, team)))
            grouped[key].append({"player_id": player, "from_team_id": prev_team, "to_team_id": team})

    return [{"season": s, "week": w, "team_ids": sorted(teams), "moves": moves}
            for (s, w, teams), moves in sorted(grouped.items(), key=lambda kv: (kv[0][0], kv[0][1]))]


def acquisition_events(draft, pickups, trades):
    events = [{"season": d["season"], "week": 0, "team_id": d["team_id"], "player_id": d["player_id"], "source": DRAFT}
              for d in draft]
    events += [{"season": p["season"], "week": p["week"], "team_id": p["team_id"], "player_id": p["player_id"],
                "source": PICKUP} for p in pickups]
    events += [{"season": t["season"], "week": t["week"], "team_id": m["to_team_id"], "player_id": m["player_id"],
                "source": TRADE} for t in trades for m in t["moves"]]
    return events


def tag_sources(started_rows, events):
    """Copies of rows with the source (and acquired_week) of the team's latest
    acquisition of the player at or before that week; Other/None if none."""
    by_key = defaultdict(list)
    for e in events:
        by_key[(e["season"], e["team_id"], e["player_id"])].append((e["week"], e["source"]))
    for evs in by_key.values():
        evs.sort(key=lambda e: e[0])

    out = []
    for r in started_rows:
        evs = by_key.get((r["season"], r["team_id"], r["player_id"]), [])
        idx = bisect_right([w for w, _ in evs], r["week"])
        week, source = evs[idx - 1] if idx else (None, OTHER)
        out.append({**r, "source": source, "acquired_week": week})
    return out
