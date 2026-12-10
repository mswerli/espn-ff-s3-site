"""Trade value: started VOR each side got from the players it received.
See .claude/DESIGN-trade-value.md (incl. the trading-from-surplus caveat)."""
from collections import defaultdict

from league_reports.acquisitions import TRADE


def trade_sides(trades, tagged_rows, owners, names):
    """Two rows per trade, one per side; net = received - sent."""
    received_vor = defaultdict(float)
    for r in tagged_rows:
        if r["source"] == TRADE:
            received_vor[(r["season"], r["team_id"], r["player_id"], r["acquired_week"])] += r["vor"]

    sides = []
    for t in trades:
        season, week = t["season"], t["week"]
        a, b = t["team_ids"]
        for team, partner in ((a, b), (b, a)):
            got = [m["player_id"] for m in t["moves"] if m["to_team_id"] == team]
            gave = [m["player_id"] for m in t["moves"] if m["from_team_id"] == team]
            vor_received = sum(received_vor[(season, team, p, week)] for p in got)
            vor_sent = sum(received_vor[(season, partner, p, week)] for p in gave)
            sides.append({
                "season": season, "week": week,
                "owner": owners.get((season, team), "??"), "partner": owners.get((season, partner), "??"),
                "received": [names.get(p, str(p)) for p in got], "sent": [names.get(p, str(p)) for p in gave],
                "vor_received": vor_received, "vor_sent": vor_sent, "net": vor_received - vor_sent,
            })
    return sides


def trade_grades(sides):
    """Per-owner totals per season plus "All", best net first."""
    totals = defaultdict(lambda: {"trades": 0, "vor_received": 0.0, "vor_sent": 0.0, "net": 0.0})
    for s in sides:
        for season in (s["season"], "All"):
            t = totals[(season, s["owner"])]
            t["trades"] += 1
            for k in ("vor_received", "vor_sent", "net"):
                t[k] += s[k]
    grades = [{"season": s, "owner": o, **t} for (s, o), t in totals.items()]
    return sorted(grades, key=lambda g: g["net"], reverse=True)
