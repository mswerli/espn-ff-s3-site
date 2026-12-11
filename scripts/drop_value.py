"""Thin local CLI wrapper around league_reports.reports.drop_value. Writes
dropped_player_value.csv and drop_totals.csv to the project root."""
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from league_reports.config import get_credentials, get_owner_map, get_league_config, output_path, year_range
from league_reports.reports.drop_value import build_drop_value_v2


def main():
    creds = get_credentials()
    config = get_league_config()

    drops_df, totals_df = build_drop_value_v2(
        league_id=config['league_id'],
        years=year_range(config, span="box_score"),
        current_year=config['years']['current'],
        swid=creds['swid'],
        espn_s2=creds['espn_s2'],
        owner_map=get_owner_map(),
    )

    for df, name in [(drops_df, "dropped_player_value.csv"), (totals_df, "drop_totals.csv")]:
        out = output_path(name)
        df.to_csv(out, index=False)
        print(f"Saved to {out}")


if __name__ == "__main__":
    main()
