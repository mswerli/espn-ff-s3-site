# Trade lineup gain (panel step 6: F10)

## Purpose and scope
Net trade VOR ignores roster context. Trading away a surplus WR who wouldn't have started looks like a loss, and validity is near zero (r=0.07). F10 measures what the trade did to each team's best possible lineup instead.

- **Lineup Gain** for one trade side = Σ over that team's counted weeks after the trade of `optimal(actual roster) − optimal(roster with the trade undone)`.
  - "Undone" means the received players are removed and the sent players are added back, with the points they actually scored that week wherever they were rostered.
  - It is hindsight, using actual points, and it uses the best possible lineup, not the lineup the manager set.
  - The result is in fantasy points, so it can be compared with points-for and all-play.
- Lineup slots each week are the team's own non-bench slots that week (QB, RB, WR, TE, RB/WR/TE, D/ST, K, and OP if the league ever uses it). IR players can't start.
- Output: `trade_value.csv` and `trade_manager_grades.csv` gain a `Lineup Gain` column. Net VOR stays.
- **Known limits:**
  - Later moves are kept as they happened. A received player who was later dropped simply stops mattering, while the sent player stays in the counterfactual.
  - A sent player who goes unrostered contributes nothing.
  - Weeks are capped at season end.
- Out of scope: forward-looking trade evaluation (a trade calculator) and Lambda changes.

## Size: M
- `league_reports/season_rows.py`: `roster_snapshots` adds `players: [{player_id, position, slot, points}]` next to `player_ids`. This is additive, so `detect_trades` is unchanged.
- New: `league_reports/lineups.py`, with pure functions:
  - `slot_eligibility(slot)`: "D/ST" is a position, "OP" covers QB/RB/WR/TE, and other names split on "/".
  - `lineup_slots(players)`: a Counter of non-BE/IR slots.
  - `optimal_points(players, slots)`: greedy. Slots are filled in order of fewest eligible positions, each with the best unused eligible player. This is optimal for nested slot sets like this league's.
- `league_reports/reports/trade_value.py`:
  - `lineup_gains(trades, rosters, counted)` → {(season, week, team_id): gain}, where `counted` is the set of (season, week, team) taken from started rows.
  - It is wired into `trade_sides`, `trade_grades` and both column lists.
  - Partials without `players` (old shape) get Lineup Gain = None.
- Tests: new `tests/test_lineups.py`; additions to `tests/test_trade_value.py`.

## Testing
- `slot_eligibility`: RB/WR/TE, D/ST, OP, QB.
- `optimal_points`:
  - the flex takes the best leftover;
  - the dedicated slot is filled first;
  - an empty roster scores 0.
- `lineup_gains`:
  - **Surplus WR traded:** sending a bench WR for a starting RB gives a gain equal to the RB's points minus the replacement RB's points.
  - The sent player's points come from the partner's roster.
  - Weeks before the trade and uncounted weeks are ignored.
- Merge: Lineup Gain present; old-shape partials give None.
- Real data:
  - rerun `scripts/acquisition_mix.py`;
  - check that both sides of each trade aren't forced to sum to 0 (they shouldn't, since a trade can help both teams);
  - report r between Lineup Gain and Net VOR, and between Lineup Gain and the change in all-play (as R6).

## Self-review
- Greedy lineup filling avoids an optimizer dependency and is exact for this slot structure.
- Hindsight on actual points is the honest retrospective measure. A forward-looking version would use the projection layer and is a later iteration.
- The partial shape grows, but the acquisition partials have never been cached in S3, so there's nothing to invalidate.

## Result on real data (2026-12-09)
- All 48 sides have a Lineup Gain. Mix output is unchanged.
- r(Lineup Gain, Net VOR) = 0.53, and the sign agrees on 75% of sides. In 3 of 24 trades both sides gained.
- The surplus case shows up clearly. 2021 CC received Matthew Stafford for Kyle Pitts: Net VOR −4.8, but a Lineup Gain of +161.8, because CC needed a starting QB.
