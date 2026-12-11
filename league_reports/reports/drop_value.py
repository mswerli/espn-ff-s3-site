"""Value let go by dropping players: started VOR the player went on to earn for
other teams that season. See .claude/DESIGN-drop-value.md."""
from collections import defaultdict

import pandas as pd

from league_reports.acquisitions import prepare_acquisitions
from league_reports.reports.acquisition_mix import load_acquisition_partials, load_acquisition_partials_cached
from league_reports.reports.waiver_value import pickup_values

DROP_COLUMNS = ["Season", "Week", "Owner", "Player", "Position", "Started Weeks", "VOR Let Go", "Started By"]
TOTAL_COLUMNS = ["Season", "Owner", "Adds", "Drops", "Add VOR Gained", "Drop VOR Given Up", "Net VOR"]


def window_ends(drop_rows):
    """Each drop's window ends at the player's next drop by any team that season
    (rows are in transaction order), so only the next holder's starts count."""
    ends, next_week = [], {}
    for d in reversed(drop_rows):
        key = (d["season"], d["player_id"])
        ends.append(next_week.get(key, float("inf")))
        next_week[key] = d["week"]
    return ends[::-1]


def drop_values(drop_rows, tagged_rows):
    """Each drop with the other teams' started VOR rows for that player from the
    drop week until the window ends."""
    started = defaultdict(list)
    for r in tagged_rows:
        started[(r["season"], r["player_id"])].append(r)

    return [{**d, "weeks": [
        r for r in started[(d["season"], d["player_id"])]
        if r["team_id"] != d["team_id"] and d["week"] <= r["week"] < end
    ]} for d, end in zip(drop_rows, window_ends(drop_rows))]


def started_by(weeks, owners):
    """Owners who started the player afterwards, most VOR first."""
    vor = defaultdict(float)
    for r in weeks:
        vor[owners.get((r["season"], r["team_id"]), "??")] += r["vor"]
    return ", ".join(o for o, _ in sorted(vor.items(), key=lambda kv: -kv[1]))


def add_drop_totals(pickup_rows, drop_rows):
    """Per season and owner: pickup VOR gained, drop VOR given up, and the net."""
    totals = defaultdict(lambda: {"adds": 0, "drops": 0, "add_vor": 0.0, "drop_vor": 0.0})
    for kind, rows in (("add", pickup_rows), ("drop", drop_rows)):
        for r in rows:
            t = totals[(r["season"], r["owner"])]
            t[f"{kind}s"] += 1
            t[f"{kind}_vor"] += r["vor"]
    return [{"season": s, "owner": o, **t, "net": t["add_vor"] - t["drop_vor"]}
            for (s, o), t in sorted(totals.items())]


def player_positions(partials, tagged_rows):
    positions = {p["player_id"]: p["position"] for part in partials for roster in part.get("rosters", [])
                 for p in roster.get("players", [])}
    positions.update({r["player_id"]: r["position"] for r in tagged_rows})
    return positions


# --- merge and builders ---------------------------------------------------

def merge_drop_value_partials(partials):
    """Acquisition partials -> (drops_df, totals_df)."""
    drop_rows = [r for p in partials for r in p.get("drops", [])]
    if not drop_rows:
        return pd.DataFrame(columns=DROP_COLUMNS), pd.DataFrame(columns=TOTAL_COLUMNS)

    _, tagged, owners, _ = prepare_acquisitions(partials)
    positions = player_positions(partials, tagged)
    rows = [{
        **d, "owner": owners.get((d["season"], d["team_id"]), "??"),
        "position": positions.get(d["player_id"], ""),
        "started_weeks": len(d["weeks"]), "vor": sum(r["vor"] for r in d["weeks"]),
        "started_by": started_by(d["weeks"], owners),
    } for d in drop_values(drop_rows, tagged)]

    drops_df = pd.DataFrame([{
        "Season": r["season"], "Week": r["week"], "Owner": r["owner"], "Player": r["player"],
        "Position": r["position"], "Started Weeks": r["started_weeks"], "VOR Let Go": round(r["vor"], 2),
        "Started By": r["started_by"],
    } for r in rows], columns=DROP_COLUMNS).sort_values("VOR Let Go", ascending=False)

    pickup_rows = [{**r, "owner": owners.get((r["season"], r["team_id"]), "??"), "vor": r["value"]}
                   for r in pickup_values([r for p in partials for r in p.get("pickups", [])], tagged)]
    totals_df = pd.DataFrame([{
        "Season": t["season"], "Owner": t["owner"], "Adds": t["adds"], "Drops": t["drops"],
        "Add VOR Gained": round(t["add_vor"], 2), "Drop VOR Given Up": round(t["drop_vor"], 2),
        "Net VOR": round(t["net"], 2),
    } for t in add_drop_totals(pickup_rows, rows)], columns=TOTAL_COLUMNS)
    return drops_df, totals_df


def build_drop_value_v2(league_id, years, current_year, swid, espn_s2, owner_map=None):
    """Local, uncached path."""
    return merge_drop_value_partials(load_acquisition_partials(league_id, years, current_year, swid, espn_s2, owner_map))


def build_drop_value_v2_cached(league_id, years, current_year, swid, espn_s2, bucket, owner_map=None):
    """Lambda path: shares the cached acquisition partials."""
    return merge_drop_value_partials(
        load_acquisition_partials_cached(league_id, years, current_year, swid, espn_s2, bucket, owner_map))
