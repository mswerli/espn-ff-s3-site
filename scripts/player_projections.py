"""Thin local CLI wrapper around league_reports.reports.player_projections.
Writes player_projections.csv (current season) to the project root."""
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from league_reports.config import get_credentials, get_owner_map, get_league_config, output_path
from league_reports.reports.acquisition_mix import load_acquisition_partials
from league_reports.reports.player_projections import merge_player_projections_partials


def main():
    creds = get_credentials()
    config = get_league_config()
    current_year = config['years']['current']

    # The prior season is loaded so the rolling replacement window has history.
    partials = load_acquisition_partials(
        league_id=config['league_id'],
        years=[current_year - 1, current_year],
        current_year=current_year,
        swid=creds['swid'],
        espn_s2=creds['espn_s2'],
        owner_map=get_owner_map(),
    )
    out = output_path('player_projections.csv')
    merge_player_projections_partials(partials, current_year).to_csv(out, index=False)
    print(f"Saved to {out}")


if __name__ == "__main__":
    main()
