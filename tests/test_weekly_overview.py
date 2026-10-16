"""weekly_summary.json's shape (league_reports.reports.weekly_overview),
against a hand-built three-week season - no ESPN, no S3."""
import pandas as pd

from league_reports.reports.weekly_overview import build_weekly_overview, season_week_count
from league_reports.reports.weekly_summary_v2 import assign_weekly_awards, build_survivor_results_v2

AWARDS = {"top_score": "Top Score", "bottom_score": "Bottom Score", "least_efficient": "Least Efficient"}
RULES = {
    "1": {"type": "highest_total_points"},
    "2": {"type": "top_slot", "slots": {"WR": 1}},
    "3": {"type": "biggest_blowout"},
    "4": {"type": "top_player_overall"},
}


def row(week, owner, points, efficiency, award=""):
    return {
        "Week": week, "Team Name": f"Team {owner}", "Owner": owner, "Actual Points": points,
        "Optimal Points": points, "Efficiency %": efficiency, "Award": award,
    }


def winner(week, owner, text, points):
    return {"week": week, "payout_text": text, "team": f"Team {owner}", "owner": owner, "points": points, "players": ["P1"]}


# AA out week 1, BB out week 2, DD lowest so far in week 3.
ROWS = [
    row(1, "AA", 80.0, 90.0, "Bottom Score"), row(1, "BB", 120.0, 95.0, "Top Score"),
    row(1, "CC", 100.0, 70.0, "Least Efficient"), row(1, "DD", 110.0, 99.0),
    row(2, "AA", 130.0, 92.0, "Top Score"), row(2, "BB", 85.0, 88.0, "Bottom Score"),
    row(2, "CC", 90.0, 91.0), row(2, "DD", 95.0, 60.0, "Least Efficient"),
    row(3, "AA", 40.0, 100.0, "Top Score"), row(3, "BB", 0.0, 0.0, "Bottom Score"),
    row(3, "CC", 22.0, 100.0), row(3, "DD", 10.0, 100.0),
]
WINNERS = [winner(1, "BB", "Highest Scoring Team", 120.0), winner(2, "AA", "Top 1×WR Score", 31.5)]


def build(rows=ROWS, winners=WINNERS, provisional=None, rules=RULES, current_week=3, total_weeks=4):
    df = pd.DataFrame(rows)
    return build_weekly_overview(
        efficiency_df=df,
        survivor_result=build_survivor_results_v2(df, last_elimination_week=12),
        winners=winners,
        provisional_winner=provisional,
        rules=rules,
        awards=AWARDS,
        current_week=current_week,
        total_weeks=total_weeks,
        year=2026,
        last_elimination_week=12,
        generated_at="2026-10-09T06:00:36Z",
    )


def test_one_row_per_week_with_status():
    overview = build()
    assert [(w["week"], w["status"]) for w in overview["weeks"]] == [
        (1, "final"), (2, "final"), (3, "in_progress"), (4, "upcoming"),
    ]
    assert overview["current_week"] == 3
    assert overview["generated_at"] == "2026-10-09T06:00:36Z"
    assert overview["awards"] == [
        {"key": "top_score", "name": "Top Score"},
        {"key": "bottom_score", "name": "Bottom Score"},
        {"key": "least_efficient", "name": "Least Efficient"},
    ]


def test_final_week_row():
    week = build()["weeks"][0]
    assert week["payout"] == {
        "text": "Highest Scoring Team", "owner": "BB", "team": "Team BB", "points": 120.0, "players": ["P1"],
    }
    assert week["survivor_eliminated"] == "AA"
    assert week["awards"]["top_score"] == {"owner": "BB", "team": "Team BB", "points": 120.0, "efficiency": 95.0}
    assert week["awards"]["bottom_score"]["owner"] == "AA"
    assert week["awards"]["least_efficient"]["owner"] == "CC"


def test_in_progress_week_is_provisional():
    overview = build(provisional=winner(3, "AA", "Biggest Blow Out", 18.0))
    week = overview["weeks"][2]
    assert week["payout"]["owner"] == "AA"
    assert week["awards"]["top_score"]["owner"] == "AA"
    # DD (10.0), not BB (0.0): BB already went out in week 2.
    assert week["survivor_eliminated"] == "DD"
    # ...but nobody is out of the pool until the week is over.
    assert overview["survivor"]["eliminated"] == {"AA": 1, "BB": 2}
    assert overview["survivor"]["remaining"] == ["CC", "DD"]
    assert overview["survivor"]["at_risk"] == {"owner": "DD", "week": 3}


def test_in_progress_week_without_a_leader_still_says_what_it_pays():
    assert build()["weeks"][2]["payout"] == {"text": "Biggest Blow Out"}


def test_upcoming_week_shows_only_the_payout_rule():
    week = build()["weeks"][3]
    assert week == {
        "week": 4, "status": "upcoming", "payout": {"text": "Top Individual Player Score"},
        "survivor_eliminated": None, "awards": {},
    }


def test_current_week_nobody_has_scored_in_is_upcoming():
    rows = ROWS[:8] + [row(3, owner, 0.0, 0.0, award) for owner, award in
                       [("AA", "Top Score"), ("BB", "Bottom Score"), ("CC", ""), ("DD", "")]]
    overview = build(rows=rows, provisional=winner(3, "AA", "Biggest Blow Out", 0.0))
    week = overview["weeks"][2]
    assert week["status"] == "upcoming"
    assert week["payout"] == {"text": "Biggest Blow Out"}
    assert week["survivor_eliminated"] is None
    assert week["awards"] == {}
    assert overview["survivor"]["at_risk"] is None
    assert overview["survivor"]["remaining"] == ["CC", "DD"]


def test_finished_season_is_all_final():
    overview = build(current_week=None, total_weeks=3)
    assert [w["status"] for w in overview["weeks"]] == ["final", "final", "final"]
    assert overview["current_week"] is None
    assert overview["survivor"]["eliminated"] == {"AA": 1, "BB": 2, "DD": 3}
    assert overview["survivor"]["at_risk"] is None
    # Rule, but nobody qualified / no winner recorded.
    assert overview["weeks"][2]["payout"] == {"text": "Biggest Blow Out"}


def test_current_week_past_the_last_row_is_a_finished_season():
    overview = build(current_week=5)
    assert overview["current_week"] is None
    assert [w["status"] for w in overview["weeks"]] == ["final"] * 4


def test_league_without_payout_rules():
    overview = build(winners=[], rules={})
    assert [w["payout"] for w in overview["weeks"]] == [None] * 4


def test_season_with_no_data_yet():
    df = pd.DataFrame([])
    overview = build_weekly_overview(
        efficiency_df=df, survivor_result=build_survivor_results_v2(df), winners=[], provisional_winner=None,
        rules=RULES, awards=AWARDS, current_week=1, total_weeks=4, year=2026, last_elimination_week=12,
        generated_at="2026-09-01T00:00:00Z",
    )
    assert [w["status"] for w in overview["weeks"]] == ["upcoming"] * 4
    assert overview["weeks"][0]["payout"] == {"text": "Highest Scoring Team"}
    assert overview["survivor"] == {"remaining": [], "eliminated": {}, "at_risk": None, "last_elimination_week": 12}


def _awarded(rows):
    assign_weekly_awards(rows, AWARDS)
    return {r["Owner"]: r["Award"] for r in rows}


def test_awards_are_decided_independently():
    def scored(owner, actual, optimal):
        return {**row(1, owner, actual, round(actual / optimal * 100, 2) if optimal else 0.0), "Optimal Points": optimal}

    # BB is both the lowest scorer and the least efficient.
    rows = [scored("AA", 120.0, 130.0), scored("BB", 70.0, 110.0), scored("CC", 100.0, 105.0)]
    assert _awarded(rows) == {"AA": "Top Score", "BB": "Bottom Score + Least Efficient", "CC": ""}

    overview = build_weekly_overview(
        efficiency_df=pd.DataFrame(rows), survivor_result={"eliminated": {}, "remaining": []}, winners=[],
        provisional_winner=None, rules={}, awards=AWARDS, current_week=None, total_weeks=1, year=2026,
        last_elimination_week=12, generated_at="2026-10-09T06:00:36Z",
    )
    assert {k: v["owner"] for k, v in overview["weeks"][0]["awards"].items()} == {
        "top_score": "AA", "bottom_score": "BB", "least_efficient": "BB",
    }

    # Mid-week: CC hasn't played (0 of 0) so can't be "least efficient".
    rows = [scored("AA", 30.0, 30.0), scored("BB", 12.0, 20.0), scored("CC", 0.0, 0.0)]
    assert _awarded(rows) == {"AA": "Top Score", "BB": "Least Efficient", "CC": "Bottom Score"}


def test_season_week_count():
    assert season_week_count(14, RULES) == 14
    assert season_week_count(13, {"15": {"type": "biggest_blowout"}}) == 15
    assert season_week_count(14, {}) == 14
