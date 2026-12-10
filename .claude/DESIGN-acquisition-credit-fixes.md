# Acquisition credit fixes (panel step 1: F1, F2)

## Purpose and scope
- **F1, double count.** Draft value sums every start by the drafting team that season. If the team drops a player and re-adds him, waiver value counts those same starts again (23 pairs, e.g. 2025 CC Javonte Williams).
  - Fix: credit each started row to exactly one acquisition, the team's latest one at or before that week. `tag_sources` already does this for the acquisition mix.
  - Draft value then = rows tagged Draft. Waiver value = rows tagged Waiver/FA with `acquired_week` equal to the pickup week.
- **F2, owner identity.** `owner_initials` is case-sensitive, so "dk" (2019–24) and "DK" (2025–26) grade as two owners. "ac" shows as lowercase.
  - Fix: uppercase the initials.
  - Checked against 2019–2026 standings: no two owners collide once uppercased, so ESPN owner ids aren't needed yet.
- Out of scope: pricing (F3), labels (F7) and the other panel items.

## Size: M
Touches:
- `league_reports/season_rows.py`
- `league_reports/acquisitions.py`
- `league_reports/reports/acquisition_mix.py`, `draft_value.py`, `waiver_value.py`, `trade_value.py`
- `lambda_function.py`
- `scripts/draft_value.py`, `scripts/waiver_value.py`
- the matching tests

Three commits, each green on its own:

1. **F2 (XS).** `owner_initials` returns uppercase.
2. **Move, no behaviour change (S).**
   - Move `pickups()` from `waiver_value.py` and `prepare_acquisitions()` from `acquisition_mix.py` into `acquisitions.py`.
   - This breaks the import cycle the F1 change would otherwise create (acquisition_mix → waiver_value → draft_value → acquisition_mix).
   - Verify that the outputs are byte-identical.
3. **F1 (M).** Draft and waiver value come from the shared acquisition partials.

## Implementation (commit 3)
- `compute_acquisition_mix_year`:
  - draft entries also keep `player` and `bid`;
  - pickup entries also keep `player`, `type` and `bid`.
  - Owners are still mapped at merge.
- `draft_value.py`:
  - `pick_values(picks, tagged_rows)` counts only rows where `source == DRAFT` for the pick's (season, team, player).
  - `merge_draft_value_partials(partials)` takes acquisition partials and calls `prepare_acquisitions`.
  - Remove `compute_draft_value_year`.
- `waiver_value.py`:
  - `pickup_values(pickup_rows, tagged_rows)` counts rows where `source == PICKUP` and `acquired_week == pickup week`.
  - Remove `_stint_ends` and `compute_waiver_value_year`.
  - Side effect: a stint now also ends when the player is traded back to the same team (rare).
- `lambda_function.py`: unchanged (user, 2026-12-09: hold back Lambda step changes).
  - `build_draft_value_v2(_cached)` and `build_waiver_value_v2(_cached)` keep their signatures. They now load acquisition partials (cached under report "acquisition_mix") and merge from them.
  - Consolidating the steps is deferred. Each step still loads the current season separately.
- The scripts are unchanged, since they call the same `build_*_v2` functions. The CSV names are unchanged.

## Testing
- **F2:** `owner_initials` uppercases mixed case, and returns "??" when there are no owners.
- **Move:** existing tests pass with only their import paths changed.
- **F1, new tests:**
  - **Drafted, dropped, re-added by the same team:** draft value stops at the pickup, waiver value starts there, and each row is counted once.
  - **Waiver pickup traded away and traded back:** the post-return weeks are credited to the trade, not the pickup.
  - **Reconciliation:** on a small fixture, draft + waiver + trade + other value equals total started VOR.
  - **Error case:** `season_rates` still raises when no auction dollars were spent.
- **F1, updated tests:**
  - `test_draft_value` / `test_waiver_value` fixtures gain `source` / `acquired_week`.
  - The `_stint_ends` tests are replaced by the `acquired_week` cases.
  - The merge tests use the acquisition partial shape.
- **Real data, local run:**
  - The 23 double-counted pairs are gone.
  - Draft surplus still nets to about 0 per season.
  - Draft + waiver + trade + other VOR equals team VOR.
  - Mix and trade CSVs are unchanged apart from the owner uppercase.
- `lambda_function` can only be checked with `py_compile` locally (boto3 isn't installed).

## Self-review
- Reusing `tag_sources` gives one credit rule for every report, instead of three slightly different ones.
- The M size comes from consolidating partials. The upside: F3, the price-curve report and the projection layer all need tagged rows anyway, so later steps get smaller.
- Uppercasing is the simplest F2 fix that holds for today's data. If two owners ever share initials, switch to ESPN owner id.
