"""Auction draft valuation against inline picks and VOR rows (no ESPN, no S3)."""
import pytest

from league_reports.season_rows import counted_team_weeks
from league_reports.reports.draft_value import (
    CURVE_COLUMNS,
    FIT_COLUMNS,
    POSITION_PRICE_COLUMNS,
    merge_position_price_partials,
    position_prices,
    bid_tier,
    merge_draft_price_partials,
    price_curve,
    GRADE_COLUMNS,
    PICK_COLUMNS,
    merge_draft_value_partials,
    add_signal,
    add_surplus,
    auction_picks,
    manager_grades,
    pick_values,
    season_fits,
    ols_fits,
    surplus_sds,
)


def pick(player_id, bid, team_id=1, owner="AA", season=2024):
    return {"season": season, "team_id": team_id, "owner": owner,
            "player_id": player_id, "player": f"P{player_id}", "bid": bid}


def vor_row(player_id, vor, team_id=1, season=2024, week=1, points=10, position="RB", source="Draft"):
    return {"season": season, "week": week, "team_id": team_id, "player_id": player_id,
            "position": position, "points": points, "vor": vor, "source": source}


def matchup(week, home, away=None, tier="NONE"):
    m = {"matchupPeriodId": week, "playoffTierType": tier, "home": {"teamId": home}}
    if away is not None:
        m["away"] = {"teamId": away}
    return m


def test_counted_team_weeks_drops_consolation():
    schedule = [
        matchup(1, 1, 2),
        matchup(15, 1, 2, "WINNERS_BRACKET"),
        matchup(15, 3, 4, "LOSERS_CONSOLATION_LADDER"),
        matchup(15, 5, 6, "WINNERS_CONSOLATION_LADDER"),
        matchup(16, 7),
    ]
    assert counted_team_weeks(schedule) == {1: {1, 2}, 15: {1, 2}, 16: {7}}


def test_auction_picks_drops_unbid():
    assert auction_picks([pick(1, 10), pick(2, 0), pick(3, None)]) == [pick(1, 10)]
    assert auction_picks([]) == []


def test_pick_values_only_drafting_team_and_season():
    rows = [
        vor_row(1, 5, week=1), vor_row(1, 3, week=2),
        vor_row(1, 100, team_id=2, week=3),
        vor_row(1, 100, season=2023),
    ]
    p1, p2 = pick_values([pick(1, 10), pick(2, 5)], rows)
    assert (p1["value"], p1["started_weeks"], p1["started_points"], p1["position"]) == (8, 2, 20, "RB")
    assert (p2["value"], p2["started_weeks"], p2["position"]) == (0, 0, "")


def test_pick_values_stops_at_next_acquisition():
    rows = [vor_row(1, 5, week=1), vor_row(1, 40, week=6, source="Waiver/FA")]
    (p1,) = pick_values([pick(1, 10)], rows)
    assert (p1["value"], p1["started_weeks"]) == (5, 1)


def test_season_fits_exact_line():
    rows = [{**pick(i, bid), "value": value} for i, (bid, value) in enumerate([(1, 5), (11, 15), (21, 25)])]
    a, b = season_fits(rows)[2024]
    assert (a, b) == (pytest.approx(4), pytest.approx(1))


def test_season_fits_unpriceable_season_raises():
    with pytest.raises(ValueError):
        season_fits([{**pick(1, 10), "value": 5}])
    with pytest.raises(ValueError):
        season_fits([{**pick(1, 10), "value": 5}, {**pick(2, 10), "value": 9}])


def test_add_surplus_with_fits_nets_to_zero():
    rows = [{**pick(i, bid), "value": value} for i, (bid, value) in enumerate([(1, 10), (10, 5), (40, 50)])]
    out = add_surplus(rows, season_fits(rows))
    assert sum(r["surplus"] for r in out) == pytest.approx(0)
    assert out[0]["expected"] > 1  # intercept applied to a $1 pick


def test_ols_fits_flat_group():
    rows = [{**pick(1, 0), "value": 4}, {**pick(2, 0), "value": 8}]
    assert ols_fits(rows, lambda r: r["season"], flat_ok=True) == {2024: (6, 0.0)}
    with pytest.raises(ValueError):
        ols_fits(rows, lambda r: r["season"])


def test_add_surplus_floors_dollar_for_vor_per_dollar():
    (row,) = add_surplus([{**pick(1, 0), "value": 10}], {2024: (0.0, 1.0)})
    assert (row["expected"], row["surplus"], row["vor_per_dollar"]) == (0, 10, 10)


def test_manager_grades_per_season_and_all():
    rows = [
        {**pick(1, 10, owner="AA", season=2023), "value": 5, "expected": 2, "surplus": 3},
        {**pick(2, 20, owner="AA", season=2024), "value": 1, "expected": 4, "surplus": -3},
        {**pick(3, 5, owner="BB", season=2024), "value": 9, "expected": 1, "surplus": 8},
    ]
    grades = manager_grades(rows)
    by_key = {(g["season"], g["owner"]): g for g in grades}
    assert by_key[("All", "AA")]["picks"] == 2 and by_key[("All", "AA")]["spent"] == 30
    assert by_key[("All", "AA")]["surplus"] == 0
    assert by_key[(2024, "BB")]["surplus"] == 8
    assert [g["surplus"] for g in grades] == sorted((g["surplus"] for g in grades), reverse=True)


def test_surplus_sds_per_season_and_all():
    rows = [{"season": 2023, "surplus": 1}, {"season": 2023, "surplus": 3}, {"season": 2024, "surplus": 5}]
    sds = surplus_sds(rows)
    assert sds[2023] == pytest.approx(2 ** 0.5)
    assert sds[2024] is None
    assert sds["All"] == pytest.approx(2.0)


def grade(surplus, picks=4, season=2024):
    return {"season": season, "owner": "AA", "picks": picks, "surplus": surplus}


def test_add_signal_flags_at_two_se():
    # SD 5, n 4 -> SE 10, bar 20
    out = add_signal([grade(20), grade(-20), grade(19.9), grade(5, season=2023)], {2024: 5.0, 2023: None})
    assert [g["signal"] for g in out] == ["Positive", "Negative", "Noise", "Noise"]
    assert out[0]["avg_surplus"] == 5


def started(season, week, player_id, points, team_id=1, position="RB"):
    return {"season": season, "week": week, "team_id": team_id, "player_id": player_id,
            "name": f"P{player_id}", "position": position, "points": points}


def draft_entry(player_id, bid, team_id=1, season=2021):
    return {"season": season, "team_id": team_id, "player_id": player_id, "player": f"P{player_id}", "bid": bid}


def test_merge_values_only_auction_years():
    snake_year = {"started": [started(2020, w, 9, 10) for w in range(1, 5)],
                  "draft": [draft_entry(9, 0, season=2020)], "owners": []}
    auction_year = {
        "started": [started(2021, 1, 1, 30), started(2021, 1, 2, 5, team_id=2), started(2021, 1, 3, 40)],
        "draft": [draft_entry(1, 40), draft_entry(2, 10, team_id=2), draft_entry(3, 20)],
        "owners": [{"season": 2021, "team_id": 1, "owner": "AA"}, {"season": 2021, "team_id": 2, "owner": "BB"}],
    }
    picks_df, grades_df = merge_draft_value_partials([snake_year, auction_year])
    assert set(picks_df["Season"]) == {2021}
    assert list(picks_df["Player"]) == ["P3", "P1", "P2"]
    assert list(picks_df["Owner"]) == ["AA", "AA", "BB"]
    assert {"VOR per Start", "Projected VOR per Start"} <= set(picks_df.columns)
    assert picks_df["Surplus"].sum() == pytest.approx(0)
    assert set(grades_df["Season"]) == {2021, "All"}
    assert list(grades_df.columns) == GRADE_COLUMNS and set(grades_df["Signal"]) <= {"Positive", "Negative", "Noise"}


def test_merge_empty_draft_keeps_columns():
    picks_df, grades_df = merge_draft_value_partials([{"started": [], "draft": []}])
    assert picks_df.empty and list(picks_df.columns) == PICK_COLUMNS
    assert grades_df.empty and list(grades_df.columns) == GRADE_COLUMNS


def test_bid_tier_boundaries():
    assert [bid_tier(b) for b in (1, 2, 5, 6, 15, 16, 30, 31)] == [
        "$1", "$2-5", "$2-5", "$6-15", "$6-15", "$16-30", "$16-30", "$31+"]


def priced(season, bid, value, surplus, weeks=10, position="TE"):
    return {"season": season, "bid": bid, "value": value, "surplus": surplus,
            "started_weeks": weeks, "position": position}


def test_price_curve_cell_stats():
    rows = [priced(2021, 20, 0, -10, weeks=3), priced(2021, 25, 10, -2),
            priced(2022, 18, 30, 6), priced(2022, 22, 40, 8, weeks=7),
            priced(2023, 1, 5, 1, position="K")]
    k, te = price_curve(rows)
    assert (te["position"], te["tier"], te["picks"]) == ("TE", "$16-30", 4)
    assert (te["mean"], te["median"], te["p25"], te["p75"]) == (20, 20, 7.5, 32.5)
    assert (te["no_value_rate"], te["short_rate"]) == (0.25, 0.5)
    assert te["mean_residual"] == pytest.approx(0.5)
    assert (te["seasons_pos"], te["seasons_neg"]) == (1, 1)
    assert (k["residual_se"], k["p25"], k["p75"]) == (None, 5, 5)


def test_merge_price_curve_excludes_open_season_from_curve_only():
    def year(season):
        return {"started": [started(season, 1, i, pts) for i, pts in ((1, 30), (2, 5), (3, 40))],
                "draft": [draft_entry(1, 40, season=season), draft_entry(2, 10, season=season),
                          draft_entry(3, 20, season=season)]}
    curve_df, fits_df = merge_draft_price_partials([year(2021), year(2022)], closed_before=2022)
    assert list(fits_df["Season"]) == [2021, 2022]
    assert curve_df["Picks"].sum() == 3
    assert list(curve_df.columns) == CURVE_COLUMNS


def test_merge_price_curve_empty_keeps_columns():
    curve_df, fits_df = merge_draft_price_partials([{"started": [], "draft": []}])
    assert curve_df.empty and list(curve_df.columns) == CURVE_COLUMNS
    assert fits_df.empty and list(fits_df.columns) == FIT_COLUMNS


def test_position_prices_fit_baseline_and_flat_group():
    rows = [priced(2021, 1, 10, 0, position="QB"), priced(2021, 3, 14, 0, position="QB"),
            priced(2021, 5, 4, 0, position="RB"), priced(2021, 5, 8, 0, position="RB"),
            priced(2021, 2, 0, 0, position="")]
    levels = {(2021, 1, "QB"): 16, (2021, 2, "QB"): 18, (2022, 1, "QB"): 99}
    qb, rb, everyone = position_prices(rows, levels, {2021})
    assert (qb["position"], qb["picks"], qb["baseline"]) == ("QB", 2, 17)
    assert (qb["at_one"], qb["per_dollar"]) == pytest.approx((10, 2))
    assert (rb["baseline"], rb["at_one"], rb["per_dollar"]) == (None, 6, 0)
    a, b = ols_fits(rows, lambda r: "All")["All"]
    assert (everyone["position"], everyone["picks"], everyone["baseline"]) == ("All", 5, None)
    assert everyone["at_one"] == pytest.approx(a + b)


def test_merge_position_prices_closed_seasons_only():
    def year(season):
        return {"started": [started(season, w, i, pts) for w in (1, 2) for i, pts in ((1, 30), (2, 5), (3, 40))],
                "draft": [draft_entry(1, 40, season=season), draft_entry(2, 10, season=season),
                          draft_entry(3, 20, season=season)]}
    df = merge_position_price_partials([year(2021), year(2022)], closed_before=2022)
    assert list(df.columns) == POSITION_PRICE_COLUMNS
    assert list(df["Position"]) == ["RB", "All"]
    assert list(df["Picks"]) == [3, 3]


def test_merge_position_prices_empty_keeps_columns():
    df = merge_position_price_partials([{"started": [], "draft": []}], closed_before=2022)
    assert df.empty and list(df.columns) == POSITION_PRICE_COLUMNS
