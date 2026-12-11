"""Thin local CLI wrapper around league_reports.reports.draft_value. Writes
draft_pick_value.csv, draft_manager_grades.csv, draft_price_curve.csv and
draft_price_fits.csv to the project root."""
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from league_reports.config import get_credentials, get_owner_map, get_league_config, output_path, year_range
from league_reports.reports.acquisition_mix import load_acquisition_partials
from league_reports.reports.draft_value import merge_draft_price_partials, merge_draft_value_partials


def main():
    creds = get_credentials()
    config = get_league_config()

    current_year = config['years']['current']
    partials = load_acquisition_partials(
        league_id=config['league_id'],
        years=year_range(config, span="box_score"),
        current_year=current_year,
        swid=creds['swid'],
        espn_s2=creds['espn_s2'],
        owner_map=get_owner_map(),
    )
    picks_df, grades_df = merge_draft_value_partials(partials)
    curve_df, fits_df = merge_draft_price_partials(partials, closed_before=current_year)

    for df, name in [(picks_df, 'draft_pick_value.csv'), (grades_df, 'draft_manager_grades.csv'),
                     (curve_df, 'draft_price_curve.csv'), (fits_df, 'draft_price_fits.csv')]:
        out = output_path(name)
        df.to_csv(out, index=False)
        print(f"Saved to {out}")


if __name__ == "__main__":
    main()
