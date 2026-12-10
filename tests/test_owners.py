"""Owner labels from owner_map.json (no ESPN, no S3)."""
from types import SimpleNamespace

from league_reports.owners import espn_initials, merge_season, owner_label, relabel_rows, unmapped_teams
from league_reports.reports import history

MAP = {"seasons": {"2015": {"12": "WM"}, "2016": {"12": "CR"}, "2023": {"9": "CC"}}}


def members(*names):
    return [{"firstName": f, "lastName": l} for f, l in names]


def test_espn_initials_uppercases_first_owner():
    assert espn_initials(members(("ann", "cole"))) == "AC"
    assert espn_initials(members(("Mo", "Diaz"), ("Cy", "Cruz"))) == "MD"
    assert espn_initials([]) == "??"


def test_map_wins_over_espn_order():
    assert owner_label(MAP, 2023, 9, espn_initials(members(("Mo", "Diaz"), ("Cy", "Cruz")))) == "CC"


def test_unmapped_falls_back_uppercased():
    assert owner_label(MAP, 2024, 9, "ac") == "AC"
    assert owner_label(MAP, 2024, 9, None) == "??"


def test_flat_map_falls_back():
    assert owner_label({"9": "Old Name"}, 2023, 9, "cc") == "CC"


def test_unmapped_teams():
    assert unmapped_teams(MAP, 2023, [9, 3, 1]) == [1, 3]


def test_relabel_rows_sets_id_and_name():
    rows = [{"Year": 2015, "Owner ID": 12, "Owner Name": None}, {"Year": 2016, "Owner ID": 12, "Owner Name": None}]
    assert [(r["Owner ID"], r["Owner Name"]) for r in relabel_rows(rows, MAP)] == [("WM", "WM"), ("CR", "CR")]


def test_merge_season_keeps_hand_edits():
    owner_map = {"seasons": {"2023": {"9": "CC"}}}
    added = merge_season(owner_map, 2023, {9: "MD", 3: "DK"})
    assert added == [3]
    assert owner_map["seasons"]["2023"] == {"9": "CC", "3": "DK"}


def fake_league(owners):
    teams = [SimpleNamespace(team_id=12, owners=members(owners), wins=5, losses=8, points_for=1.0,
                             points_against=2.0, final_standing=10)]
    return SimpleNamespace(teams=teams, settings=SimpleNamespace(reg_season_count=13),
                           standings_weekly=lambda week: teams)


def test_history_splits_takeover_into_two_owners(monkeypatch):
    by_year = {2015: fake_league(("Wes", "Moon")), 2016: fake_league(("Cal", "Reed"))}
    monkeypatch.setattr(history, "get_league", lambda league_id, year, swid, espn_s2: by_year[year])
    df = history.build_history(1, [2015, 2016], MAP, "s", "e")
    assert list(df["Owner ID"]) == ["WM", "CR"]
