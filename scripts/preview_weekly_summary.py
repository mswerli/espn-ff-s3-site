"""Local-preview stand-in for the Lambda's weekly_summary.json (`make
preview`). Rebuilds it from a league's already-published
weekly_efficiency_awards.csv and weekly_payout_winners.json plus the repo's
own config, through the same league_reports.reports.weekly_overview code the
Lambda runs - so the landing page can be previewed against real data with
no ESPN credentials and no deploy.

Awards are re-decided from the CSV's scores (not read from its "Award"
column), so a change to the award rules shows up here before it's deployed.

Without --live, two things ESPN would supply are approximated: the current
week is taken to be the last week in the CSV (the Lambda writes the
in-progress week there), and the in-progress week has no payout leader,
since that needs live box scores.

--live asks ESPN for exactly those (needs ignore/espn_creds.json): the real
current week and season length, and the in-progress week's payout leader via
the same compute_weekly_payout_week call the Lambda makes. The rest still
comes from the downloaded files.

    python scripts/preview_weekly_summary.py <data-dir> [--league who-dat] [--live]
"""
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from league_reports.espn_client import get_league
from league_reports.reports.weekly_overview import AWARD_KEYS, build_weekly_overview, season_week_count
from league_reports.reports.weekly_summary_v2 import (
    DEFAULT_AWARDS,
    assign_weekly_awards,
    build_survivor_results_v2,
    compute_weekly_payout_week,
    resolve_payout_rules,
)

CREDS_PATH = PROJECT_ROOT / "ignore" / "espn_creds.json"


def _reassign_awards(efficiency_df, awards):
    rows = efficiency_df.to_dict(orient="records")
    for row in rows:
        row["Award"] = ""
    for week in sorted({row["Week"] for row in rows}):
        assign_weekly_awards([row for row in rows if row["Week"] == week], awards)
    return pd.DataFrame(rows)


def _read_json(path, default):
    return json.loads(path.read_text()) if path.exists() else default


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("data_dir", type=Path, help="directory holding the downloaded data files; weekly_summary.json is written here")
    parser.add_argument("--league", default="who-dat")
    parser.add_argument("--reg-season-weeks", type=int, default=14, help="ignored with --live")
    parser.add_argument("--live", action="store_true", help="get the current week and its payout leader from ESPN")
    args = parser.parse_args()

    league_dir = PROJECT_ROOT / "leagues" / args.league
    league_config = json.loads((league_dir / "league_config.json").read_text())
    payouts_config = _read_json(league_dir / "weekly_payouts_config.json", {})
    year = league_config["years"]["current"]
    last_elimination_week = league_config.get("survivor", {}).get("last_elimination_week", 12)

    csv_path = args.data_dir / "weekly_efficiency_awards.csv"
    try:
        efficiency_df = pd.read_csv(csv_path, keep_default_na=False)
    except (FileNotFoundError, pd.errors.EmptyDataError):
        efficiency_df = pd.DataFrame([])

    awards = {key: league_config.get("awards", {}).get(key, DEFAULT_AWARDS[key]) for key in AWARD_KEYS}
    if not efficiency_df.empty:
        efficiency_df = _reassign_awards(efficiency_df, awards)

    rules = resolve_payout_rules(payouts_config, year)
    current_week = int(efficiency_df["Week"].max()) if not efficiency_df.empty else 1
    reg_season_weeks = args.reg_season_weeks
    provisional_winner = None

    if args.live:
        creds = json.loads(CREDS_PATH.read_text())
        league_id = league_config["league_id"]
        league = get_league(league_id, year, creds["swid"], creds["espn_s2"])
        current_week = league.current_week
        reg_season_weeks = league.settings.reg_season_count
        provisional_winner = compute_weekly_payout_week(
            league, league_id, year, current_week, payouts_config, bucket=None, is_closed=False,
        )

    overview = build_weekly_overview(
        efficiency_df=efficiency_df,
        survivor_result=build_survivor_results_v2(efficiency_df, last_elimination_week=last_elimination_week),
        winners=_read_json(args.data_dir / "weekly_payout_winners.json", []),
        provisional_winner=provisional_winner,
        rules=rules,
        awards=awards,
        current_week=current_week,
        total_weeks=season_week_count(reg_season_weeks, rules),
        year=year,
        last_elimination_week=last_elimination_week,
        generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    )

    out = args.data_dir / "weekly_summary.json"
    out.write_text(json.dumps(overview, indent=2))
    print(f"Wrote {out}: {len(overview['weeks'])} weeks, current week {overview['current_week']}")


if __name__ == "__main__":
    main()
