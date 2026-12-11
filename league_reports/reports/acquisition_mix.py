"""Share of each team's started points (and VOR) by acquisition source.
See .claude/DESIGN-acquisition-mix.md."""
from collections import defaultdict

import pandas as pd

from league_reports.acquisitions import DRAFT, OTHER, PICKUP, TRADE, drops, pickups, prepare_acquisitions
from league_reports.cache import get_or_compute_year
from league_reports.espn_client import get_league
from league_reports.owners import owner_label
from league_reports.season_rows import owner_initials, roster_snapshots, season_box_scores, started_rows_from
from league_reports.transaction_cache import get_transactions

MIX_COLUMNS = ["Season", "Owner", "Source", "Started Points", "Points %", "VOR", "VOR %"]
MAIN_SOURCES = [DRAFT, PICKUP, TRADE]


def source_mix(tagged_rows, owners):
    """tagged_rows: VOR rows with source; owners: {(season, team_id): owner}.
    One row per season (plus "All") x owner x source."""
    totals = defaultdict(lambda: {"points": 0.0, "vor": 0.0})
    for r in tagged_rows:
        owner = owners.get((r["season"], r["team_id"]), "??")
        for season in (r["season"], "All"):
            t = totals[(season, owner, r["source"])]
            t["points"] += r["points"]
            t["vor"] += r["vor"]

    team_totals = defaultdict(lambda: {"points": 0.0, "vor": 0.0})
    for (season, owner, _), t in totals.items():
        team_totals[(season, owner)]["points"] += t["points"]
        team_totals[(season, owner)]["vor"] += t["vor"]

    rows = []
    for (season, owner), team in team_totals.items():
        present = {src for (s, o, src) in totals if (s, o) == (season, owner)}
        for source in MAIN_SOURCES + ([OTHER] if OTHER in present else []):
            t = totals.get((season, owner, source), {"points": 0.0, "vor": 0.0})
            rows.append({
                "season": season, "owner": owner, "source": source,
                "points": t["points"], "points_pct": 100 * t["points"] / team["points"] if team["points"] else 0.0,
                "vor": t["vor"], "vor_pct": 100 * t["vor"] / team["vor"] if team["vor"] > 0 else None,
            })
    return rows


# --- ESPN, cache and merge ------------------------------------------------

def compute_acquisition_mix_year(league_id, year, swid, espn_s2, current_year=None, bucket=None):
    league = get_league(league_id, year, swid, espn_s2)
    is_closed_year = current_year is not None and year < current_year
    by_week, counted = season_box_scores(league, league_id, year, is_closed_year, bucket)
    transactions = get_transactions(league, league_id, year, bucket, is_closed=is_closed_year)
    rosters = roster_snapshots(year, by_week)
    return {
        "started": started_rows_from(year, by_week, counted),
        "rosters": rosters,
        "pickups": [{k: v for k, v in p.items() if k != "owner"}
                    for p in pickups(transactions, year, {}, league.player_map)],
        "drops": drops(transactions, year, league.player_map),
        "draft": [{"season": year, "team_id": p.team.team_id, "player_id": p.playerId,
                   "player": p.playerName, "bid": p.bid_amount} for p in league.draft],
        "owners": [{"season": year, "team_id": t.team_id, "owner": owner_initials(t)} for t in league.teams],
        "names": [{"player_id": pid, "name": league.player_map.get(pid, "")}
                  for pid in sorted({pid for r in rosters for pid in r["player_ids"]})],
    }


def merge_acquisition_mix_partials(partials):
    if not any(p["started"] for p in partials):
        return pd.DataFrame(columns=MIX_COLUMNS)

    _, tagged, owners, _ = prepare_acquisitions(partials)
    return pd.DataFrame([{
        "Season": r["season"], "Owner": r["owner"], "Source": r["source"],
        "Started Points": round(r["points"], 2), "Points %": round(r["points_pct"], 1),
        "VOR": round(r["vor"], 2), "VOR %": None if r["vor_pct"] is None else round(r["vor_pct"], 1),
    } for r in source_mix(tagged, owners)], columns=MIX_COLUMNS)


def relabel_owners(partials, owner_map):
    """Applies owner_map.json to each partial's owners, so cached seasons pick up map edits."""
    return [{**p, "owners": [{**o, "owner": owner_label(owner_map, o["season"], o["team_id"], o["owner"])}
                             for o in p.get("owners", [])]} for p in partials]


def load_acquisition_partials(league_id, years, current_year, swid, espn_s2, owner_map=None):
    """Local, uncached path. Shared by the acquisition mix, draft, waiver and trade value reports."""
    partials = []
    for year in years:
        print(f"Processing {year}...")
        try:
            partials.append(compute_acquisition_mix_year(league_id, year, swid, espn_s2, current_year=current_year))
        except Exception as e:
            print(f"Failed to load {year}: {e}")
    return relabel_owners(partials, owner_map)


def load_acquisition_partials_cached(league_id, years, current_year, swid, espn_s2, bucket, owner_map=None):
    """Lambda path: closed seasons cached forever, current season always recomputed."""
    partials = []
    for year in years:
        try:
            partials.append(get_or_compute_year(
                bucket=bucket, league_id=league_id, report="acquisition_partials", year=year,
                is_closed=year < current_year,
                compute_fn=lambda y=year: compute_acquisition_mix_year(
                    league_id, y, swid, espn_s2, current_year=current_year, bucket=bucket),
            ))
        except Exception as e:
            print(f"Failed to load {year}: {e}")
    return relabel_owners(partials, owner_map)
