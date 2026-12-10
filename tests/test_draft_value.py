"""Auction draft valuation against inline picks and VOR rows (no ESPN, no S3)."""
import pytest

from league_reports.reports.draft_value import (
    add_surplus,
    auction_picks,
    counted_team_weeks,
    manager_grades,
    pick_values,
    season_rates,
)


def pick(player_id, bid, team_id=1, owner="AA", season=2024):
    return {"season": season, "team_id": team_id, "owner": owner,
            "player_id": player_id, "player": f"P{player_id}", "bid": bid}


def vor_row(player_id, vor, team_id=1, season=2024, week=1, points=10, position="RB"):
    return {"season": season, "week": week, "team_id": team_id, "player_id": player_id,
            "position": position, "points": points, "vor": vor}


def matchup(week, home, away=None, tier="NONE"):
    m = {"matchupPeriodId": week, "playoffTierType": tier, "home": {"teamId": home}}
    if away is not None:
        m["away"] = {"teamId": away}
    return m


def test_counted_team_weeks_drops_consolation():
    schedule = [
        matchup(1, 1, 2),
        matchup(15, 1, 2, "WINNERS_BRACKET"),
        matchup(15, 3, 4, "LOSERS_CONSOLATION_LADDER"),
        matchup(15, 5, 6, "WINNERS_CONSOLATION_LADDER"),
        matchup(16, 7),
    ]
    assert counted_team_weeks(schedule) == {1: {1, 2}, 15: {1, 2}, 16: {7}}


def test_auction_picks_drops_unbid():
    assert auction_picks([pick(1, 10), pick(2, 0), pick(3, None)]) == [pick(1, 10)]
    assert auction_picks([]) == []


def test_pick_values_only_drafting_team_and_season():
    rows = [
        vor_row(1, 5, week=1), vor_row(1, 3, week=2),
        vor_row(1, 100, team_id=2, week=3),
        vor_row(1, 100, season=2023),
    ]
    p1, p2 = pick_values([pick(1, 10), pick(2, 5)], rows)
    assert (p1["value"], p1["started_weeks"], p1["started_points"], p1["position"]) == (8, 2, 20, "RB")
    assert (p2["value"], p2["started_weeks"], p2["position"]) == (0, 0, "")


def test_season_rates():
    rows = [{**pick(1, 30), "value": 60}, {**pick(2, 10), "value": 20}]
    assert season_rates(rows) == {2024: 2.0}


def test_season_rates_zero_spent_raises():
    with pytest.raises(ValueError):
        season_rates([{**pick(1, 0), "value": 5}])


def test_add_surplus_sums_to_zero_and_floors_dollar():
    rows = [{**pick(1, 30), "value": 30}, {**pick(2, 0), "value": 10}]
    out = add_surplus(rows, season_rates(rows))
    assert [r["expected"] for r in out] == [40, 0]
    assert [r["surplus"] for r in out] == [-10, 10]
    assert sum(r["surplus"] for r in out) == 0
    assert out[1]["vor_per_dollar"] == 10


def test_manager_grades_per_season_and_all():
    rows = [
        {**pick(1, 10, owner="AA", season=2023), "value": 5, "expected": 2, "surplus": 3},
        {**pick(2, 20, owner="AA", season=2024), "value": 1, "expected": 4, "surplus": -3},
        {**pick(3, 5, owner="BB", season=2024), "value": 9, "expected": 1, "surplus": 8},
    ]
    grades = manager_grades(rows)
    by_key = {(g["season"], g["owner"]): g for g in grades}
    assert by_key[("All", "AA")]["picks"] == 2 and by_key[("All", "AA")]["spent"] == 30
    assert by_key[("All", "AA")]["surplus"] == 0
    assert by_key[(2024, "BB")]["surplus"] == 8
    assert [g["surplus"] for g in grades] == sorted((g["surplus"] for g in grades), reverse=True)
