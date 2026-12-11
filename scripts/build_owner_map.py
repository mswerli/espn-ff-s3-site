"""Adds missing seasons/teams to owner_map.json from ESPN (first owner's initials,
uppercased). Existing entries, including hand edits, are kept. Run each season,
then hand-edit co-owned or merged accounts."""
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from league_reports.config import OWNER_MAP_PATH, get_credentials, get_league_config, year_range
from league_reports.espn_client import get_league
from league_reports.owners import espn_initials, merge_season


def main():
    creds = get_credentials()
    config = get_league_config()
    existing = json.loads(OWNER_MAP_PATH.read_text()) if OWNER_MAP_PATH.exists() else {}
    if existing and "seasons" not in existing:
        sys.exit(f"{OWNER_MAP_PATH} is in the old team-ID format; move it aside before building a season map.")
    owner_map = existing or {"seasons": {}}

    for year in year_range(config, span="history"):
        league = get_league(config["league_id"], year, creds["swid"], creds["espn_s2"])
        added = merge_season(owner_map, year, {t.team_id: espn_initials(t.owners) for t in league.teams})
        if added:
            print(f"{year}: added teams {added}")

    OWNER_MAP_PATH.parent.mkdir(parents=True, exist_ok=True)
    OWNER_MAP_PATH.write_text(json.dumps(owner_map, indent=2, sort_keys=True) + "\n")
    print(f"Saved to {OWNER_MAP_PATH}")


if __name__ == "__main__":
    main()
