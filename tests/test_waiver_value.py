"""Waiver pickup valuation against inline transactions and VOR rows (no ESPN, no S3)."""
from league_reports.acquisitions import pickups
from league_reports.reports.draft_value import add_surplus, no_intercept
import pytest

from league_reports.reports.waiver_value import (
    GRADE_COLUMNS,
    PICKUP_COLUMNS,
    faab_rates,
    merge_waiver_value_partials,
    pickup_values,
)


def add(player_id, team_id):
    return {"type": "ADD", "player_id": player_id, "from_team_id": 0, "to_team_id": team_id}


def drop(player_id, team_id):
    return {"type": "DROP", "player_id": player_id, "from_team_id": team_id, "to_team_id": 0}


def txn(kind, items, week=3, bid=0, status="EXECUTED"):
    return {"id": f"{kind}{week}{bid}", "type": kind, "status": status, "team_id": items[0]["to_team_id"],
            "week": week, "bid": bid, "date": 1, "items": items}


def pickup(player_id, week, team_id=1, bid=0, season=2024):
    return {"season": season, "week": week, "team_id": team_id, "owner": "AA", "player_id": player_id,
            "player": f"P{player_id}", "type": "Waiver", "bid": bid}


def vor_row(player_id, week, vor, team_id=1, season=2024, points=10, source="Waiver/FA", acquired_week=3):
    return {"season": season, "week": week, "team_id": team_id, "player_id": player_id,
            "position": "WR", "points": points, "vor": vor, "source": source, "acquired_week": acquired_week}


def test_pickups_only_executed_adds():
    transactions = [
        txn("WAIVER", [add(1, 7), drop(2, 7)], bid=12),
        txn("FREEAGENT", [add(3, 8)]),
        txn("WAIVER", [add(4, 7)], bid=30, status="FAILED_PLAYERALREADYDROPPED"),
    ]
    rows = pickups(transactions, 2024, owners={7: "AA", 8: "BB"}, names={1: "Pat", 3: "Sam"})
    assert [(r["player"], r["owner"], r["type"], r["bid"]) for r in rows] == [
        ("Pat", "AA", "Waiver", 12), ("Sam", "BB", "Free Agent", 0)]


def test_pickup_values_counts_claiming_team_from_add_week():
    vor = [vor_row(1, 2, 50, source="Draft", acquired_week=0), vor_row(1, 3, 5), vor_row(1, 4, 7),
           vor_row(1, 5, 99, team_id=2)]
    (row,) = pickup_values([pickup(1, 3)], vor)
    assert (row["value"], row["started_weeks"], row["started_points"], row["position"]) == (12, 2, 20, "WR")


def test_pickup_values_readd_splits_stints():
    vor = [vor_row(1, 3, 5), vor_row(1, 4, 7), vor_row(1, 9, 20, acquired_week=8)]
    first, second = pickup_values([pickup(1, 3), pickup(1, 8)], vor)
    assert first["value"] == 12 and second["value"] == 20


def test_pickup_values_trade_back_credited_to_trade():
    vor = [vor_row(1, 3, 5), vor_row(1, 9, 20, source="Trade", acquired_week=8)]
    (row,) = pickup_values([pickup(1, 3)], vor)
    assert row["value"] == 5


def test_pickup_values_duplicate_same_week_counted_once():
    first, dup = pickup_values([pickup(1, 3), pickup(1, 3)], [vor_row(1, 3, 5)])
    assert (first["value"], dup["value"]) == (5, 0)


def test_pickup_values_never_started():
    (row,) = pickup_values([pickup(1, 3)], [])
    assert (row["value"], row["started_weeks"], row["position"]) == (0, 0, "")


def test_faab_rates_paid_only_and_zero_when_none():
    rows = [{**pickup(1, 3, bid=10), "value": 30}, {**pickup(2, 3, bid=0), "value": 50},
            {**pickup(3, 3, bid=0, season=2019), "value": 8}]
    assert faab_rates(rows) == {2024: 3.0, 2019: 0.0}


def test_free_pickup_surplus_is_its_vor():
    rows = [{**pickup(1, 3, bid=10), "value": 30}, {**pickup(2, 3, bid=0), "value": 50}]
    paid, free = add_surplus(rows, no_intercept(faab_rates(rows)))
    assert paid["surplus"] == 0
    assert free["surplus"] == 50


def started(season, week, player_id, points, team_id=1, position="WR"):
    return {"season": season, "week": week, "team_id": team_id, "player_id": player_id,
            "name": f"P{player_id}", "position": position, "points": points}


def acq_pickup(player_id, week, team_id=1, bid=0, season=2024):
    return {k: v for k, v in pickup(player_id, week, team_id, bid, season).items() if k != "owner"}


def test_merge_end_to_end():
    prior = {"started": [started(2023, w, 9, 10) for w in range(1, 5)], "pickups": []}
    season = {
        "started": [started(2024, 3, 1, 30), started(2024, 3, 2, 4, team_id=2)],
        "pickups": [acq_pickup(1, 3, bid=10), acq_pickup(2, 3, team_id=2, bid=0)],
        "owners": [{"season": 2024, "team_id": 1, "owner": "AA"}, {"season": 2024, "team_id": 2, "owner": "BB"}],
    }
    pickups_df, grades_df = merge_waiver_value_partials([prior, season])
    assert list(pickups_df["Player"]) == ["P1", "P2"]
    assert list(pickups_df["VOR"]) == [20, -6]
    assert list(pickups_df["Surplus"]) == pytest.approx([0, -6])
    assert list(pickups_df["Owner"]) == ["AA", "BB"]
    assert {"VOR per Start", "Projected VOR per Start"} <= set(pickups_df.columns)
    assert list(grades_df.columns) == GRADE_COLUMNS and "Avg Surplus" in GRADE_COLUMNS
    assert set(grades_df["Season"]) == {2024, "All"}


def test_merge_no_pickups_keeps_columns():
    pickups_df, grades_df = merge_waiver_value_partials([{"started": [], "pickups": []}])
    assert pickups_df.empty and list(pickups_df.columns) == PICKUP_COLUMNS
    assert grades_df.empty and list(grades_df.columns) == GRADE_COLUMNS
