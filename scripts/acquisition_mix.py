"""Thin local CLI wrapper around league_reports.reports.acquisition_mix. Writes
team_acquisition_mix.csv, trade_value.csv and trade_manager_grades.csv to the
project root."""
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from league_reports.config import get_credentials, get_owner_map, get_league_config, output_path, year_range
from league_reports.reports.acquisition_mix import load_acquisition_partials, merge_acquisition_mix_partials
from league_reports.reports.trade_value import merge_trade_value_partials


def main():
    creds = get_credentials()
    config = get_league_config()

    partials = load_acquisition_partials(
        league_id=config['league_id'],
        years=year_range(config, span="box_score"),
        current_year=config['years']['current'],
        swid=creds['swid'],
        espn_s2=creds['espn_s2'],
        owner_map=get_owner_map(),
    )

    sides_df, grades_df = merge_trade_value_partials(partials)
    outputs = [(merge_acquisition_mix_partials(partials), 'team_acquisition_mix.csv'),
               (sides_df, 'trade_value.csv'), (grades_df, 'trade_manager_grades.csv')]
    for df, name in outputs:
        out = output_path(name)
        df.to_csv(out, index=False)
        print(f"Saved to {out}")


if __name__ == "__main__":
    main()
