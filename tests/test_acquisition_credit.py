"""Each started week is credited to exactly one acquisition (no ESPN, no S3)."""
import pytest

from league_reports.acquisitions import prepare_acquisitions
from league_reports.reports.draft_value import pick_values
from league_reports.reports.waiver_value import pickup_values


def started(week, player_id, points, team_id=1, season=2024, position="RB"):
    return {"season": season, "week": week, "team_id": team_id, "player_id": player_id,
            "name": f"P{player_id}", "position": position, "points": points}


def test_drafted_dropped_readded_counts_each_week_once():
    partial = {
        "started": [started(w, 1, 20) for w in range(1, 5)] + [started(w, 2, 5) for w in range(1, 5)],
        "draft": [{"season": 2024, "team_id": 1, "player_id": 1, "player": "P1", "bid": 30},
                  {"season": 2024, "team_id": 1, "player_id": 2, "player": "P2", "bid": 1}],
        "pickups": [{"season": 2024, "week": 3, "team_id": 1, "player_id": 1, "player": "P1",
                     "type": "Waiver", "bid": 4}],
    }
    _, tagged, _, _ = prepare_acquisitions([partial])
    drafted = pick_values(partial["draft"], tagged)
    (picked,) = pickup_values(partial["pickups"], tagged)

    assert drafted[0]["started_weeks"] == 2 and picked["started_weeks"] == 2
    credited = sum(r["value"] for r in drafted) + picked["value"]
    assert credited == pytest.approx(sum(r["vor"] for r in tagged))
