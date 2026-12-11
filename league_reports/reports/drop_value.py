"""Value let go by dropping players: started VOR the player went on to earn for
other teams that season. See .claude/DESIGN-drop-value.md."""
from collections import defaultdict

import pandas as pd

from league_reports.acquisitions import prepare_acquisitions
from league_reports.reports.acquisition_mix import load_acquisition_partials, load_acquisition_partials_cached

DROP_COLUMNS = ["Season", "Week", "Owner", "Player", "Position", "Started Weeks", "VOR Let Go", "Started By"]
TOTAL_COLUMNS = ["Season", "Owner", "Drops", "Started Elsewhere", "VOR Let Go"]


def window_end(drop, drop_rows):
    """The dropping team's next drop of the same player that season ends this drop's window."""
    later = [d["week"] for d in drop_rows
             if (d["season"], d["team_id"], d["player_id"]) == (drop["season"], drop["team_id"], drop["player_id"])
             and d["week"] > drop["week"]]
    return min(later, default=float("inf"))


def drop_values(drop_rows, tagged_rows):
    """Each drop with the other teams' started VOR rows for that player from the
    drop week until the window ends. A duplicate same-week drop gets nothing."""
    started = defaultdict(list)
    for r in tagged_rows:
        started[(r["season"], r["player_id"])].append(r)

    rows, seen = [], set()
    for d in drop_rows:
        key = (d["season"], d["team_id"], d["player_id"], d["week"])
        end = window_end(d, drop_rows)
        weeks = [] if key in seen else [
            r for r in started[(d["season"], d["player_id"])]
            if r["team_id"] != d["team_id"] and d["week"] <= r["week"] < end
        ]
        seen.add(key)
        rows.append({**d, "weeks": weeks})
    return rows


def started_by(weeks, owners):
    """Owners who started the player afterwards, most VOR first."""
    vor = defaultdict(float)
    for r in weeks:
        vor[owners.get((r["season"], r["team_id"]), "??")] += r["vor"]
    return ", ".join(o for o, _ in sorted(vor.items(), key=lambda kv: -kv[1]))


def drop_totals(rows):
    totals = defaultdict(lambda: {"drops": 0, "started_elsewhere": 0, "vor": 0.0})
    for r in rows:
        t = totals[(r["season"], r["owner"])]
        t["drops"] += 1
        t["started_elsewhere"] += bool(r["started_weeks"])
        t["vor"] += r["vor"]
    return [{"season": s, "owner": o, **t} for (s, o), t in sorted(totals.items())]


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

    totals_df = pd.DataFrame([{
        "Season": t["season"], "Owner": t["owner"], "Drops": t["drops"],
        "Started Elsewhere": t["started_elsewhere"], "VOR Let Go": round(t["vor"], 2),
    } for t in drop_totals(rows)], columns=TOTAL_COLUMNS)
    return drops_df, totals_df


def build_drop_value_v2(league_id, years, current_year, swid, espn_s2, owner_map=None):
    """Local, uncached path."""
    return merge_drop_value_partials(load_acquisition_partials(league_id, years, current_year, swid, espn_s2, owner_map))


def build_drop_value_v2_cached(league_id, years, current_year, swid, espn_s2, bucket, owner_map=None):
    """Lambda path: shares the cached acquisition partials."""
    return merge_drop_value_partials(
        load_acquisition_partials_cached(league_id, years, current_year, swid, espn_s2, bucket, owner_map))
