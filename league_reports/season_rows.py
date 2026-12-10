"""Per-season started rows shared by the acquisition reports (draft, waiver, ...).

Counted weeks are regular season plus winners bracket; consolation games
are excluded. For the current season only completed weeks are used.
"""
from collections import defaultdict

from league_reports.box_score_cache import get_box_scores
from league_reports.player_value import started_player_weeks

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


def owner_initials(team):
    """Uppercased so an owner whose ESPN name casing changed ("dk" -> "DK") stays one owner."""
    if not team.owners:
        return "??"
    return f"{team.owners[0]['firstName'][0]}{team.owners[0]['lastName'][0]}".upper()


def season_box_scores(league, league_id, year, is_closed_year, bucket):
    """({week: box_scores}, {week: counted team ids}) for every scheduled week;
    the current season stops before currentMatchupPeriod."""
    schedule = league.espn_request.league_get(params={"view": "mMatchupScore"})["schedule"]
    counted = counted_team_weeks(schedule)
    weeks = sorted({m["matchupPeriodId"] for m in schedule})

    by_week = {}
    for week in weeks:
        if not is_closed_year and week >= league.currentMatchupPeriod:
            continue
        week_is_closed = bucket is not None and (is_closed_year or week < league.currentMatchupPeriod)
        by_week[week] = get_box_scores(league, league_id, year, week, bucket, is_closed=week_is_closed)
    return by_week, counted


def started_rows_from(year, box_scores_by_week, counted):
    return [r for week, box_scores in sorted(box_scores_by_week.items())
            for r in started_player_weeks(year, week, box_scores) if r["team_id"] in counted.get(week, ())]


def roster_snapshots(year, box_scores_by_week):
    """Full rosters (bench and IR included) per team per week, with each player's slot and points."""
    return [
        {"season": year, "week": week, "team_id": box[f"{side}_team_id"],
         "player_ids": [p["player_id"] for p in box[f"{side}_lineup"]],
         "players": [{"player_id": p["player_id"], "position": p["position"], "slot": p["slot_position"],
                      "points": p["points"]} for p in box[f"{side}_lineup"]]}
        for week, box_scores in sorted(box_scores_by_week.items())
        for box in box_scores for side in ("home", "away")
    ]


def counted_started_rows(league, league_id, year, is_closed_year, bucket):
    by_week, counted = season_box_scores(league, league_id, year, is_closed_year, bucket)
    return started_rows_from(year, by_week, counted)
