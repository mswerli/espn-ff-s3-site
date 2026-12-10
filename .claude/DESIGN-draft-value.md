# Design: auction draft value

Phase 3 of the league analytics plan. It builds on `league_reports/player_value.py` (VOR).

## Purpose and scope
Judge each auction pick and each manager's drafting by **surplus**: how much started VOR the pick returned compared with what its price should buy.

- `value` is the VOR the drafting team got from the player, counting only weeks it started him. Regular season and winners-bracket playoff games count. Consolation games (`LOSERS_CONSOLATION_LADDER`, `WINNERS_CONSOLATION_LADDER`) don't count, toward either value or the baseline.
- `rate[season] = Σ value of all picks / Σ $ spent`. This is the league's VOR per dollar that year.
- `surplus = value − bid × rate`.
  - League surplus sums to 0 each season by construction, so a manager's total reads as above or below league average.
- **Auction seasons only** (any pick with `bid_amount > 0`). For who-dat that is 2021+.
- **Out of scope:**
  - Transactions. A drafted player who is traded away and later reacquired by the same team still counts for that team; phase 6 fixes this.
  - The site page.

## Size: M, built in two commits
- **3a. Pure valuation and tests**
  - New `league_reports/reports/draft_value.py` (functions below)
  - New `tests/test_draft_value.py`
- **3b. Wiring**
  - Per-year compute, cache and merge, in the same file.
  - A `draft_value` step in `lambda_function.py`.
  - New `scripts/draft_value.py`, a local CLI.
  - A real-data check.

## Implementation
**Pure functions** (3a):
- `counted_team_weeks(schedule)` takes ESPN schedule entries and returns `{week: {team_id, ...}}`. A team is counted for a week if its matchup's `playoffTierType` is `NONE` or `WINNERS_BRACKET`.
- `auction_picks(picks)` keeps picks with a bid. It returns `[]` when no pick has a bid (snake year or pre-draft).
- `pick_values(picks, vor_rows)` returns one row per pick:
  - `value` is the sum of `vor` over rows with the same `(season, team_id, player_id)`;
  - it also reports started weeks and started points;
  - an undrafted or never-started player gets value 0.
- `season_rates(pick_rows)` returns `{season: rate}`. It raises `ValueError` if a season has $0 spent.
- `add_surplus(pick_rows, rates)` adds `expected = bid × rate`, `surplus`, and `vor_per_dollar = value / max(bid, 1)`.
- `manager_grades(pick_rows)` returns per-owner rows for each season plus an `All` season.
  - Each row has picks, spent, value, expected and surplus.
  - Rows are sorted by surplus, descending.

**Year partials and merge** (3b):
- `compute_draft_value_year(...)` returns a JSON-safe partial for one year:
  - `started` holds `started_player_weeks` rows, through `get_box_scores` and the same closedness rule as `records_v2`. The rows are filtered to counted team-weeks.
    - The schedule (`view=mMatchupScore`) is fetched once per year; the cached box scores don't keep the playoff tier.
    - Weeks come from the schedule. For the current season, only weeks before `currentMatchupPeriod` are used, so only completed weeks count.
  - `picks` holds `{season, team_id, owner, player_id, player, bid}` from `league.draft`;
  - owner is the initials, the same as the other reports.
- `merge_draft_value_partials(partials)`:
  - concatenates `started` across every year;
  - runs `replacement_levels` and then `add_vor` once over all of it, because the rolling window needs earlier seasons;
  - then runs the pure functions above.
- `build_draft_value_v2_cached(...)` loops over `year_range(config, "box_score")` with `get_or_compute_year(report="draft_value")`. Years 2019 and 2020 contribute baseline weeks only.
- **Outputs:**
  - `draft_pick_value.csv`: Season, Owner, Player, Position, Bid, Started Weeks, Started Points, VOR, Expected VOR, Surplus, VOR per $
  - `draft_manager_grades.csv`: Season (or `All`), Owner, Picks, Spent, VOR, Expected VOR, Surplus
- `lambda_function.py`: register a `draft_value` step and its label, and **add it to `DEFAULT_STEPS`**.
  - This differs from the plan. Pick values change every week as players score.
  - Closed years come from the cache, so a weekly run only fetches the current season.

## Testing plan
`tests/test_draft_value.py` uses inline picks (`SimpleNamespace`) and VOR rows:
0. `counted_team_weeks`: keeps regular season and winners bracket, and drops both consolation tiers.
1. `auction_picks`:
   - drops snake picks with bid 0 or `None`;
   - returns `[]` for an empty draft.
2. `pick_values`:
   - sums only the drafting team's started VOR for that season;
   - ignores the same player on another team or in another season;
   - a never-started pick gets 0.
3. `season_rates`:
   - computes the rate correctly;
   - $0 spent → `ValueError`.
4. `add_surplus`:
   - computes expected and surplus correctly, and surplus sums to 0 per season;
   - a $0 or $1 bid uses the $1 floor for VOR per dollar.
5. `manager_grades`:
   - aggregates per season and `All`;
   - is sorted by surplus.
6. `merge_draft_value_partials`:
   - two tiny year partials (a snake year and an auction year) give pick rows only for the auction year;
   - the empty-draft case returns empty DataFrames that keep their columns (DESIGN §15f).

There are no existing test changes. `make test` must pass.

**Real-data check (3b):**
- Run `scripts/draft_value.py` locally for 2019–2025.
- Hand-check the top and bottom 5 picks and the manager grades for 2024.

## Self-review
- **Caching:** caching started rows rather than finished VOR keeps each year's partial independent. VOR is recomputed at merge time, which is cheap at about 15k rows.
- **Playoffs count, consolation doesn't** (user decision). Tiers come from one schedule call per year, which avoids re-fetching cached box scores.
- **Multi-week playoff matchups:** if the league ever used one, `box_scores(period)` would combine the weeks. Check this during the 3b real-data run.
- **Keepers:** none were observed, since every pick in 2021–25 had a bid. Keeper picks would be valued at their bid, like any other pick.
- **The trade-back edge case** is rare and is fixed properly once transactions exist (phase 6).
