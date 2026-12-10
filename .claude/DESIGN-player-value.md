# Design: player value (VOR) core

Phase 2 of the league analytics plan. It is the shared foundation for the draft, waiver, trade and acquisition-mix reports.

## Purpose and scope
Turn cached box-score lineups into per-started-player-week **value over replacement (VOR)**:

`VOR = points − replacement[season, week, position]`

- Replacement level is the 25th percentile of started scores at a position over the **previous** 17 completed weeks (the week being scored is never in its own baseline). The window rolls across seasons, so week 1 uses the prior season.
- **Cold start:** while fewer than `min_weeks` weeks of history exist (the start of 2019), use the first season's full-season level.
- **Out of scope:**
  - ESPN fetching (callers pass already-cached box scores).
  - Draft, FAAB and trade logic.
  - Lambda steps and output files.

## Size: S
- New `league_reports/player_value.py` (pure, stdlib only).
- New `tests/test_player_value.py`.
- No existing files change.

## Implementation
`league_reports/player_value.py`:
- `BENCH_SLOTS = {"BE", "IR"}`. This matches `advanced_history_v2` and `weekly_summary_v2`. `weekly_payouts.starters()` excludes only `BE`, and is left untouched.
- `started_player_weeks(season, week, box_scores)` takes one week of `box_score_cache` trimmed matchups and returns one row per started player:
  - Each row is `{season, week, team_id, player_id, name, position, points}`.
  - Bench and IR slots are skipped, as are players whose `points` is `None`.
  - Callers concatenate the weeks.
- `percentile(values, pct)` uses linear interpolation. It raises `ValueError` on an empty list.
- `replacement_levels(rows, pct=0.25, window_weeks=17, min_weeks=4)` returns `{(season, week, position): level}`:
  - Distinct `(season, week)` keys are sorted chronologically.
  - For each key, the window is the `window_weeks` weeks before it, crossing seasons. The week itself is excluded, so only fully completed weeks define the baseline.
  - If fewer than `min_weeks` prior weeks exist, the window is the first season's full season (2019 only, a closed season).
  - Empty `rows` returns `{}`.
- `add_vor(rows, levels)` returns new rows with `replacement` and `vor` added. It raises `ValueError` if a row has no level for its `(season, week, position)`.

## Testing plan
New `tests/test_player_value.py`, using tiny inline fixtures with the same `player()` helper style as `test_weekly_payouts.py`:
1. `started_player_weeks`:
   - assigns home and away team ids;
   - skips `BE`, `IR` and `None` points.
2. `percentile`:
   - known values, including interpolation between points;
   - empty input → `ValueError`.
3. `replacement_levels`: the week 1 level of season 2 draws on season 1's last weeks and excludes week 1 itself.
4. `replacement_levels`: weeks older than `window_weeks` drop out of the window.
5. `replacement_levels`: cold start, where the first weeks use the first season's full-season level.
6. `replacement_levels`: empty rows → `{}`.
7. `add_vor`:
   - correct `vor = points − level`;
   - a missing level → `ValueError`.

There are no existing test changes. `make test` must pass.

## Self-review
- **Scope** stays small and pure, so later phases simply import it.
- **Window by league week, not calendar:** seasons with 17 vs 18 weeks don't matter, and the 4-week minimum only affects 2019.
- **Prior weeks only** (user decision): no self-reference, and an in-progress week never moves anyone's baseline.
- **Recomputing each window** (about 120 weeks × about 2k rows) is cheap. No optimization is needed.

> **Superseded baseline:** replacement is now the 25th percentile of players' *average* started score (min 3 starts in the window). See `DESIGN-player-average-baseline.md`.
