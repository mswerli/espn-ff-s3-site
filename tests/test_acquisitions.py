"""Trade detection and source tagging against inline rosters (no ESPN, no S3)."""
from league_reports.acquisitions import acquisition_events, detect_trades, tag_sources
from league_reports.season_rows import roster_snapshots


def snap(week, team_id, player_ids, season=2024):
    return {"season": season, "week": week, "team_id": team_id, "player_ids": player_ids}


def pickup(player_id, team_id, week, season=2024):
    return {"season": season, "week": week, "team_id": team_id, "player_id": player_id}


def started(week, team_id, player_id, season=2024):
    return {"season": season, "week": week, "team_id": team_id, "player_id": player_id, "points": 10}


def test_roster_snapshots_include_bench_and_both_sides():
    def lp(player_id, slot, position="QB", points=5.0):
        return {"player_id": player_id, "slot_position": slot, "position": position, "points": points}
    box = {"home_team_id": 1, "away_team_id": 2,
           "home_lineup": [lp(11, "QB"), lp(12, "BE", "RB", 3.0)],
           "away_lineup": [lp(21, "IR")]}
    home, away = roster_snapshots(2024, {3: [box]})
    assert ({k: home[k] for k in snap(3, 1, [])}, {k: away[k] for k in snap(3, 2, [])}) == (
        snap(3, 1, [11, 12]), snap(3, 2, [21]))
    assert home["players"][1] == {"player_id": 12, "position": "RB", "slot": "BE", "points": 3.0}


def test_direct_move_is_trade():
    trades = detect_trades([snap(1, 1, [10]), snap(1, 2, [20]), snap(2, 1, [20]), snap(2, 2, [10])], [])
    assert len(trades) == 1
    assert trades[0]["week"] == 2 and trades[0]["team_ids"] == [1, 2]
    assert sorted((m["player_id"], m["from_team_id"], m["to_team_id"]) for m in trades[0]["moves"]) == [
        (10, 1, 2), (20, 2, 1)]


def test_drop_then_pickup_is_not_trade():
    rosters = [snap(1, 1, [10]), snap(1, 2, []), snap(2, 1, []), snap(3, 2, [10])]
    assert detect_trades(rosters, [pickup(10, 2, 3)]) == []


def test_gap_week_still_detects_move():
    rosters = [snap(14, 1, [10]), snap(16, 2, [10])]
    (trade,) = detect_trades(rosters, [])
    assert trade["week"] == 16 and trade["moves"][0]["from_team_id"] == 1


def test_two_for_one_grouped():
    rosters = [snap(1, 1, [10, 11]), snap(1, 2, [20]), snap(2, 1, [20]), snap(2, 2, [10, 11])]
    (trade,) = detect_trades(rosters, [])
    assert len(trade["moves"]) == 3


def test_preseason_trade_detected_from_draft():
    draft = [{"season": 2024, "team_id": 1, "player_id": 10}, {"season": 2024, "team_id": 2, "player_id": 20}]
    (trade,) = detect_trades([snap(1, 1, [20]), snap(1, 2, [10])], [], draft)
    assert trade["week"] == 1 and len(trade["moves"]) == 2


def test_preseason_drop_and_pickup_is_not_trade():
    draft = [{"season": 2024, "team_id": 1, "player_id": 10}]
    assert detect_trades([snap(1, 1, []), snap(1, 2, [10])], [pickup(10, 2, 0)], draft) == []


def test_no_moves():
    assert detect_trades([snap(1, 1, [10]), snap(2, 1, [10])], []) == []


def test_sources_follow_latest_acquisition():
    draft = [{"season": 2024, "team_id": 1, "player_id": 10}]
    trades = [{"season": 2024, "week": 5, "team_ids": [1, 2],
               "moves": [{"player_id": 10, "from_team_id": 1, "to_team_id": 2}]},
              {"season": 2024, "week": 9, "team_ids": [1, 2],
               "moves": [{"player_id": 10, "from_team_id": 2, "to_team_id": 1}]}]
    events = acquisition_events(draft, [pickup(30, 1, 3)], trades)
    rows = [started(1, 1, 10), started(6, 2, 10), started(9, 1, 10), started(4, 1, 30)]
    assert [r["source"] for r in tag_sources(rows, events)] == ["Draft", "Trade", "Trade", "Waiver/FA"]


def test_no_event_is_other():
    row = tag_sources([started(1, 1, 99)], [])[0]
    assert row["source"] == "Other" and row["acquired_week"] is None


def test_acquired_week_from_matching_event():
    events = acquisition_events([{"season": 2024, "team_id": 1, "player_id": 10}], [pickup(10, 1, 6)], [])
    weeks = [r["acquired_week"] for r in tag_sources([started(3, 1, 10), started(7, 1, 10)], events)]
    assert weeks == [0, 6]
