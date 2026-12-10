"""Thin local CLI wrapper around league_reports.reports.draft_value. Writes
draft_pick_value.csv and draft_manager_grades.csv to the project root."""
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from league_reports.config import get_credentials, get_league_config, output_path, year_range
from league_reports.reports.draft_value import build_draft_value_v2


def main():
    creds = get_credentials()
    config = get_league_config()

    picks_df, grades_df = build_draft_value_v2(
        league_id=config['league_id'],
        years=year_range(config, span="box_score"),
        current_year=config['years']['current'],
        swid=creds['swid'],
        espn_s2=creds['espn_s2'],
    )

    for df, name in [(picks_df, 'draft_pick_value.csv'), (grades_df, 'draft_manager_grades.csv')]:
        out = output_path(name)
        df.to_csv(out, index=False)
        print(f"Saved to {out}")


if __name__ == "__main__":
    main()
