"""Projection layer and player projections (no ESPN, no S3)."""
import pytest

from league_reports.projection import reliability, shrunk_per_start
from league_reports.reports.player_projections import (
    AVAILABLE, PROJECTION_COLUMNS, latest_rosters, merge_player_projections_partials, player_projections)


def test_reliability_uses_largest_measured_k():
    assert reliability("RB", 3) == 0.23
    assert reliability("RB", 20) == 0.46
    assert reliability("RB", 0) == 0.0
    assert reliability("XX", 8) == 0.0
    assert reliability("K", 8) == 0.0


def test_shrunk_per_start():
    assert shrunk_per_start(40, 4, "RB") == (10, pytest.approx(3.7))
    assert shrunk_per_start(5, 0, "RB") == (None, None)


def vor_row(week, player_id, vor, season=2026, position="RB", team_id=1):
    return {"season": season, "week": week, "team_id": team_id, "player_id": player_id,
            "position": position, "points": 10, "vor": vor}


def test_latest_rosters_uses_last_week_of_season():
    rosters = [{"season": 2026, "week": 1, "team_id": 1, "player_ids": [1, 2]},
               {"season": 2026, "week": 2, "team_id": 1, "player_ids": [1]},
               {"season": 2025, "week": 17, "team_id": 2, "player_ids": [2]}]
    assert latest_rosters(rosters, 2026) == {1: 1}
    assert latest_rosters(rosters, 2024) == {}


def test_player_projections_last_eight_available_and_sorted():
    rows = [vor_row(w, 1, 100 if w == 1 else 10) for w in range(1, 10)]  # week 1 drops out
    rows += [vor_row(1, 2, 50, position="K"), vor_row(1, 3, 99, season=2025)]
    out = player_projections(rows, 2026, {1: 1}, {(2026, 1): "AA"}, {1: "Pat", 2: "Kim"})
    assert [r["player"] for r in out] == ["Pat", "Kim"]
    pat, kim = out
    assert (pat["starts"], pat["recent_vor_per_start"], pat["rostered_by"]) == (9, 10, "AA")
    assert pat["projected"] == pytest.approx(4.6)
    assert (kim["rostered_by"], kim["projected"]) == (AVAILABLE, 0)


def test_merge_empty_keeps_columns():
    df = merge_player_projections_partials([{"started": []}], 2026)
    assert df.empty and list(df.columns) == PROJECTION_COLUMNS
