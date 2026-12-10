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
    return f"{team.owners[0]['firstName'][0]}{team.owners[0]['lastName'][0]}" if team.owners else "??"


def counted_started_rows(league, league_id, year, is_closed_year, bucket):
    schedule = league.espn_request.league_get(params={"view": "mMatchupScore"})["schedule"]
    counted = counted_team_weeks(schedule)

    rows = []
    for week in sorted(counted):
        if not is_closed_year and week >= league.currentMatchupPeriod:
            continue
        week_is_closed = bucket is not None and (is_closed_year or week < league.currentMatchupPeriod)
        box_scores = get_box_scores(league, league_id, year, week, bucket, is_closed=week_is_closed)
        rows += [r for r in started_player_weeks(year, week, box_scores) if r["team_id"] in counted[week]]
    return rows
