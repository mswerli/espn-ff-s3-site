"""Waiver pickup valuation against inline transactions and VOR rows (no ESPN, no S3)."""
from league_reports.reports.draft_value import add_surplus
from league_reports.reports.waiver_value import faab_rates, pickup_values, pickups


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


def vor_row(player_id, week, vor, team_id=1, season=2024, points=10):
    return {"season": season, "week": week, "team_id": team_id, "player_id": player_id,
            "position": "WR", "points": points, "vor": vor}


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
    vor = [vor_row(1, 2, 50), vor_row(1, 3, 5), vor_row(1, 4, 7), vor_row(1, 5, 99, team_id=2)]
    (row,) = pickup_values([pickup(1, 3)], vor)
    assert (row["value"], row["started_weeks"], row["started_points"], row["position"]) == (12, 2, 20, "WR")


def test_pickup_values_readd_splits_stints():
    vor = [vor_row(1, 3, 5), vor_row(1, 4, 7), vor_row(1, 9, 20)]
    first, second = pickup_values([pickup(1, 3), pickup(1, 8)], vor)
    assert first["value"] == 12 and second["value"] == 20


def test_pickup_values_never_started():
    (row,) = pickup_values([pickup(1, 3)], [])
    assert (row["value"], row["started_weeks"], row["position"]) == (0, 0, "")


def test_faab_rates_paid_only_and_zero_when_none():
    rows = [{**pickup(1, 3, bid=10), "value": 30}, {**pickup(2, 3, bid=0), "value": 50},
            {**pickup(3, 3, bid=0, season=2019), "value": 8}]
    assert faab_rates(rows) == {2024: 3.0, 2019: 0.0}


def test_free_pickup_surplus_is_its_vor():
    rows = [{**pickup(1, 3, bid=10), "value": 30}, {**pickup(2, 3, bid=0), "value": 50}]
    paid, free = add_surplus(rows, faab_rates(rows))
    assert paid["surplus"] == 0
    assert free["surplus"] == 50
