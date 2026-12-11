"""Transactions trimming and fetching against canned ESPN pages (no ESPN, no S3)."""
from types import SimpleNamespace

from league_reports.transaction_cache import fetch_transactions, get_transactions, trim_transactions


def item(kind, player_id, from_team, to_team):
    return {"type": kind, "playerId": player_id, "fromTeamId": from_team, "toTeamId": to_team,
            "fromLineupSlotId": -1, "toLineupSlotId": 20, "isKeeper": False}


def txn(tid, kind, status="EXECUTED", week=1, bid=0, date=100, team=7, items=None):
    return {"id": tid, "type": kind, "status": status, "scoringPeriodId": week, "bidAmount": bid,
            "processDate": date, "teamId": team,
            "items": items if items is not None else [item("ADD", 1, 0, team), item("DROP", 2, team, 0)]}


def fake_league(pages, current_week=3):
    calls = []

    def league_get(params):
        calls.append(params["scoringPeriodId"])
        return {"transactions": pages.get(params["scoringPeriodId"], [])}

    return SimpleNamespace(espn_request=SimpleNamespace(league_get=league_get), current_week=current_week), calls


def test_trim_keeps_waivers_and_executed_free_agents():
    raw = [
        txn("w1", "WAIVER", bid=12),
        txn("w2", "WAIVER", status="FAILED_PLAYERALREADYDROPPED", bid=30),
        txn("f1", "FREEAGENT"),
        txn("f2", "FREEAGENT", status="CANCELED"),
        txn("l1", "LINEUP"),
        txn("d1", "DRAFT"),
        txn("r1", "ROSTER", items=[item("DROP", 2, 7, 0)]),
        txn("r2", "ROSTER", status="CANCELED", items=[item("DROP", 3, 7, 0)]),
        txn("t1", "TRADE_ACCEPT"),
    ]
    rows = trim_transactions(raw)
    assert [(r["id"], r["status"], r["bid"]) for r in rows] == [
        ("w1", "EXECUTED", 12), ("w2", "FAILED_PLAYERALREADYDROPPED", 30), ("f1", "EXECUTED", 0),
        ("r1", "EXECUTED", 0)]


def test_trim_items_renamed_and_filtered():
    raw = [txn("w1", "WAIVER", items=[item("ADD", 1, 0, 7), item("LINEUP", 1, 7, 7)])]
    assert trim_transactions(raw)[0]["items"] == [
        {"type": "ADD", "player_id": 1, "from_team_id": 0, "to_team_id": 7}]


def test_trim_dedupes_and_sorts():
    raw = [txn("b", "WAIVER", week=2, date=50), txn("a", "WAIVER", week=1, date=200),
           txn("c", "WAIVER", week=1, date=100), txn("a", "WAIVER", week=1, date=200)]
    assert [r["id"] for r in trim_transactions(raw)] == ["c", "a", "b"]


def test_trim_empty():
    assert trim_transactions([]) == []


def test_fetch_calls_each_period_and_combines():
    league, calls = fake_league({0: [txn("a", "WAIVER")], 2: [txn("b", "FREEAGENT", week=2)]})
    rows = fetch_transactions(league, 2)
    assert calls == [0, 1, 2]
    assert [r["id"] for r in rows] == ["a", "b"]


def test_get_transactions_open_year_fetches_to_current_week():
    league, calls = fake_league({1: [txn("a", "WAIVER")]}, current_week=4)
    rows = get_transactions(league, 1, 2026, bucket=None, is_closed=False)
    assert calls == [0, 1, 2, 3, 4]
    assert [r["id"] for r in rows] == ["a"]
