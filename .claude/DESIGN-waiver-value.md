# Design: waiver value

Phase 5 of the league analytics plan. It builds on `player_value.py`, `draft_value.py` and `transaction_cache.py`.

## Purpose and scope
Rank every waiver and free-agent pickup by **surplus**, then roll pickups up into manager waiver grades for each season and all-time.

- `value` is the started VOR the claiming team got from the player, from the add week until the same team next adds that same player. Bench weeks and other teams' starts don't count, so a drop ends the credit naturally.
- `expected = bid × faab_rate[season]`.
  - `faab_rate` is the league's VOR per FAAB dollar that season, taken over **paid** pickups only.
  - A season with no paid pickups gets a rate of 0.
- `surplus = value − expected`. A $0 pickup's surplus is its whole VOR.
- **Seasons:** every box-score season, 2019+. Waivers don't depend on auction years.
- **Out of scope:**
  - Trades. A player traded away and later re-added still ends the stint correctly through the next add, but trades themselves come in phase 6.
  - Failed bids.
  - The site page.

**Change from the plan:** the plan priced FAAB at the auction rate. FAAB and auction are separate budgets with different scarcity, so this design prices a FAAB dollar at its own league rate. It also works in the snake-draft years 2019–20.

## Size: M, built in two commits
**5a. Shared loader, pure functions and tests**
- New `league_reports/season_rows.py`.
  - It holds `counted_started_rows(league, league_id, year, is_closed_year, bucket)` and `owner_initials(team)`, moved out of `draft_value.compute_draft_value_year` with no behavior change.
  - Draft value now calls it, and phase 6 will too.
- New `league_reports/reports/waiver_value.py`, with these pure functions:
  - `pickups(transactions, season, owners, names)` returns one row per `ADD` item in an `EXECUTED` `WAIVER` or `FREEAGENT` record:
    - `{season, week, team_id, owner, player_id, player, type: "Waiver"|"Free Agent", bid}`;
    - week 0 (preseason) pickups count from week 1.
  - `pickup_values(pickups, vor_rows)`:
    - sums `vor`, started weeks and started points over the claiming team's rows for that season;
    - covers the add week through the week before that team's next add of the same player;
    - position comes from VOR rows, otherwise blank.
  - `faab_rates(pickup_rows)` reuses `draft_value.season_rates` over paid pickups. A season missing from the result gets 0.
  - Surplus reuses `draft_value.add_surplus`, and grades reuse `draft_value.manager_grades`.
- New `tests/test_waiver_value.py`.

**5b. Wiring**
- `compute_waiver_value_year` builds the partial `{started, pickups}`:
  - from `season_rows.counted_started_rows` and `transaction_cache.get_transactions`;
  - names for added players come from `league.player_map`, which also covers players who never started.
- `merge_waiver_value_partials` computes VOR across all seasons, then runs the pure functions. It returns `(pickups_df, grades_df)`.
- `build_waiver_value_v2` (local) and `build_waiver_value_v2_cached` (`report="waiver_value"`).
- **Outputs:**
  - `waiver_pickup_value.csv`: Season, Week, Owner, Player, Position, Type, Bid, Started Weeks, Started Points, VOR, Expected VOR, Surplus, VOR per $. Sorted by surplus, so the top rows are the best pickups and the bottom rows the worst.
  - `waiver_manager_grades.csv`: Season (or `All`), Owner, Pickups, Spent, VOR, Expected VOR, Surplus.
- A `waiver_value` step added to `DEFAULT_STEPS`, a new `scripts/waiver_value.py`, and `.gitignore` entries for the two CSVs.

## Testing plan
New `tests/test_waiver_value.py`, using inline transactions in the trimmed cache shape and VOR rows:
1. `pickups`:
   - keeps `ADD` items only from executed waiver and free-agent records;
   - drops failed bids and `DROP` items;
   - labels the type, and maps owner and name.
2. `pickup_values`:
   - counts only starts on or after the add week, by the claiming team;
   - a re-add by the same team splits the stints with no double counting;
   - a never-started pickup gets value 0.
3. `faab_rates`:
   - computes the paid-only rate;
   - a season with no paid pickups gets 0.
4. Surplus: a $0 pickup's surplus equals its VOR.
5. `merge_waiver_value_partials`:
   - a tiny two-season end-to-end case;
   - no pickups → empty DataFrames that keep their columns.

There are no existing test changes; `test_draft_value.py` must still pass after the move into `season_rows.py`. `make test` must pass.

**Real-data check (5b):**
- Run `scripts/waiver_value.py` for 2019–2026.
- Executed waiver totals must match the cache (2021: 307 / $994).
- Hand-check 2024's top and bottom 5 and the all-time grades.
- Re-run the draft script and confirm `draft_pick_value.csv` is unchanged after the refactor.

## Self-review
- **Scope:** reusing `season_rates`, `add_surplus` and `manager_grades` keeps the new logic to pickup extraction and stint windows.
- **Week alignment:** transactions use ESPN's scoring period and box scores use the matchup period. They are the same for who-dat's one-week matchups, as already noted in the draft design.
- **Rate choice:** with paid-only rates, total surplus across paid pickups is 0 each season, and free adds earn their full VOR. That rewards finding value without spending, which is the skill being measured.
