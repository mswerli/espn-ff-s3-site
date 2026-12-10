# Design: trade value (phase 6b)

Builds on 6a: `detect_trades`, `acquisition_events`, `tag_sources` and the `acquisition_mix` partials.

## Purpose and scope
Score each detected trade from both sides, and grade managers on trading for each season and all-time.

For each trade and each side (team T):
- **VOR received:** started VOR that T got from the players it received.
  - Counted from the trade week until T next acquires that player again (a re-add or trade-back starts a new stint).
  - This uses the same started-only, counted-weeks rule as every other report.
- **VOR sent:** the other side's VOR received.
- **Net = received − sent.** The two sides of a trade sum to 0.

Two rows per trade (one per side) in `trade_value.csv`, plus `trade_manager_grades.csv`.

**Out of scope:**
- Valuing the counterfactual (see Known limitation).
- The site page.

## Known limitation, noted for later
**Trading from surplus:** a manager with more good WRs than lineup spots may trade one away for a player they can actually start.
- By net VOR, they can look like they "lost": the WR scores for the other team, and that counts as VOR sent.
- But they gave up little they would have used, and gained a starter.
- **Already partly handled:** started-only VOR only credits the receiver in weeks it actually starts the player. **VOR received** is shown on its own column, so "gained playable value" is visible even when net is negative.
- **A fuller fix (future):** measure "sent" as what the sender would have started. One proxy is the sent players' started share on the sender's roster before the trade. This is not built now.

## Size: S–M, built in two commits
**6b-1. Pure functions and tests**
- `league_reports/acquisitions.py`: `tag_sources` also adds `acquired_week`, the week of the event that sets the source. Existing callers ignore the extra field.
- New `league_reports/reports/trade_value.py`:
  - `trade_sides(trades, tagged_vor_rows, owners, names)` returns one row per side:
    - `{season, week, owner, partner, received: [names], sent: [names], vor_received, vor_sent, net}`;
    - received VOR is the sum of tagged rows with `source == "Trade"`, the same team, player and season, and `acquired_week == trade week`.
  - `trade_grades(sides)` returns per-owner rows for each season plus `All`: trades, VOR received, VOR sent and net, ordered by season then owner (see Validity).
- **Names:** the `acquisition_mix` partial gains `names: [{player_id, name}]` for every rostered player that season, from `league.player_map`.
  - Nothing is deployed yet, so no S3 cache exists to invalidate.
- New `tests/test_trade_value.py`; small additions to `tests/test_acquisitions.py`.

**6b-2. Wiring**
- Split `acquisition_mix.py` so the partials are loaded once:
  - `load_acquisition_partials(...)` (local) and `load_acquisition_partials_cached(...)` (Lambda, `report="acquisition_mix"`);
  - `merge_acquisition_mix_partials` is unchanged;
  - new `merge_trade_value_partials(partials)` returns `(sides_df, grades_df)`.
- The Lambda `acquisition_mix` step loads the partials once and writes all three CSVs, so the current season isn't fetched twice. Its label becomes "Points by acquisition source / trade value".
- `scripts/acquisition_mix.py` writes all three CSVs, and `.gitignore` gets `trade_value.csv` and `trade_manager_grades.csv`.
- **Outputs:**
  - `trade_value.csv`: Season, Week, Owner, Partner, Received, Sent, VOR Received, VOR Sent, Net
  - `trade_manager_grades.csv`: Season (or `All`), Owner, Trades, VOR Received, VOR Sent, Net

## Testing plan
1. `tag_sources`: `acquired_week` is set from the matching event and is `None` for `Other`.
2. `trade_sides`:
   - a 1-for-1 trade gives two rows whose nets mirror each other, with each side's received equal to the other's sent;
   - only starts by the receiver count, and only from the trade week;
   - a trade-back ends the first stint, so the second trade gets only the later weeks;
   - a 2-for-1 trade lists the player names on each side.
3. `trade_grades`: per-season and `All` totals; ordered by season then owner.
4. `merge_trade_value_partials`:
   - a tiny end-to-end case;
   - no trades → empty DataFrames that keep their columns.

The existing tests pass unchanged, apart from the added `acquired_week` field. `make test` must pass.

**Real-data check:**
- Re-run the script.
- `team_acquisition_mix.csv` should be byte-identical.
- List 2024's trades, including the preseason ones, and hand-check one.
- Net should sum to 0 per trade.

## Self-review
- **Scope:** `acquired_week` reuses 6a's attribution, so there is no new stint logic. The trade value is just a filter and a sum over tagged rows.
- **One load for two reports** avoids duplicate ESPN calls and a second cache.
- **The surplus caveat** is recorded above and reflected in the output columns; the fuller fix is deferred, per the user.

## Validity (panel round 3, 2026-12-09)
Net trade VOR is a descriptive log, not a grade:
- r=0.07 with the change in a team's all-play record after the trade;
- the sign disagrees 55% of the time.

Trade grades are therefore ordered by season and owner, not ranked. `trade_manager_grades.csv` should be dropped when Lambda steps are next changed. F10 (marginal lineup value, which needs bench points) is the real fix.
