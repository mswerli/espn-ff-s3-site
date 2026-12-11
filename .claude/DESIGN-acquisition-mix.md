# Design: acquisition source and points mix (phase 6a)

Phase 6 of the league analytics plan is too large for one change, so it is split:
- **6a (this design):** detect trades from roster changes, tag every started player-week with how the player reached that team, and report each team's share of points by source.
- **6b (separate design later):** a trade value report (net VOR per side, manager trade grades). It builds on 6a's trade events.

## Purpose and scope
Show, for each team-season and all-time, what share of started points and started VOR came from **Draft**, **Waiver/FA** and **Trade**.

**Source rule:** a started row `(season, week, team, player)` takes the source of that team's most recent acquisition event for that player at or before that week.
- **Draft:** event week 0, from `league.draft`. This covers all picks, snake years included.
- **Pickup:** the week of an executed waiver or free-agent `ADD` (phase 5 `pickups()`).
- **Trade:** the first week the player appears on the new team's roster (detected below).
- **No event** (data gaps) → `Other`. The real-data check reports how many rows land here.

**Trade detection:**
- Walk each season's box-score rosters (bench included) in week order, tracking each player's last known team.
- A player who shows up on team B after being on team A counts as traded A → B, unless B has a pickup `ADD` for him after he was last seen on A, up to this week.
- Comparing against the *last known* roster handles weeks with no box score, such as playoff byes. In 2025 week 15, 2 of 12 teams had no box score.
- Players moving at the same time between the same two teams are grouped into one trade.
- Draft picks seed each player's team at week −1 (before week-0 preseason pickups), so preseason trades (after the draft, before week 1) are detected in week 1. This was found in the real-data check, where those stints had shown up as `Other`.

Counted weeks are the same as the other reports: regular season plus winners bracket, and no consolation. Rosters come from every box score, so trades are also seen in consolation weeks.

**Out of scope:**
- Trade value and grades (6b).
- Changing how draft value is credited. Draft value still credits only the drafting team's starts; this design adds no change there.
- The site page.

## Size: M, built in two commits
**6a-1. Pure functions and tests**
- `league_reports/season_rows.py`: split the box-score loop.
  - `season_box_scores(league, league_id, year, is_closed_year, bucket)` returns `{week: box_scores}` for every scheduled week, with the same week and closedness rules as now.
  - `counted_started_rows` keeps its signature and calls it, so draft and waiver behavior doesn't change.
  - `roster_snapshots(year, box_scores_by_week)` is pure. It returns `[{season, week, team_id, player_ids}]`, bench and IR included.
- New `league_reports/acquisitions.py`, all pure:
  - `detect_trades(rosters, pickups)` returns `[{season, week, from_team_id, to_team_id, player_ids}]`.
  - `acquisition_events(draft, pickups, trades)` returns `[{season, week, team_id, player_id, source}]`.
  - `tag_sources(started_rows, events)` copies each row with `source` added.
- New `tests/test_acquisitions.py`.

**6a-2. Mix report and wiring**
- New `league_reports/reports/acquisition_mix.py`:
  - `source_mix(tagged_vor_rows, owners)` returns rows per (season and `All`) × owner × source, with started points, points %, VOR and VOR %.
  - VOR % uses VOR totals per team. It's shown only for context, because negative VOR can push a share outside 0–100.
- The partial for a year is `{started, rosters, pickups, draft, owners}`, using `get_or_compute_year(report="acquisition_mix")`. Merge computes VOR across all seasons, then the steps above.
- Output: `team_acquisition_mix.csv`, with columns Season, Owner, Source, Started Points, Points %, VOR, VOR %.
- Also an `acquisition_mix` step added to `DEFAULT_STEPS`, a new `scripts/acquisition_mix.py`, and a `.gitignore` entry.

## Testing plan
`tests/test_acquisitions.py` and additions to `tests/test_acquisition_mix.py`, all with tiny inline rosters, pickups and picks:
1. `roster_snapshots`: includes bench and IR, with home and away teams.
2. `detect_trades`:
   - a direct A → B move is a trade;
   - drop by A followed by a pickup by B is not a trade;
   - a gap week (team missing from that week) still detects the move;
   - a 2-for-1 swap groups into one trade with players going both ways;
   - no moves → `[]`.
3. `acquisition_events` and `tag_sources`:
   - draft, then pickup, then traded away and back: each started week gets the right source;
   - a row with no event → `Other`.
4. `source_mix`:
   - points shares sum to 100% per team-season;
   - the `All` rows aggregate across seasons;
   - empty input → empty with columns.

There are no existing test changes. Draft and waiver tests must pass after the `season_rows` split. `make test` must pass.

**Real-data check:**
- Re-run the draft and waiver scripts and confirm their outputs are byte-identical.
- Run the mix for 2019–2026 and confirm points shares sum to 100% per team-season.
- Report the share of `Other` rows.
- List 2025's detected trades and check them against ESPN's 2 executed trades that carry items.

## Self-review
- **Scope:** splitting off the trade value report keeps this to one new pure module and one small report.
- **Snapshot granularity:** rosters are game-time snapshots. A player traded and flipped again within a single week would be missed. That's rare, and harmless for points, since he started for nobody in between.
- **Using all picks for Draft (snake years included)** is right here, because this report is about where points came from, not about prices.
- **Edge cases:** a trade-back or re-add simply creates a newer event, which also resolves the edge case noted in the draft and waiver designs, as far as attribution goes.
