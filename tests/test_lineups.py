"""Best-lineup helper (no ESPN, no S3)."""
from collections import Counter

from league_reports.lineups import lineup_slots, optimal_points, slot_eligibility


def player(position, points, slot="BE"):
    return {"player_id": f"{position}{points}", "position": position, "slot": slot, "points": points}


def test_slot_eligibility():
    assert slot_eligibility("RB/WR/TE") == {"RB", "WR", "TE"}
    assert slot_eligibility("D/ST") == {"D/ST"}
    assert slot_eligibility("OP") == {"QB", "RB", "WR", "TE"}
    assert slot_eligibility("QB") == {"QB"}


def test_lineup_slots_skip_bench_and_ir():
    players = [player("RB", 1, "RB"), player("WR", 2, "RB/WR/TE"), player("WR", 3, "BE"), player("TE", 4, "IR")]
    assert lineup_slots(players) == Counter({"RB": 1, "RB/WR/TE": 1})


def test_optimal_points_fills_dedicated_slots_before_flex():
    players = [player("RB", 20), player("RB", 15), player("WR", 12), player("WR", 3)]
    slots = Counter({"RB": 1, "WR": 1, "RB/WR/TE": 1})
    assert optimal_points(players, slots) == 20 + 12 + 15


def test_optimal_points_empty_roster():
    assert optimal_points([], Counter({"QB": 1})) == 0
