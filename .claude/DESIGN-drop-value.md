# Drop value: VOR let go

Status: commits A and B approved (2026-12-10)

## Request
For each drop, how much value the manager let go: the started VOR the dropped player went on to earn for other teams for the rest of that season. Show each drop and per-owner totals, on the site's Acquisitions page as well as in local CSVs.

Decisions (2026-12-10):
- Measure: started VOR elsewhere. A player nobody started afterwards counts as 0. Free-agent weeks aren't scored.
- Output: local CSVs and the site.

## Size: M, as two commits
Commit A (report, local only):
- `league_reports/acquisitions.py`: add `drops(transactions, season, names)`, one row per DROP item in an executed waiver or free-agent transaction (`from_team_id` is the dropping team).
- `league_reports/reports/acquisition_mix.py`: the yearly acquisition partial gains a `"drops"` list. The partial cache is renamed from `acquisition_mix` to `acquisition_partials`, so every season recomputes once. That uses only cached box scores and cached transactions, plus one league call per season.
- New `league_reports/reports/drop_value.py`:
  - `drop_values(drop_rows, tagged_rows)`: for each drop, the VOR rows of that player in that season with `week >= drop week`, from teams other than the dropping team. The window ends at the dropping team's next drop of the same player, so a player dropped twice isn't double counted.
  - Per drop: Season, Week, Owner, Player, Position, Started Weeks (elsewhere), VOR Let Go, Started By (owners who started him afterwards, most VOR first).
  - `drop_totals(rows)`: per season and owner: Drops, Started Elsewhere (drops with at least one start elsewhere), VOR Let Go.
  - `merge_drop_value_partials(partials)` -> (drops_df, totals_df), and `build_drop_value_v2` / `build_drop_value_v2_cached` like the waiver report.
- New `scripts/drop_value.py`: writes `dropped_player_value.csv` and `drop_totals.csv` locally, using the uncached ESPN path like `scripts/waiver_value.py`.

Commit B (Lambda and site):
- `lambda_function.py`: a `drop_value` step uploading both CSVs, added to `DEFAULT_STEPS`.
- `template.yaml`: both files on the role's PutObject list, and `drop_value` on the weekly schedule.
- `site/analytics`: two more Type options, "Drops" and "Drop totals".
  - Each table config names its sort column (Surplus, or VOR Let Go for drops).
  - The Show labels become "Highest first" / "Lowest first", since "best" reads backwards for value let go.
  - With Season = All, Drop totals sums each owner's seasons.
- `Makefile`: preview pulls both files.

## Check result (2026-12-10)
2024 raw ESPN data: 349 drops came with an add (WAIVER/FREEAGENT, cached), and 27 drops with no add came as type `ROSTER`, which the cache trimmed. Approved fix, part of commit A:
- `league_reports/transaction_cache.py`: keep EXECUTED `ROSTER` transactions too (their DROP items only).
- Cache key `transactions.json` -> `transactions_v2.json`, so closed seasons re-fetch once (about 19 ESPN calls a season).
- `pickups()` filters to WAIVER/FREEAGENT already, so pickup, draft and trade values don't change.
- `drops()` reads DROP items from WAIVER, FREEAGENT and ROSTER transactions.
- Test: `tests/test_transaction_cache.py` gains a case that executed ROSTER drops are kept and non-executed ones aren't.

## Check before building (done)
Pure drops (no add) must be in the cached transactions. Only WAIVER and FREEAGENT transactions are kept. If ESPN records a drop-only move under another type, those drops were trimmed out of every cached season. Before writing code, read one closed season's cached `transactions.json` from S3 (read only), and compare its DROP count with roster departures from the box-score cache. If drops are missing, stop and come back with a revised design (it would need a transaction re-fetch).

## Testing
- `tests/test_drop_value.py`, with inline fixtures:
  - VOR counts only other teams' starts on or after the drop week.
  - The dropping team's own later starts are excluded.
  - A second drop by the same team ends the first drop's window.
  - A drop nobody started afterwards gives 0, and appears in totals as a drop with no start elsewhere.
  - `drops()` ignores failed transactions and ADD items.
- `tests/test_lambda_uploads.py` covers commit B's new files and scheduled step without changes.
- Real data: run the script locally (live ESPN calls, as the other scripts do), hand-check the top 5 drops.
- Commit B: headless Chrome check of both new types on the preview.

## Self-review
- The cache rename means the draft and waiver reports also recompute every season on the next Lambda run. It's a one-time, slower run.
- Season-end drops (after the last week) earn 0.
- Drops in the same transaction as a pickup are counted like any other drop.
- Deploy, Lambda run and site publish for commit B each need an OK.

## Commit A result (2026-12-10)
- `transaction_cache.py` keeps executed ROSTER drops; cache key `transactions_v2.json`.
- `acquisitions.drops()`, a `"drops"` list in the acquisition partial, partial cache renamed `acquisition_partials`.
- `reports/drop_value.py` and `scripts/drop_value.py`.
- Tests: `tests/test_drop_value.py` (7) plus the ROSTER case in `tests/test_transaction_cache.py`; 160 pass.
- Real data (local run, 2019-2026): 2,579 drops, 1,522 never started elsewhere. Top 5 drops each match the next team's published waiver pickup (e.g. AC dropped Jalen Hurts in 2022 week 1, CR claimed him week 2 for $61).
- Known behaviour: if a player is dropped by A, picked up and dropped by B, then started by C, both A and B are credited with C's starts.

## Commit B result (2026-12-10)
- `drop_value` Lambda step (default steps and the weekly schedule) uploads `dropped_player_value.csv` and `drop_totals.csv`; both on the role's PutObject list.
- Acquisitions page: Drops and Drop totals types, per-table sort column, Highest/Lowest first. Season All on Drop totals sums each owner's seasons.
- Checked in headless Chrome on the preview with the local CSVs: all-season totals match the local run (CC 207 drops, 83 started elsewhere, 577.23).

## Amendment: credit only the next holder (approved 2026-12-10, "make this change")
- Change: a drop's window ends at the player's next drop by any team that season, not only the dropping team's. So A's drop is credited with the starts of the team that picked him up next, until that team drops him.
- Order: drops are in transaction order (week, then process date), so the "next drop" is the next one in that order, even within the same week. A same-week pickup-and-drop by B ends A's window at once (A gets 0 for that stretch).
- Size XS: `window_end` and `drop_values` in `league_reports/reports/drop_value.py`. The duplicate-drop `seen` rule goes away, since a same-week repeat now ends the earlier window.
- Tests (`tests/test_drop_value.py`): a chained drop credits A only with B's starts, and C's starts go to B's drop. The duplicate same-week test now expects the later drop to get the value.
- Going live: Lambda deploy and a `drop_value` run (separate OK). No cache change; values are computed at merge time.
- Result: `window_ends` replaces `window_end` and the `seen` rule; 161 tests pass. Local run: James Conner 2021 now credits AK's week 3 drop (66.47) and CR's week 1 drop gets 0. Owner totals fall (CC 577 -> 346); a few rise where dropped negative-VOR starts drop out (MC 69 -> 93). A trade keeps the window open, so the receiving team's starts still count.

## Amendment: add/drop totals with net VOR (approved 2026-12-10)
- Request: the totals table shows Drop VOR Given Up, Add VOR Gained and Net VOR (gain or loss from the waiver wire).
- Decisions: Add VOR Gained = the pickup's started VOR for the claiming team (the waiver table's VOR column, not surplus). Columns: Season, Owner, Adds, Drops, Add VOR Gained, Drop VOR Given Up, Net VOR. Started Elsewhere is dropped from totals.
- Size S:
  - `league_reports/reports/drop_value.py`: `drop_totals` becomes `add_drop_totals(pickup_rows, drop_rows)`, keyed by season and owner over both lists. Pickup VOR comes from `waiver_value.pickup_values`, reused as is. Net VOR = Add VOR Gained - Drop VOR Given Up.
  - The file stays `drop_totals.csv`, so the IAM list, schedule and Lambda step don't change.
  - `site/js/analytics.js` / `index.html`: the Type option becomes "Add/drop totals", sorted by Net VOR. Season = All sums every numeric column, rounded to 2 places.
- Tests: `tests/test_drop_value.py` replaces the totals test: an owner with only adds or only drops still gets a row, and Net = adds minus drops.
- Going live: Lambda deploy, a `drop_value` run and a site publish (separate OK).
- Also (user request): the page's intro states units (fantasy points, started weeks only) and a collapsed "How the numbers are calculated" section explains replacement level, VOR, Expected VOR, Surplus, VOR Let Go and the totals.
- Result: 161 tests pass. Local run: per-owner Add VOR Gained matches the published waiver VOR within row rounding (TM 546.0 vs 545.8). Headless Chrome on the preview: all-season totals DW +485.77 top, AC -196.14 bottom; the details section renders closed.
- Fix (2026-12-10): the replacement-level text described weekly scores; it is the 25th percentile of players' average points per start (min 3 starts) over the previous 17 weeks (`player_value._levels_by_position`). Corrected on the page.
