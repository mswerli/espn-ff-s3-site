# Records: count only completed weeks

Status: approved (2026-12-10)

## Request
The Records tab shows "Least Points: DK, 0.0, 2026 week 14". Week 14 hadn't been played when the Lambda ran, so every team scored 0 and the first one became the all-time low. Only completed weeks should count toward records.

## Cause
`compute_records_year` in `league_reports/reports/records_v2.py` loops over every regular-season week, up to `reg_season_count`. For the open season, that includes the current week (not started or in progress) and any later weeks, all scoring 0. `season_rows.season_box_scores` already skips these weeks; records doesn't.

## Size: XS
- `league_reports/reports/records_v2.py`: in `compute_records_year`, skip weeks at or after the current week when the year is open, matching `season_rows`. Closed years (`year < current_year`) keep every week.
- No cache changes: closed years are cached and unaffected, and the open year is recomputed each run.
- The Most Points and Top Player records also stop counting the in-progress week. Those records are picked up once the week completes.
- v1 `records.py` (not run by the Lambda) is left as is.

## Testing
New test in `tests/test_records.py`: fake league with `current_week=3` and box scores where week 3 is all zeros.
- The Least Points record comes from week 1 or 2, not week 3.
- `get_box_scores` is never called for week 3 or later.
- A closed year (`year < current_year`) still counts every week.

## Self-review
- `max_week` (replay only) keeps its meaning as the stand-in current week, so a replay at week N now counts weeks 1..N-1. No script passes `max_week` to records today.
- Going live needs `make deploy-league` and a Lambda run (`records_v2`), each a separate OK.

## Result (2026-12-10)
- `compute_records_year` stops at the current week for an open season; closed years unchanged.
- `tests/test_records.py`: open-season test failed before the fix; 153 tests pass after.
