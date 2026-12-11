# Owner per season (takeovers, co-owners, capitalization)

## Bugs
1. **Takeovers.** `history.py` and `advanced_history(_v2).py` label teams with `owner_map.json` keyed by ESPN **team ID**, and the site groups all-time rows by team ID (history) or that label (advanced). A team's whole history goes to its current owner.
   - team 12: WM 2015, then CR. CR inherits WM's 2015.
   - team 14: MD 2024, then GF. GF inherits MD's 2024.
2. **Co-owners.** Every report takes `team.owners[0]`. In 2023, team 9 lists MD first and CC second, so CC's co-owned season goes to MD.
3. **Capitalization and duplicate accounts.** ESPN stores AC as "ac" (2014–2026). DK has two accounts on team 3: "dk" (2013–2024, listed first) and "DK" (2020–2026). Nine places build initials without uppercasing:
   - head_to_head_v2, records_v2, weekly_summary_v2, weekly_payouts
   - v1: head_to_head, records, weekly_summary ×2, owner_habits

   head_to_head_v2 also keys teams by ESPN account ID. So the site shows "ac", and splits DK into "dk" and "DK".

## Decisions (user, 2026-12-10)
- Both DK accounts map to DK. "ac" becomes AC. CC gets credit for 2023.
- A stored map of season → team → owner, updated each season.

## Fix (size M, two commits)

### The map
`owner_map.json` keeps its current location and loading path (`ignore/leagues/<slug>/`, and S3 via `load_all_config`; it is already passed to every Lambda step). It gets a new format:
```json
{"seasons": {"2023": {"9": "CC", "3": "DK", ...}, "2024": {...}}}
```
- It is generated once from ESPN for 2013–2026: uppercased initials of `owners[0]`, plus the team 9 2023 → CC override. It is then hand-edited each season.
- It holds initials only, no real names.

### Commit 1: map, helper, takeover bug (built 2026-12-10)
1. `league_reports/owners.py`:
   - `espn_initials` and `owner_label(owner_map, season, team_id, fallback)`: the map entry wins, otherwise the uppercased fallback.
   - `unmapped_teams` / `warn_unmapped` print a warning for teams missing from the map.
   - `relabel_rows` labels rows keyed by team ID.
   - `merge_season` adds missing entries and keeps hand edits.
2. `history.py` (including the legacy fallback, which reads `members[]`) labels each season with `owner_label`. `Owner ID` = `Owner Name` = the label.
3. `advanced_history(_v2).py` still compute with the team ID as `Owner ID`, then relabel at merge time. Cached closed years pick up map edits, so these reports need **no cache bump**.
4. `season_rows.owner_initials` reuses `espn_initials`.
5. `scripts/build_owner_map.py` builds or extends the local map from ESPN. It refuses to overwrite an old flat-format file.

### Commit 2: remaining nine places + acquisition reports
- Acquisition reports: apply the map to the `owners` partials at merge time (`prepare_acquisitions`), so cached partials need no bump.
- head_to_head_v2, records_v2, weekly_summary_v2 and weekly_payouts use `owner_label`. head_to_head_v2 keys opponents by label, not account ID, which merges DK.
- The v1 reports get the same one-line change.
- Lambda and script callers pass `owner_map` where they don't already.

### Caches
Wherever possible, labels are applied at merge time, so cached years need no recompute. Only reports whose cached partials key by owner rather than team ID (head_to_head_v2, records_v2) may need a cache-name bump in commit 2. Old keys stay in the bucket.

## Testing
- New `tests/test_owners.py`:
  - a map hit
  - a fallback that uppercases ("ac" → AC)
  - no owners → "??"
  - the co-owner override wins over `owners[0]`
  - `missing_seasons` flags an unmapped team
  - a map without a `seasons` key falls back for every team
- History row test: team 12 with WM in 2015 and CR in 2016 gives 2 people.
- Head-to-head test: two accounts for one label merge into one opponent.
- `make test` and `py_compile lambda_function.py`.
- Real data, run locally (commit 1 verified 2026-12-10: history all-time matches; advanced 2023–25 shows CC 2023, MD 2024, GF 2025): all-time totals match the expected table (CC unchanged at 14 seasons; CR 11 seasons and 2 Sackos; GF 2 seasons; MD 1 season, 2024; WM 1 season). No lowercase initials in any output CSV.

## Self-review
- **Old flat-format maps:** the S3 `owner_map.json` and any other league's local copy are flat (team ID → name), which would be misread. `owner_label` reads only `seasons`, so a flat map falls back to ESPN initials (uppercased) instead of mislabelling.
- **Data loss:** replacing the S3 copy drops the real names it holds. Nothing in code reads them after this change. Upload only with the user's OK; the local file is regenerated.
- The commits are separable: commit 1 fixes the reported bug, and commit 2 fixes capitalization and the DK split.
- Deploy, the S3 config upload and the Lambda re-run are separate steps, each needing an OK.

## Commit 2 results (2026-12-10)
- The acquisition loaders relabel `owners` partials with the map (`relabel_owners`). Draft, waiver and acquisition-mix builders, the Lambda steps and the scripts pass `owner_map`. No cache bump.
- head_to_head_v2 partials are keyed by team ID with `season`, and labelled at merge. Cache renamed to `head_to_head_by_team`.
- records_v2 entries carry `team_id`, labelled at merge. Cache renamed to `records_by_team`.
- Weekly summary v2 and payouts use `espn_initials` (uppercased) without the map. They cover only the current season and recompute rows each run, so there is nothing to merge across seasons. The no-owner label changes from "N/A" to "??".
- The v1 reports use `espn_initials`. owner_habits (v1, on demand) still keys by ESPN account, so DK's two accounts show as two "DK" rows. Left as a known limitation.
- scripts/compare_v2.py will now show label differences between v1 and v2 by design.
- Verified on real data: head-to-head all-time W/L matches history for every owner (CC 109–80, CR 65–88, DK 103–89, GF 7–20, MD 7–7, WM 2–11), with no lowercase labels.
