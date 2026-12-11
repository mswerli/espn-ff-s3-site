from types import SimpleNamespace

from league_reports.reports import records_v2


def box(week):
    score = 0.0 if week >= 3 else 100.0 + week
    return [{"home_team_id": 1, "home_score": score, "away_team_id": 2, "away_score": score + 5,
             "home_lineup": [], "away_lineup": []}]


def run(monkeypatch, year, current_year):
    owners = lambda first: [{"firstName": first, "lastName": "X"}]
    league = SimpleNamespace(teams=[SimpleNamespace(team_id=1, owners=owners("A")),
                                    SimpleNamespace(team_id=2, owners=owners("B"))],
                             settings=SimpleNamespace(reg_season_count=5), current_week=3)
    fetched = []

    def fake_box_scores(league, league_id, year, week, bucket, is_closed):
        fetched.append(week)
        return box(week)

    monkeypatch.setattr(records_v2, "get_league", lambda *args: league)
    monkeypatch.setattr(records_v2, "get_box_scores", fake_box_scores)
    return records_v2.compute_records_year(1, year, "s", "e", current_year=current_year), fetched


def test_open_season_skips_current_and_later_weeks(monkeypatch):
    result, fetched = run(monkeypatch, year=2026, current_year=2026)
    assert fetched == [1, 2]
    assert result["team_game_low"]["points"] == 101.0
    assert result["team_game_low"]["week"] == 1


def test_closed_season_counts_every_week(monkeypatch):
    result, fetched = run(monkeypatch, year=2025, current_year=2026)
    assert fetched == [1, 2, 3, 4, 5]
    assert result["team_game_low"]["points"] == 0.0
