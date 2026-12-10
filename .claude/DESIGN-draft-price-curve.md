# Draft price curve (panel step 3: F3 + price-curve report)

## Purpose and scope
- **F3, intercept pricing.** Draft expected VOR is currently `bid × rate`, with rate = ΣVOR/Σbid per season and no intercept. That overprices stars and underprices $1 picks: a $1 pick returns about 4 VOR, not about 1.
  - Fix: fit a per-season OLS, `expected = a + b·bid`. Surplus = VOR − expected, which still nets to 0 per season because OLS residuals sum to 0.
  - This changes `Expected VOR`, `Surplus` and the grade `Signal` in the draft CSVs. Columns are unchanged.
- **Price-curve report (draft strategy tool).** Pool every closed auction season and group picks by position × bid tier ($1, $2–5, $6–15, $16–30, $31+). Each cell answers "what does this money buy at this position, and do we overpay?"
  - Output is `draft_price_curve.csv`, plus a small per-season fit table, `draft_price_fits.csv`.
  - Both are written only by `scripts/draft_value.py` for now. They reach Lambda/S3 when Lambda work resumes.
- **Out of scope:**
  - Waiver/FAAB pricing (F4). Waiver keeps no-intercept pricing, and its output is unchanged.
  - `lambda_function.py`. Builder signatures are unchanged.
  - Nomination timing (follow-up, see below), and any site page.

## Size: M, as two commits
1. **F3 pricing (S).** `draft_value.py` and `waiver_value.py` (one line), plus tests.
2. **Price curve and fit CSVs (S).** `draft_value.py`, `scripts/draft_value.py`, plus tests.

Files touched:
- `league_reports/reports/draft_value.py`
- `league_reports/reports/waiver_value.py`: one call site only.
- `scripts/draft_value.py`
- `tests/test_draft_value.py`, `tests/test_waiver_value.py`
- `.claude/DESIGN-draft-value.md`: one line pointing at this doc for pricing.

## Implementation

### Commit 1: F3
In `draft_value.py`:
- `season_fits(pick_rows)` returns `{season: (a, b)}` from `statistics.linear_regression(bids, values)`.
  - The project runs Python 3.11 locally and in Lambda, so the function is available. No new dependency.
  - It raises `ValueError(f"cannot price {season}")` when a season has fewer than 2 picks or every bid is the same, which mirrors `season_rates`.
- `add_surplus(rows, fits)` now takes `{season: (a, b)}` and computes `expected = a + b * bid`.
- `no_intercept(rates)` returns `{s: (0.0, r)}`. This lets waiver keep its current pricing through the shared `add_surplus`.
- `merge_draft_value_partials` uses `add_surplus(rows, season_fits(rows))`.
  - The row building (auction picks, owners, `pick_values`, surplus) moves into `priced_picks(partials)`, so commit 2 can reuse it.
- `season_rates` stays, because waiver's `faab_rates` uses it.

In `waiver_value.py`: `add_surplus(rows, no_intercept(faab_rates(rows)))`. The output is byte-identical.

**Why not pool the slope?** Per-season fits on the current CSV for 2021–2025 are stable:
- n = 140–180 picks per season;
- a = 2.8–4.8;
- b = 1.06–1.31, against a pooled b of 1.17.

No season is thin enough to need pooling, and a pooled slope adds a second code path. If a future season is degenerate, `season_fits` raises instead of guessing. Pooling can be added then. (Background: [simple linear regression](https://en.wikipedia.org/wiki/Simple_linear_regression).)

### Commit 2: price curve
In `draft_value.py`:
- `TIERS = [(1, "$1"), (5, "$2-5"), (15, "$6-15"), (30, "$16-30"), (math.inf, "$31+")]`. `bid_tier(bid)` returns the first label whose upper bound is ≥ bid.
- Two bust rates (user, 2026-12-09), instead of one combined rule: share with `value <= 0`, and share with `started_weeks < 8`.
- `price_curve(rows)` returns one dict per (position, tier), with:
  - `picks`: n;
  - `mean`, `median`, `p25`, `p75` of VOR. The quartiles use `statistics.quantiles(n=4, method="inclusive")`, and a single-pick cell uses its value for every quartile;
  - `no_value_rate` and `short_rate`;
  - `mean_residual` (mean surplus) and `residual_se` (stdev/√n, None when n < 2);
  - `seasons_pos` / `seasons_neg`: the number of seasons whose mean residual in the cell is > 0 or < 0. Seasons with no pick in the cell aren't counted.
  - Cells are sorted by position, then tier order.
- `merge_draft_price_partials(partials, closed_before=None)` returns `(curve_df, fits_df)`.
  - It calls `priced_picks(partials)`, so residuals come from each season's own fit.
  - It keeps seasons `< closed_before` for the curve. An in-progress season has too few weeks and would drag VOR down.
  - `fits_df` has one row per season: Season, Picks, Spent, Intercept, Slope. It includes the current season, labelled by Season, so you can see it.
  - Empty input returns empty frames with the right columns.
- CURVE_COLUMNS: Position, Tier, Picks, Mean VOR, Median VOR, P25 VOR, P75 VOR, VOR <= 0 %, < 8 Starts %, Mean Residual, Residual SE, Seasons +, Seasons −.

In `scripts/draft_value.py`:
- Load the partials once with `load_acquisition_partials`.
- Call `merge_draft_value_partials` and `merge_draft_price_partials(partials, closed_before=current_year)`.
- Write all four CSVs.
- This avoids a second ESPN pull. `build_draft_value_v2(_cached)` is unchanged for Lambda.

### Nomination timing: follow-up, not step 3
- `league.draft` order is nomination order, but the draft entries in the acquisition partials don't record it.
- Adding a `pick_index` field changes the partial shape. Closed seasons are cached forever in S3, so they would need a cache rebuild, which is an S3 action that needs your approval.
- The signal is n ≈ 64 per side and noisy, and "first or later half of the tier's nominations" still needs a precise definition.
- Proposed follow-up: add `pick_index` to the partials and rebuild the cache, then add a Nominated Early/Late split to the $31+ rows.

## Testing
**New tests**, inline fixtures as today:
- `season_fits`:
  - exact a and b on points that lie on a line (e.g. bid 1, 11, 21 → VOR 5, 15, 25 gives a = 4, b = 1);
  - raises ValueError for a single-pick season and for a season where every bid is the same.
- `add_surplus` with fits: surplus sums to 0 per season on a 3+ pick fixture, and the intercept is applied.
- `no_intercept`: matches the old `bid × rate` result.
- `bid_tier`: boundaries 1, 2, 5, 6, 15, 16, 30, 31.
- Bust rates: VOR ≤ 0 and < 8 starts are counted independently (a pick can be in both).
- `price_curve`:
  - n, mean, median and quartiles on a small cell;
  - SE is None for a single pick;
  - seasons +/− counts, including a season missing from the cell.
- `merge_draft_price_partials`:
  - `closed_before` drops the current season from the curve but not from the fits;
  - empty input keeps the columns.

**Updated tests:**
- `test_add_surplus_sums_to_zero_and_floors_dollar`: pass fits instead of rates.
- `test_merge_values_only_auction_years`: needs a third pick. With two picks the line fits exactly, every surplus is about 0, and the Player order becomes a float tie.
- `test_waiver_value.py`: the `add_surplus(rows, faab_rates(rows))` call becomes `no_intercept(...)`. The assertions are unchanged.
- `test_season_rates*` stay as they are.

**Real data (local run):**
- `waiver_pickup_value.csv` and `waiver_manager_grades.csv` are byte-identical.
- Draft surplus sums to about 0 per season.
- Sanity check on 2021–2025, computed from the current `draft_pick_value.csv`:

  | Check | Expected | Analyst's target |
  |---|---|---|
  | Per-season a | 2.8–4.8 | 3.1–5.0 |
  | Per-season b | 1.06–1.31 | 0.98–1.21 |
  | TE $16–30 residual | ≈ −16 ± 8 | −17.8 ± 7.6 |
  | D/ST $1 residual | ≈ +3.0 ± 2.3, positive in 5 of 5 seasons | +4.8 ± 2.3 |
  | RB and WR $31+ residual | ≈ 0 | ≈ 0 |

  The small gaps from the analyst's figures are likely because the analyst's numbers predate the F1 credit fix.

## Self-review
- **Scope** is M only because of the second CSV. Splitting it into two commits keeps each one S and green on its own. Nomination timing is deferred, so step 3 doesn't need a cache rebuild.
- **Composable functions.** `season_fits`, `bid_tier` and `price_curve` are small and pure. `priced_picks` stops the two merges from duplicating each other. Only the stdlib `statistics` module is added.
- **Waiver** stays on no-intercept pricing through `no_intercept`, so F4 becomes a one-line switch to `season_fits` later.
- **Risks:**
  - Some cells are tiny (D/ST $16–30 has n = 1). The CSV shows Picks and SE rather than hiding cells, so readers can judge.
  - Grade signals will shift a little under the new pricing. That is expected; check the counts on the rerun.
  - `closed_before=current_year` excludes the latest season even after it ends, until the config year rolls over. That is acceptable, and it matches how the analyst ran 5 seasons.
- **Lambda** is unchanged. The new CSVs need a later Lambda step, `build_draft_price_curve_cached`, when Lambda work resumes.
