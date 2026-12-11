from league_reports.acquisitions import drops
from league_reports.reports.drop_value import add_drop_totals, drop_values, started_by


def started(week, team_id, vor, player_id=10, season=2024):
    return {"season": season, "week": week, "team_id": team_id, "player_id": player_id, "vor": vor}


def drop(week, team_id=1, player_id=10, season=2024):
    return {"season": season, "week": week, "team_id": team_id, "player_id": player_id, "player": "P"}


def vor_let_go(drop_rows, tagged):
    return [sum(r["vor"] for r in d["weeks"]) for d in drop_values(drop_rows, tagged)]


def test_counts_other_teams_starts_from_drop_week():
    tagged = [started(3, 1, 9.0), started(4, 2, 5.0), started(6, 3, 7.0), started(5, 2, 1.0, season=2025)]
    assert vor_let_go([drop(4)], tagged) == [12.0]


def test_dropping_teams_own_later_starts_excluded():
    tagged = [started(5, 2, 4.0), started(8, 1, 20.0)]
    assert vor_let_go([drop(4)], tagged) == [4.0]


def test_second_drop_ends_first_window():
    tagged = [started(5, 2, 4.0), started(10, 3, 6.0)]
    assert vor_let_go([drop(4), drop(9)], tagged) == [4.0, 6.0]


def test_duplicate_same_week_drop_credits_the_later_one():
    tagged = [started(5, 2, 4.0)]
    assert vor_let_go([drop(4), drop(4)], tagged) == [0, 4.0]


def test_add_drop_totals_net_and_one_sided_owners():
    row = lambda owner, vor: {"season": 2024, "owner": owner, "vor": vor}
    totals = add_drop_totals([row("MS", 20.0), row("MS", 5.0), row("CC", 3.0)], [row("MS", 8.5), row("DK", 4.0)])
    assert [(t["owner"], t["adds"], t["drops"], t["net"]) for t in totals] == [
        ("CC", 1, 0, 3.0), ("DK", 0, 1, -4.0), ("MS", 2, 1, 16.5)]


def test_started_by_orders_by_vor():
    owners = {(2024, 2): "CC", (2024, 3): "DK"}
    assert started_by([started(5, 2, 1.0), started(6, 3, 4.0)], owners) == "DK, CC"


def test_drops_reads_executed_drop_items_only():
    def t(kind, status, items):
        return {"type": kind, "status": status, "week": 3, "items": items}
    add = {"type": "ADD", "player_id": 1, "from_team_id": 0, "to_team_id": 7}
    dropped = lambda pid: {"type": "DROP", "player_id": pid, "from_team_id": 7, "to_team_id": 0}
    transactions = [t("WAIVER", "EXECUTED", [add, dropped(2)]), t("ROSTER", "EXECUTED", [dropped(3)]),
                    t("WAIVER", "FAILED_INVALIDPLAYERSOURCE", [add, dropped(4)]), t("DRAFT", "EXECUTED", [dropped(5)])]
    assert [(d["player_id"], d["team_id"], d["week"]) for d in drops(transactions, 2024, {})] == [(2, 7, 3), (3, 7, 3)]


def test_next_holders_drop_ends_window():
    tagged = [started(5, 2, 4.0), started(8, 3, 6.0)]
    assert vor_let_go([drop(4, team_id=1), drop(7, team_id=2)], tagged) == [4.0, 6.0]
