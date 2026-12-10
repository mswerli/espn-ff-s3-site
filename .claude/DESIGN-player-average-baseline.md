# Design: player-average replacement baseline

A follow-up to `DESIGN-player-value.md`.

## Purpose and scope
The VOR baseline is currently the 25th percentile of **weekly** started scores. That measures "a bad week", not "a replacement-level player", so high-variance positions get inflated. On 2019–2026 data, an average started K earns 3.3 VOR a week and D/ST 4.8, against roughly 6 for RB and WR.

The new baseline, for every position, is the **25th percentile of players' average started score**, taken over the same window:
- the trailing 17 prior completed weeks, crossing seasons;
- the same first-season fallback for the first `min_weeks` weeks.

Measured on real data, average weekly VOR becomes K 1.3, D/ST 1.6, TE 2.7, WR 3.2, QB 3.5 and RB 3.8.

Out of scope: per-position percentiles, and any change to the draft or waiver logic. Those reports only consume VOR.

## Size: XS
- `league_reports/player_value.py`
- `tests/test_player_value.py`
- `DESIGN-player-value.md` (one line pointing here)

## Implementation
- `_levels_by_position(rows, pct, min_starts)`:
  - groups the window's rows by `(position, player_id)` and averages each player's points;
  - keeps players with at least `min_starts` starts in the window;
  - if no player at a position qualifies, it uses all of that position's players instead;
  - returns `percentile(averages, pct)` per position.
- `replacement_levels(rows, pct=0.25, window_weeks=17, min_weeks=4, min_starts=3)` passes `min_starts` through. Nothing else changes.
- **Why `min_starts=3`:** one-off spot starts give noisy averages that would drag the 25th percentile around. Three starts matches the measurement above.

## Testing plan
Update `tests/test_player_value.py`:
- **Existing window tests:** the rolling-window, cold-start and empty-input tests stay. Their fixtures give one player per position, where the player average equals the old answer, so I'll switch them to two distinct players. That way they actually exercise averaging across players.
- **New test, averaging:** two players with equal averages but very different week-to-week variance produce the same level. The weekly method would have given a lower one.
- **New test, `min_starts`:** a 1-start outlier is excluded when other players qualify. When nobody qualifies, the level falls back to all players.

The draft and waiver tests use their own hand-set VOR or go through `replacement_levels` with simple fixtures. They must still pass, and I'll update any expected value that moves. `make test` must pass.

**Real-data check:**
- Re-run `scripts/draft_value.py` and `scripts/waiver_value.py`.
- Average weekly VOR per position should match the numbers above.
- Kickers should drop out of the top 5 lists.
- Surplus should still net to 0 per draft season.

## Self-review
- **Scope:** a change inside one private function plus one parameter; all callers stay the same.
- **Unweighted player averages** reflect "a typical replacement player". Weighting by starts would pull the baseline back toward the weekly distribution.
- **Re-cached data:** the S3 cache stores started rows, not VOR, so closed-year caches stay valid and no re-cache is needed.
