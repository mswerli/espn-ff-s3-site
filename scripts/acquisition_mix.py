"""Thin local CLI wrapper around league_reports.reports.acquisition_mix. Writes
team_acquisition_mix.csv to the project root."""
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from league_reports.config import get_credentials, get_league_config, output_path, year_range
from league_reports.reports.acquisition_mix import build_acquisition_mix_v2


def main():
    creds = get_credentials()
    config = get_league_config()

    df = build_acquisition_mix_v2(
        league_id=config['league_id'],
        years=year_range(config, span="box_score"),
        current_year=config['years']['current'],
        swid=creds['swid'],
        espn_s2=creds['espn_s2'],
    )

    out = output_path('team_acquisition_mix.csv')
    df.to_csv(out, index=False)
    print(f"Saved to {out}")


if __name__ == "__main__":
    main()
