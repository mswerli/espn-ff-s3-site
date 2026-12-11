"""Trade value against inline trades and tagged VOR rows (no ESPN, no S3)."""
from league_reports.reports.trade_value import (
    GRADE_COLUMNS,
    SIDE_COLUMNS,
    lineup_gains,
    merge_trade_value_partials,
    trade_grades,
    trade_sides,
)

OWNERS = {(2024, 1): "AA", (2024, 2): "BB"}
NAMES = {10: "Wes", 11: "Ty", 20: "Ray"}


def trade(week, moves):
    return {"season": 2024, "week": week, "team_ids": [1, 2],
            "moves": [{"player_id": p, "from_team_id": f, "to_team_id": t} for p, f, t in moves]}


def tagged(week, team_id, player_id, vor, source="Trade", acquired_week=5):
    return {"season": 2024, "week": week, "team_id": team_id, "player_id": player_id,
            "vor": vor, "source": source, "acquired_week": acquired_week}


def test_one_for_one_mirrors():
    t = trade(5, [(10, 1, 2), (20, 2, 1)])
    rows = [tagged(5, 2, 10, 8), tagged(6, 2, 10, 4), tagged(5, 1, 20, 3)]
    aa, bb = trade_sides([t], rows, OWNERS, NAMES)
    assert (aa["owner"], aa["partner"], aa["received"], aa["sent"]) == ("AA", "BB", ["Ray"], ["Wes"])
    assert (aa["vor_received"], aa["vor_sent"], aa["net"]) == (3, 12, -9)
    assert (bb["vor_received"], bb["vor_sent"], bb["net"]) == (12, 3, 9)


def test_only_receiver_starts_from_trade_week():
    t = trade(5, [(10, 1, 2), (20, 2, 1)])
    rows = [tagged(3, 1, 10, 50, source="Draft", acquired_week=0),
            tagged(6, 2, 10, 4),
            tagged(7, 1, 10, 99, source="Draft", acquired_week=0)]
    _, bb = trade_sides([t], rows, OWNERS, NAMES)
    assert bb["vor_received"] == 4


def test_trade_back_splits_stints():
    first = trade(5, [(10, 1, 2), (20, 2, 1)])
    back = trade(9, [(10, 2, 1), (20, 1, 2)])
    rows = [tagged(6, 2, 10, 4), tagged(10, 1, 10, 7, acquired_week=9)]
    sides = trade_sides([first, back], rows, OWNERS, NAMES)
    assert [(s["week"], s["owner"], s["vor_received"]) for s in sides] == [
        (5, "AA", 0), (5, "BB", 4), (9, "AA", 7), (9, "BB", 0)]


def test_two_for_one_names():
    t = trade(5, [(10, 1, 2), (11, 1, 2), (20, 2, 1)])
    aa, bb = trade_sides([t], [], OWNERS, NAMES)
    assert aa["sent"] == ["Wes", "Ty"] and bb["received"] == ["Wes", "Ty"] and bb["sent"] == ["Ray"]


def test_trade_grades():
    sides = [
        {"season": 2023, "owner": "AA", "vor_received": 10, "vor_sent": 4, "net": 6},
        {"season": 2024, "owner": "AA", "vor_received": 1, "vor_sent": 3, "net": -2},
        {"season": 2024, "owner": "BB", "vor_received": 3, "vor_sent": 1, "net": 2},
    ]
    grades = trade_grades(sides)
    by_key = {(g["season"], g["owner"]): g for g in grades}
    assert by_key[("All", "AA")]["trades"] == 2 and by_key[("All", "AA")]["net"] == 4
    assert [(g["season"], g["owner"]) for g in grades] == [(2023, "AA"), (2024, "AA"), (2024, "BB"),
                                                          ("All", "AA"), ("All", "BB")]


def test_merge_end_to_end():
    def started(week, team_id, player_id, points):
        return {"season": 2024, "week": week, "team_id": team_id, "player_id": player_id,
                "name": "", "position": "WR", "points": points}

    partial = {
        "started": [started(w, 1, 10, 20) for w in range(1, 6)] + [started(w, 2, 20, 5) for w in range(1, 6)],
        "rosters": [{"season": 2024, "week": w, "team_id": t, "player_ids": [p]}
                    for w in range(1, 6) for t, p in (((1, 10), (2, 20)) if w < 4 else ((1, 20), (2, 10)))],
        "pickups": [],
        "draft": [{"season": 2024, "team_id": 1, "player_id": 10}, {"season": 2024, "team_id": 2, "player_id": 20}],
        "owners": [{"season": 2024, "team_id": 1, "owner": "AA"}, {"season": 2024, "team_id": 2, "owner": "BB"}],
        "names": [{"player_id": 10, "name": "Wes"}, {"player_id": 20, "name": "Ray"}],
    }
    sides_df, grades_df = merge_trade_value_partials([partial])
    assert list(sides_df["Week"]) == [4, 4]
    assert list(sides_df["Received"]) == ["Ray", "Wes"]
    assert sides_df["Net"].sum() == 0
    assert set(grades_df["Season"]) == {2024, "All"}


def test_merge_no_data_keeps_columns():
    sides_df, grades_df = merge_trade_value_partials([{"started": []}])
    assert sides_df.empty and list(sides_df.columns) == SIDE_COLUMNS
    assert grades_df.empty and list(grades_df.columns) == GRADE_COLUMNS


def roster(week, team_id, players):
    return {"season": 2024, "week": week, "team_id": team_id, "player_ids": [p["player_id"] for p in players],
            "players": players}


def rp(player_id, position, points, slot):
    return {"player_id": player_id, "position": position, "slot": slot, "points": points}


def test_lineup_gains_surplus_wr_for_starting_rb():
    # Team 1 sends bench WR 11 for RB 20 in week 2; team 1's backup RB 12 scores 4.
    trades = [trade(2, [(11, 1, 2), (20, 2, 1)])]
    rosters = [
        roster(1, 1, [rp(10, "WR", 15, "WR"), rp(11, "WR", 9, "BE"), rp(12, "RB", 4, "RB")]),
        roster(2, 1, [rp(10, "WR", 15, "WR"), rp(20, "RB", 18, "RB"), rp(12, "RB", 4, "BE")]),
        roster(2, 2, [rp(11, "WR", 9, "WR"), rp(21, "RB", 6, "RB")]),
        roster(3, 1, [rp(10, "WR", 15, "WR"), rp(20, "RB", 30, "RB"), rp(12, "RB", 4, "BE")]),
        roster(3, 2, [rp(11, "WR", 9, "WR"), rp(21, "RB", 6, "RB")]),
    ]
    counted = {(2024, w, t) for w in (1, 2) for t in (1, 2)}  # week 3 not counted
    gains = lineup_gains(trades, rosters, counted)
    assert gains[(2024, 2, 1)] == 18 - 4          # RB 20 replaced the backup RB; bench WR didn't matter
    assert gains[(2024, 2, 2)] == 9 - (18 - 6)    # gained a 9-point WR starter; RB 21 (6) replaced RB 20 (18)


def test_lineup_gains_old_partials_give_none():
    assert lineup_gains([trade(2, [(11, 1, 2)])], [{"season": 2024, "week": 2, "team_id": 1, "player_ids": [11]}],
                        set()) == {}
