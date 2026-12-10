# Injury tally: weeks lost per team

**Status: scrapped (2026-12-10).** Kept for the spike findings: ESPN has no weekly injury designations.

## Request
A local script (not Lambda or site) that tallies injuries per team-season:
- An injury counts toward a team if the player is on its roster when he is designated injured.
- Weeks lost count from that week until he plays again or the season ends.
- If the team drops him while injured (e.g. season-ending IR), the remaining weeks still count toward that team.
For fun, alongside the luck labels.

## Size: M
The box score cache has no injury or played flag, so this adds a per-player weekly played/missed fetch.

## Spike results (2026-12-10, read-only)
Scripts: scratchpad `inj_spike.py`, `inj_spike2.py`, `inj_spike3.py`.
- **ESPN injury status is a single snapshot, not weekly.** In 2021, 2023, 2025 and 2026 (weeks 3, 8, 13), no player's `injuryStatus` changed between weeks. That holds in both `mRoster` and box scores. Burrow 2023 reads QUESTIONABLE in every week. Historical designations are not available.
- **The IR slot exists only in 2025+** (1 slot). Earlier seasons have no IR slot, so IR placement can't be used across seasons.
- **"Did not play" is available per week, for any player.**
  - `league.player_info(playerId)` returns per-week stats.
  - A week entry with an empty stat breakdown means he did not play.
  - A missing week entry means a bye.
  - Checked: Saquon 2023 missed weeks 3–5 with a bye in week 13; Burrow 2023 missed weeks 12–18 with a bye in week 7. Both are correct.
  - This works whether or not the player is rostered, so weeks after a drop are visible.
- Box score `active_status` is noisier: 3 rows read "bye" despite having an opponent, and 6 read "active" in a bye week. Use `player_info` instead.
- **What is not possible:** telling an injury apart from a healthy scratch, a suspension, a benched QB or a holdout. The data only says he did not play.

## Definitions
- **Missed** at week w: he has a non-bye week with no stats (per `player_info`). Since injury designations are not available, the report is called "weeks missed".
- **Injury spell:** consecutive missed non-bye weeks, owned by the team holding him in the first week.
- **Weeks missed:** spell length. It ends at the first week he plays again, or at the last counted week of the season (playoffs included, consolation excluded, same as VOR).
- **Dropped while missing:** the spell continues to the original team after the drop and ends when he next plays (visible from `player_info`), or at season end.
- **Points lost (optional column):** weeks lost × the player's average points per start that season before the injury.

## Implementation
- `league_reports/injuries.py`, pure functions:
  - `player_weeks(rosters)` → {(season, player_id): {week: (team, status, played)}}
  - `injury_spells(player_weeks, drops, last_week)` → spells with team, start, end, weeks lost
  - `injury_tally(spells, owners)` → rows per team-season
- `league_reports/reports/injuries.py`: merge partials into `injury_tally.csv` (Season, Owner, Injuries, Weeks Lost, Starter Weeks Lost) and `injury_spells.csv` (one row per spell).
- `scripts/injuries.py`: loads the acquisition partials and writes both CSVs.
- A per-season cache of each rostered player's played/missed/bye weeks, built from batched `player_info` calls and stored like the transactions cache. Writing it to S3 needs your OK; a local-only run needs no writes.

## Testing
- New `tests/test_injuries.py` with tiny inline rosters:
  - one spell on one roster
  - a spell continued past a drop
  - a spell ending when the player returns on another team
  - bye weeks not counted
  - a spell capped at season end
  - an empty input

## Self-review
- "Did not play" also catches healthy scratches and suspensions, so the report says "weeks missed", not "injuries".
- Ownership by "roster at first injured week" is the user's rule. A player traded while injured stays with the original team.
- Scope: M. The new per-player fetch is about 200–300 players per season, batched.
