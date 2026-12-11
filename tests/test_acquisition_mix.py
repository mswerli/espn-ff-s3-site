"""Acquisition mix aggregation and merge (no ESPN, no S3)."""
import pytest

from league_reports.reports.acquisition_mix import MIX_COLUMNS, merge_acquisition_mix_partials, source_mix


def tagged(season, team_id, source, points, vor):
    return {"season": season, "team_id": team_id, "source": source, "points": points, "vor": vor}


def test_source_mix_shares_sum_to_100():
    rows = [tagged(2024, 1, "Draft", 60, 10), tagged(2024, 1, "Waiver/FA", 30, 5), tagged(2024, 1, "Trade", 10, -5),
            tagged(2023, 1, "Draft", 100, 20)]
    mix = source_mix(rows, {(2024, 1): "AA", (2023, 1): "AA"})
    s2024 = [m for m in mix if m["season"] == 2024]
    assert sum(m["points_pct"] for m in s2024) == pytest.approx(100)
    assert {m["source"]: m["points_pct"] for m in s2024} == {"Draft": 60, "Waiver/FA": 30, "Trade": 10}
    all_draft = next(m for m in mix if m["season"] == "All" and m["source"] == "Draft")
    assert all_draft["points"] == 160 and all_draft["points_pct"] == pytest.approx(80)


def test_source_mix_fills_missing_sources_and_handles_nonpositive_vor():
    mix = source_mix([tagged(2024, 1, "Draft", 50, -3)], {(2024, 1): "AA"})
    s2024 = {m["source"]: m for m in mix if m["season"] == 2024}
    assert set(s2024) == {"Draft", "Waiver/FA", "Trade"}
    assert s2024["Trade"]["points_pct"] == 0
    assert s2024["Draft"]["vor_pct"] is None


def test_merge_end_to_end():
    def started(week, team_id, player_id, points):
        return {"season": 2024, "week": week, "team_id": team_id, "player_id": player_id,
                "name": "", "position": "WR", "points": points}

    partial = {
        "started": [started(w, 1, 10, 20) for w in range(1, 6)] + [started(w, 2, 20, 5) for w in range(1, 6)],
        "rosters": [{"season": 2024, "week": w, "team_id": t, "player_ids": [p]}
                    for w in range(1, 6) for t, p in ((1, 10), (2, 20))],
        "pickups": [{"season": 2024, "week": 1, "team_id": 2, "player_id": 20}],
        "draft": [{"season": 2024, "team_id": 1, "player_id": 10}],
        "owners": [{"season": 2024, "team_id": 1, "owner": "AA"}, {"season": 2024, "team_id": 2, "owner": "BB"}],
    }
    df = merge_acquisition_mix_partials([partial])
    got = df.set_index(["Season", "Owner", "Source"])["Points %"]
    assert got[(2024, "AA", "Draft")] == 100 and got[(2024, "BB", "Waiver/FA")] == 100


def test_merge_empty_keeps_columns():
    df = merge_acquisition_mix_partials([{"started": [], "rosters": [], "pickups": [], "draft": [], "owners": []}])
    assert df.empty and list(df.columns) == MIX_COLUMNS
