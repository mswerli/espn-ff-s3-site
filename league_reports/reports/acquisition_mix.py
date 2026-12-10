"""Share of each team's started points (and VOR) by acquisition source.
See .claude/DESIGN-acquisition-mix.md."""
from collections import defaultdict

import pandas as pd

from league_reports.acquisitions import DRAFT, OTHER, PICKUP, TRADE, acquisition_events, detect_trades, tag_sources
from league_reports.cache import get_or_compute_year
from league_reports.espn_client import get_league
from league_reports.player_value import add_vor, replacement_levels
from league_reports.reports.waiver_value import pickups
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
        "pickups": [{k: p[k] for k in ("season", "week", "team_id", "player_id")}
                    for p in pickups(transactions, year, {}, {})],
        "draft": [{"season": year, "team_id": p.team.team_id, "player_id": p.playerId} for p in league.draft],
        "owners": [{"season": year, "team_id": t.team_id, "owner": owner_initials(t)} for t in league.teams],
        "names": [{"player_id": pid, "name": league.player_map.get(pid, "")}
                  for pid in sorted({pid for r in rosters for pid in r["player_ids"]})],
    }


def prepare_acquisitions(partials):
    """(trades, tagged VOR rows, {(season, team_id): owner}, {player_id: name}) across all seasons."""
    def gather(key):
        return [r for p in partials for r in p.get(key, [])]

    started = gather("started")
    trades = detect_trades(gather("rosters"), gather("pickups"), gather("draft"))
    events = acquisition_events(gather("draft"), gather("pickups"), trades)
    tagged = tag_sources(add_vor(started, replacement_levels(started)), events)
    owners = {(o["season"], o["team_id"]): o["owner"] for o in gather("owners")}
    names = {n["player_id"]: n["name"] for n in gather("names")}
    return trades, tagged, owners, names


def merge_acquisition_mix_partials(partials):
    if not any(p["started"] for p in partials):
        return pd.DataFrame(columns=MIX_COLUMNS)

    _, tagged, owners, _ = prepare_acquisitions(partials)
    return pd.DataFrame([{
        "Season": r["season"], "Owner": r["owner"], "Source": r["source"],
        "Started Points": round(r["points"], 2), "Points %": round(r["points_pct"], 1),
        "VOR": round(r["vor"], 2), "VOR %": None if r["vor_pct"] is None else round(r["vor_pct"], 1),
    } for r in source_mix(tagged, owners)], columns=MIX_COLUMNS)


def build_acquisition_mix_v2(league_id, years, current_year, swid, espn_s2):
    """Local, uncached path."""
    partials = []
    for year in years:
        print(f"Processing {year}...")
        try:
            partials.append(compute_acquisition_mix_year(league_id, year, swid, espn_s2, current_year=current_year))
        except Exception as e:
            print(f"Failed to load {year}: {e}")
    return merge_acquisition_mix_partials(partials)


def build_acquisition_mix_v2_cached(league_id, years, current_year, swid, espn_s2, bucket):
    """Lambda path: closed seasons cached forever, current season always recomputed."""
    partials = []
    for year in years:
        try:
            partials.append(get_or_compute_year(
                bucket=bucket, league_id=league_id, report="acquisition_mix", year=year,
                is_closed=year < current_year,
                compute_fn=lambda y=year: compute_acquisition_mix_year(
                    league_id, y, swid, espn_s2, current_year=current_year, bucket=bucket),
            ))
        except Exception as e:
            print(f"Failed to load {year}: {e}")
    return merge_acquisition_mix_partials(partials)
