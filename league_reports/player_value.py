"""Value over replacement (VOR) for started player-weeks.

VOR = points - replacement level for that position, where replacement is a
low percentile of players' average started score over the previous N
completed league weeks (rolling across seasons). See
.claude/DESIGN-player-value.md and .claude/DESIGN-player-average-baseline.md.
"""
from collections import defaultdict

BENCH_SLOTS = {"BE", "IR"}


def started_player_weeks(season, week, box_scores):
    """One row per started player for one week of box_score_cache matchups."""
    rows = []
    for box in box_scores:
        for side in ("home", "away"):
            for p in box[f"{side}_lineup"]:
                if p["slot_position"] in BENCH_SLOTS or p["points"] is None:
                    continue
                rows.append({
                    "season": season,
                    "week": week,
                    "team_id": box[f"{side}_team_id"],
                    "player_id": p["player_id"],
                    "name": p["name"],
                    "position": p["position"],
                    "points": p["points"],
                })
    return rows


def percentile(values, pct):
    """Linear-interpolated percentile, pct in [0, 1]."""
    if not values:
        raise ValueError("percentile of empty list")
    ordered = sorted(values)
    pos = (len(ordered) - 1) * pct
    lower = int(pos)
    upper = min(lower + 1, len(ordered) - 1)
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (pos - lower)


def _levels_by_position(rows, pct, min_starts):
    """Per position: pct-th percentile of players' average started score.
    Players with fewer than min_starts starts are ignored unless none qualify."""
    by_player = defaultdict(list)
    for r in rows:
        by_player[(r["position"], r["player_id"])].append(r["points"])

    by_position = defaultdict(list)
    for (position, _), points in by_player.items():
        by_position[position].append((len(points), sum(points) / len(points)))

    levels = {}
    for position, players in by_position.items():
        qualified = [avg for starts, avg in players if starts >= min_starts]
        levels[position] = percentile(qualified or [avg for _, avg in players], pct)
    return levels


def replacement_levels(rows, pct=0.25, window_weeks=17, min_weeks=4, min_starts=3):
    """{(season, week, position): level}. Each week's baseline uses only the
    window_weeks weeks before it; with fewer than min_weeks prior weeks, it
    falls back to the first season's full-season level."""
    if not rows:
        return {}

    rows_by_week = defaultdict(list)
    for r in rows:
        rows_by_week[(r["season"], r["week"])].append(r)
    weeks = sorted(rows_by_week)

    first_season = weeks[0][0]
    cold_start = _levels_by_position(
        [r for r in rows if r["season"] == first_season], pct, min_starts
    )

    levels = {}
    for i, (season, week) in enumerate(weeks):
        prior = weeks[max(0, i - window_weeks):i]
        if len(prior) < min_weeks:
            by_position = cold_start
        else:
            by_position = _levels_by_position(
                [r for key in prior for r in rows_by_week[key]], pct, min_starts
            )
        for position, level in by_position.items():
            levels[(season, week, position)] = level
    return levels


def add_vor(rows, levels):
    """Copies of rows with replacement and vor added."""
    out = []
    for r in rows:
        key = (r["season"], r["week"], r["position"])
        if key not in levels:
            raise ValueError(f"no replacement level for {key}")
        out.append({**r, "replacement": levels[key], "vor": r["points"] - levels[key]})
    return out
