# Grade noise labels (panel step 2: F7 + trade relabel)

## Purpose and scope
The panel found manager grades are mostly luck: persistence is .07–.22 and most confidence intervals include 0. Readers should be able to tell signal from noise.

- **Draft and waiver manager grades** gain two columns:
  - `Avg Surplus`: surplus ÷ picks (or pickups).
  - `Signal`: Positive / Negative when |Surplus| ≥ 2·SE, else Noise. SE = SD × √n.
    - SD is the league-wide sample SD of per-acquisition surplus for that season. "All" rows use the SD over every acquisition.
    - n is the owner's count.
    - A league SD is used because an owner's own 14 picks give an unstable SD.
- **Trades:** net trade VOR has no validity (r=0.07 with the change in all-play, sign disagrees 55%). So trade output becomes a log, not a leaderboard:
  - trade grades are sorted by Season, Owner instead of best Net first;
  - the docstrings and DESIGN-trade-value.md say "log, not a grade".
  - Dropping `trade_manager_grades.csv` needs a Lambda step change. That is held back until Lambda work resumes.
- Out of scope: F9 VOR/start, pricing (F3), and any site page.

Preview on current data:
- Draft: 4 of 79 grade rows clear the bar, and 0 of 13 all-time rows.
- Waiver: 9 of 99 rows, including 2 all-time (DW, AK).

## Size: S
Touches:
- `league_reports/reports/draft_value.py`: new `add_signal`, plus the GRADE_COLUMNS and merge output.
- `league_reports/reports/waiver_value.py`: the same columns.
- `league_reports/reports/trade_value.py`: grade sort order and docstring.
- `tests/test_draft_value.py`, `tests/test_waiver_value.py`, `tests/test_trade_value.py`
- `.claude/DESIGN-trade-value.md`

## Implementation
- `draft_value.py`:
  - `surplus_sds(rows)`: {season: sample SD of surplus}, plus "All". Uses `statistics.stdev` (stdlib). A season with fewer than 2 rows gets None.
  - `add_signal(grades, sds)`: adds `avg_surplus` and `signal` to each grade. With no SD (None), the signal is Noise.
  - `merge_draft_value_partials` applies both. GRADE_COLUMNS gains "Avg Surplus" and "Signal".
- `waiver_value.py` reuses both functions. Its GRADE_COLUMNS gains the same two columns.
- `trade_value.py`:
  - `trade_grades` sorts by (season as string, owner).
  - The module docstring says trade VOR is a descriptive log, with the evidence.
- The CSV column order stays the same, with the new columns appended. Lambda is unchanged.

## Testing
- **New tests:**
  - `surplus_sds`: per season and "All"; a single-row season gives None.
  - `add_signal`: Positive, Negative, Noise at the 2·SE boundary; Noise when the SD is None; avg = surplus / n.
- **Updated tests:**
  - The draft and waiver merge tests assert that the new columns exist.
  - The trade grades test asserts Season/Owner order instead of Net order.
- **Real data:** rerun the scripts and check that the flagged counts match the preview (4/79 draft, 9/99 waiver). Only grade and trade-grade CSVs change.

## Self-review
- The 2·SE rule matches the statistician's proposal. It's simple and doesn't need a bootstrap, which the fantasy expert preferred.
- Using the league SD rather than the owner's own SD trades a little accuracy for stability. That's acceptable at n≈14.
- The trade change is deliberately small because Lambda is frozen. The real fix is F10.
