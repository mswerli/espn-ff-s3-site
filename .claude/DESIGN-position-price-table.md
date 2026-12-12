# Design: Position price table

Status: built (approved 2026-12-12: pooled closed seasons)
Branch: position-price-table

## Goal
Show, for each position, what the league's draft market buys:
- Baseline: the replacement level, in points per start
- Expected VOR at $1
- Expected VOR per extra $

The table is built by the Lambda's draft_value step and by a local script. It is shown with the VOR explanation on the Acquisitions page.

## Scope
- Size: S
- Pooled over closed auction seasons (2021 through current - 1). The in-progress season is left out because its VOR is still accumulating.
- One row per position (QB, RB, WR, TE, K, D/ST), plus an All row.
- Columns: Position, Picks, Baseline, Expected VOR at $1, Expected VOR per Extra $.
- Not in scope: re-pricing Surplus per position. Expected VOR stays a per-season fit across all positions.

## Implementation
- `league_reports/reports/draft_value.py`
  - `position_prices(pick_rows, levels, seasons)`: pure function.
    - Fits VOR on bid per position, reusing `ols_fits(..., flat_ok=True)`.
    - Expected VOR at $1 is a + b. Per extra $ is b.
    - Baseline is the mean of `levels[(season, week, pos)]` over the given seasons.
    - The All row uses the pooled fit, with no baseline.
  - `merge_position_price_partials(partials, closed_before)` returns a DataFrame with `POSITION_PRICE_COLUMNS`. It is empty when there are no closed auction seasons.
- `lambda_function.py`: `_step_draft_value` loads the cached partials once and uploads draft_pick_value.csv and position_prices.csv.
- `template.yaml`: add position_prices.csv to PutObject (14 files).
- `Makefile`: add position_prices.csv to PREVIEW_DATA_FILES.
- `scripts/position_prices.py`: thin CLI that writes position_prices.csv to the project root, following the scripts/drop_value.py pattern.
- `site/analytics/index.html`, `site/js/analytics.js`: a small table titled "What a draft dollar buys (2021–2025)".
  - It sits inside the intro card, after the intro paragraph and before `<details>`.
  - One added line in the details section explains the three columns, and that K and D/ST slopes are noise because nearly all of their bids are $1–2.
  - The table is unaffected by the type, season and team filters.

## Testing
- `tests/test_draft_value.py`:
  - `position_prices` with a tiny fixture: hand-checkable slope and intercept, the baseline mean, the All row, and a flat group (one distinct bid) getting slope 0.
  - `merge_position_price_partials` excludes the open season and returns an empty frame with no auction picks.
- `tests/test_lambda_uploads.py`: already checks that every upload is in the template ARNs. It will fail if the IAM entry is missed.
- Manual:
  - Run the script and compare against the scratchpad numbers (QB 1.50 / 10.5, RB 1.26 / 2.8, and so on).
  - Run a headless check of the page in preview.

## Review
- Reuses ols_fits, replacement_levels and the cached partials. There is no extra ESPN or S3 cost beyond one small CSV.
- The table's season span is shown in its title, which is built from the data's seasons, so it moves forward when a season closes.

## Result
- The Lambda path is `build_draft_reports_v2_cached`, which replaces `build_draft_value_v2_cached`. It loads the partials once and returns the picks and position prices DataFrames.
- `make test`: 164 passed, including 3 new tests.
- `scripts/position_prices.py` against who-dat 2021-2025 matches the scratchpad numbers. QB 17.1 / 10.5 / 1.50, RB 10.0 / 2.7 / 1.26, All 5.0 / 1.18.
- Headless preview check: the table renders with the title "(2021-2025)", 7 rows, and no load errors. The main table is unaffected.
- Not yet deployed or published.

## Quick fixes

### QF-1: Move the table into the collapsible section
- Date: 2026-12-12
- Request: The table in the intro card looked cluttered. Move it into "How the numbers are calculated", under its explanation paragraph.
- Scope: in scope (layout only: same files, data and Lambda; about 10 lines)
- Files: site/analytics/index.html, site/js/analytics.js
- Result: done. Tests pass (164). Headless preview: when the section is opened, the table renders under its paragraph with the title "(2021-2025)" and no load errors. When it is closed, the intro card shows only the intro and the filters.
