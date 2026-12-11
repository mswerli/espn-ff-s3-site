# FAAB week-band pricing (panel step 5: F4 + F6)

## Purpose and scope
- **F4.** Waiver pricing is currently `bid × faab_rate` with no intercept. That gives free pickups surplus equal to their full VOR, so pickup volume and K/DST streaming top the leaderboard. Analyst R3 found that bids buy value only in weeks 1–4; after that, value is flat across bid sizes.
  - Fix: run OLS per (season, week band), `expected = a + b·bid`, with bands weeks ≤ 4, 5–9, and 10+. Week 0 preseason adds fall in the first band.
  - The intercept is what a typical free pickup returned at that point in the season. Surplus becomes value above a typical pickup bought at that time and price, and it nets to 0 per season-band.
  - A band with fewer than 2 distinct bids (e.g. pre-FAAB seasons with all $0) is priced at the band mean: `(mean, 0)`.
- **F6 (display only).** Waiver grades gain `K/DST Surplus` and `Other Surplus`, so streaming and skill adds are visible separately.
- **Removed as dead code:** `season_rates`, `no_intercept` and `faab_rates`, along with their tests. Draft pricing already uses `season_fits`.
- **Out of scope:** F5 (the K/D/ST baseline anchor) is skipped. The panel split on it, and with persistence near 0 it changes grades but not decisions. F8 is dropped. Lambda is unchanged.

## Size: S
- `draft_value.py`:
  - `season_fits` becomes a thin wrapper over a generic `ols_fits(rows, key, flat_ok=False)`;
  - `add_surplus(rows, fits, key=season)`;
  - remove `season_rates` and `no_intercept`.
- `waiver_value.py`:
  - `WEEK_BANDS`, `week_band(week)`, `band_key(row)`;
  - `streaming_split(grades, rows)`;
  - remove `faab_rates`;
  - new GRADE_COLUMNS.
- Tests: `test_draft_value.py`, `test_waiver_value.py`.

## Implementation
- `ols_fits(rows, key, flat_ok)`:
  - groups rows by `key(row)` and fits value on bid;
  - with fewer than 2 distinct bids, it returns `(mean, 0.0)` when `flat_ok` is set, and raises otherwise (draft behaviour unchanged).
- `add_surplus` looks up `fits[key(row)]`.
- In the waiver merge: `fits = ols_fits(rows, band_key, flat_ok=True)`, then `add_surplus(rows, fits, key=band_key)`.
- `streaming_split` sums surplus for K and D/ST rows vs all other rows, per (season, owner) and for "All".

## Testing
- `ols_fits`:
  - a flat band returns `(mean, 0)` when `flat_ok`;
  - it raises without `flat_ok`;
  - the exact line is unchanged.
- `week_band`: boundaries 0, 4, 5, 9, 10, 17.
- Waiver merge:
  - surplus nets to 0 per season-band;
  - a $0 pickup at the band mean has surplus 0;
  - the new columns are present.
- `streaming_split`: K + D/ST vs other sums match the total.
- Removed tests: `season_rates`, `no_intercept` and `faab_rates`.
- Real data:
  - waiver surplus sums to about 0 per season-band;
  - report how the Signal counts change;
  - pickup values (VOR) are unchanged.

## Self-review
- The bands are fixed constants taken from R3. They're simple, and they can be tuned later.
- The intercept-only fallback keeps pre-FAAB seasons gradable: value above the average pickup.
- Removing dead pricing code keeps one pricing path.

## Result on real data (2026-12-09)
- Pickup VOR is unchanged (4,389.8). Each season-band nets to 0 (largest absolute sum 0.21).
- Signal counts: 9 Positive before; now 3 Positive and 2 Negative. Every all-time row is Noise.
- **F6 shows the streaming effect directly.** All-time K/DST surplus is positive for 12 of 13 owners, and Other surplus is negative for 12 of 13. The band intercept pools positions, and K/DST pickups beat a typical pickup because the K/DST replacement level sits low. This is the F5 issue: a per-position intercept (or F5) would remove it. Revisit when iterating.
