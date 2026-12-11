"""VOR core against hand-built box scores and rows (no ESPN, no S3)."""
import pytest

from league_reports.player_value import (
    add_vor,
    percentile,
    replacement_levels,
    started_player_weeks,
)


def player(player_id, position, points, slot=None):
    return {
        "player_id": player_id,
        "name": f"P{player_id}",
        "position": position,
        "slot_position": slot or position,
        "points": points,
    }


def row(season, week, position, points, player_id=1):
    return {"season": season, "week": week, "team_id": 1, "player_id": player_id,
            "name": f"P{player_id}", "position": position, "points": points}


def test_started_player_weeks_skips_bench_ir_and_unscored():
    box = {
        "home_team_id": 1, "away_team_id": 2,
        "home_lineup": [player(11, "QB", 20), player(12, "RB", 30, "BE"), player(13, "WR", 5, "IR")],
        "away_lineup": [player(21, "RB", 10), player(22, "TE", None)],
    }
    rows = started_player_weeks(2024, 3, [box])
    assert [(r["team_id"], r["player_id"], r["points"]) for r in rows] == [(1, 11, 20), (2, 21, 10)]
    assert rows[0]["season"] == 2024 and rows[0]["week"] == 3


def test_percentile_interpolates():
    assert percentile([10, 0, 20, 30], 0.0) == 0
    assert percentile([10, 0, 20, 30], 1.0) == 30
    assert percentile([0, 10, 20, 30], 0.25) == 7.5
    assert percentile([5], 0.25) == 5


def test_percentile_empty_raises():
    with pytest.raises(ValueError):
        percentile([], 0.25)


def two_players(season, week, position, p1, p2):
    return [row(season, week, position, p1, player_id=1), row(season, week, position, p2, player_id=2)]


def test_week_one_uses_prior_season_and_excludes_itself():
    rows = two_players(2023, 1, "QB", 10, 30) + two_players(2023, 2, "QB", 20, 40)
    rows.append(row(2024, 1, "QB", 1000))
    levels = replacement_levels(rows, pct=0.5, window_weeks=2, min_weeks=1, min_starts=1)
    assert levels[(2024, 1, "QB")] == 25


def test_old_weeks_drop_out_of_window():
    rows = []
    for week, p1, p2 in [(1, 100, 100), (2, 10, 30), (3, 20, 40), (4, 0, 0)]:
        rows += two_players(2023, week, "RB", p1, p2)
    levels = replacement_levels(rows, pct=0.5, window_weeks=2, min_weeks=1, min_starts=1)
    assert levels[(2023, 4, "RB")] == 25


def test_cold_start_uses_first_season_full_level():
    rows = []
    for week, p1, p2 in [(1, 0, 20), (2, 10, 30), (3, 20, 40)]:
        rows += two_players(2019, week, "WR", p1, p2)
    rows.append(row(2020, 1, "WR", 99))
    levels = replacement_levels(rows, pct=0.5, window_weeks=17, min_weeks=2, min_starts=1)
    assert levels[(2019, 1, "WR")] == 20
    assert levels[(2019, 2, "WR")] == 20
    assert levels[(2019, 3, "WR")] == 15
    assert levels[(2020, 1, "WR")] == 20


def test_baseline_uses_player_averages_not_weekly_variance():
    steady, swingy, star = [10, 10, 10, 10], [0, 20, 0, 20], [30, 30, 30, 30]
    rows = []
    for week in range(1, 5):
        rows += [row(2023, week, "K", steady[week - 1], player_id=1),
                 row(2023, week, "K", swingy[week - 1], player_id=2),
                 row(2023, week, "K", star[week - 1], player_id=3)]
    rows.append(row(2023, 5, "K", 0, player_id=1))
    levels = replacement_levels(rows, pct=0.0, window_weeks=17, min_weeks=1)
    assert levels[(2023, 5, "K")] == 10


def test_min_starts_excludes_spot_starts_with_fallback():
    rows = [row(2023, w, "TE", pts, player_id=1) for w, pts in [(1, 10), (2, 10), (3, 10)]]
    rows += [row(2023, w, "TE", 20, player_id=2) for w in (1, 2, 3)]
    rows += [row(2023, 1, "TE", 0, player_id=3), row(2023, 4, "TE", 0, player_id=1)]
    levels = replacement_levels(rows, pct=0.0, window_weeks=17, min_weeks=1, min_starts=3)
    assert levels[(2023, 4, "TE")] == 10

    sparse = [row(2023, 1, "TE", 10, player_id=1), row(2023, 1, "TE", 20, player_id=2),
              row(2023, 2, "TE", 0, player_id=1)]
    levels = replacement_levels(sparse, pct=0.0, window_weeks=17, min_weeks=1, min_starts=3)
    assert levels[(2023, 2, "TE")] == 10


def test_replacement_levels_empty():
    assert replacement_levels([]) == {}


def test_add_vor():
    rows = [row(2024, 1, "QB", 25)]
    out = add_vor(rows, {(2024, 1, "QB"): 15})
    assert out[0]["replacement"] == 15 and out[0]["vor"] == 10
    assert "vor" not in rows[0]


def test_add_vor_missing_level_raises():
    with pytest.raises(ValueError):
        add_vor([row(2024, 1, "K", 8)], {(2024, 1, "QB"): 15})
