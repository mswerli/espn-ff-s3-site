"""Trade value: started VOR each side got from the players it received.

A descriptive log, not a grade: net trade VOR barely tracks whether a team
improved (r=0.07 with all-play change, sign disagrees 55%). See
.claude/DESIGN-trade-value.md (incl. the trading-from-surplus caveat)."""
from collections import defaultdict

import pandas as pd

from league_reports.acquisitions import TRADE, prepare_acquisitions
from league_reports.lineups import lineup_slots, optimal_points

SIDE_COLUMNS = ["Season", "Week", "Owner", "Partner", "Received", "Sent", "VOR Received", "VOR Sent", "Net",
                "Lineup Gain"]
GRADE_COLUMNS = ["Season", "Owner", "Trades", "VOR Received", "VOR Sent", "Net", "Lineup Gain"]


def lineup_gains(trades, rosters, counted):
    """{(season, week, team_id): best-lineup points with the trade minus with it undone},
    summed over the team's counted weeks after the trade. counted: {(season, week, team_id)}.
    Rosters without per-player points (old partials) give no entries."""
    by_team = {(r["season"], r["week"], r["team_id"]): r["players"] for r in rosters if "players" in r}
    by_player = {(r["season"], r["week"], p["player_id"]): p for r in rosters for p in r.get("players", [])}
    if not by_team:
        return {}

    gains = {}
    for t in trades:
        season, week = t["season"], t["week"]
        for team in t["team_ids"]:
            got = {m["player_id"] for m in t["moves"] if m["to_team_id"] == team}
            gave = [m["player_id"] for m in t["moves"] if m["from_team_id"] == team]
            gain = 0.0
            for (s, w, tm), players in by_team.items():
                if s != season or tm != team or w < week or (s, w, tm) not in counted:
                    continue
                active = [p for p in players if p["slot"] != "IR"]
                held = {p["player_id"] for p in active}
                undone = [p for p in active if p["player_id"] not in got]
                undone += [by_player[(s, w, pid)] for pid in gave
                           if (s, w, pid) in by_player and pid not in held
                           and by_player[(s, w, pid)]["slot"] != "IR"]
                slots = lineup_slots(players)
                gain += optimal_points(active, slots) - optimal_points(undone, slots)
            gains[(season, week, team)] = gain
    return gains


def trade_sides(trades, tagged_rows, owners, names, gains=None):
    """Two rows per trade, one per side; net = received - sent; lineup_gain from lineup_gains."""
    gains = gains or {}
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
                "lineup_gain": gains.get((season, week, team)),
            })
    return sides


def trade_grades(sides):
    """Per-owner totals per season plus "All", ordered by season then owner (a log, not a ranking)."""
    totals = defaultdict(lambda: {"trades": 0, "vor_received": 0.0, "vor_sent": 0.0, "net": 0.0, "lineup_gain": None})
    for s in sides:
        for season in (s["season"], "All"):
            t = totals[(season, s["owner"])]
            t["trades"] += 1
            for k in ("vor_received", "vor_sent", "net"):
                t[k] += s[k]
            if s.get("lineup_gain") is not None:
                t["lineup_gain"] = (t["lineup_gain"] or 0.0) + s["lineup_gain"]
    grades = [{"season": s, "owner": o, **t} for (s, o), t in totals.items()]
    return sorted(grades, key=lambda g: (str(g["season"]), g["owner"]))


def merge_trade_value_partials(partials):
    """Acquisition partials -> (sides_df, grades_df)."""
    if not any(p["started"] for p in partials):
        return pd.DataFrame(columns=SIDE_COLUMNS), pd.DataFrame(columns=GRADE_COLUMNS)
    trades, tagged, owners, names = prepare_acquisitions(partials)
    rosters = [r for p in partials for r in p.get("rosters", [])]
    counted = {(r["season"], r["week"], r["team_id"]) for r in tagged}
    sides = trade_sides(trades, tagged, owners, names, lineup_gains(trades, rosters, counted))

    sides_df = pd.DataFrame([{
        "Season": s["season"], "Week": s["week"], "Owner": s["owner"], "Partner": s["partner"],
        "Received": ", ".join(s["received"]), "Sent": ", ".join(s["sent"]),
        "VOR Received": round(s["vor_received"], 2), "VOR Sent": round(s["vor_sent"], 2), "Net": round(s["net"], 2),
        "Lineup Gain": None if s["lineup_gain"] is None else round(s["lineup_gain"], 2),
    } for s in sides], columns=SIDE_COLUMNS)

    grades_df = pd.DataFrame([{
        "Season": g["season"], "Owner": g["owner"], "Trades": g["trades"],
        "VOR Received": round(g["vor_received"], 2), "VOR Sent": round(g["vor_sent"], 2), "Net": round(g["net"], 2),
        "Lineup Gain": None if g["lineup_gain"] is None else round(g["lineup_gain"], 2),
    } for g in trade_grades(sides)], columns=GRADE_COLUMNS)
    return sides_df, grades_df
