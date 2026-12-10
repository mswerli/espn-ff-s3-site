# Player projections (panel step 4: projection layer + F9)

## Purpose and scope
Descriptive VOR doesn't predict well. A player's recent VOR per start carries forward only partly, and how much depends on position and sample size (analyst R2, 2019–2025). This step adds a cheap projection layer so waiver decisions rank players by shrunk VOR per start instead of recent points.

- **Projection.** Projected VOR per start = reliability(position, k) × mean VOR over the last k starts, with k ≤ 8.
  - VOR is already relative to replacement, so shrinking toward 0 means shrinking toward replacement.
  - Reliability values are R2's slopes, clamped to ≥ 0, using the largest measured k ≤ starts:

    | Position | k=1 | k=2 | k=4 | k=8 |
    |---|---|---|---|---|
    | RB | .13 | .23 | .37 | .46 |
    | WR | .04 | .09 | .21 | .44 |
    | TE | .11 | .20 | .28 | .41 |
    | QB | .03 | .06 | .17 | .18 |
    | K | 0 | 0 | 0 | 0 |
    | D/ST | .06 | .12 | .17 | .17 |

  - D/ST k=8 was negative on n=10, so it uses the k=4 value.
  - These are constants, not refit each run. A refit can come later.
- **`player_projections.csv` (the waiver tool).** It covers the current season, one row per player started at least once this season by anyone. Columns:
  - Player, Position;
  - Rostered By: the owner on the latest roster snapshot, else "Available";
  - Starts, Last Start Week, Recent VOR per Start (last ≤ 8 starts), Reliability, Projected VOR per Start.
  - Sorted by projected value, descending.
- **F9.** `draft_pick_value.csv` and `waiver_pickup_value.csv` gain two columns: `VOR per Start`, and `Projected VOR per Start` (the stint's per-start VOR shrunk by the same reliability, using its start count).
- **Out of scope:**
  - Players never started this season (no data).
  - Lambda: new CSVs are script-only.
  - Refitting the reliability table.

## Size: S–M, one commit
- New: `league_reports/projection.py` (pure functions) and `league_reports/reports/player_projections.py` (merge).
- New: `scripts/player_projections.py`.
- Modified: `draft_value.py` and `waiver_value.py` (two columns each), `.gitignore`.
- Tests: new `tests/test_projection.py`; small asserts added to the draft and waiver merge tests.

## Implementation
- `projection.py`:
  - `RELIABILITY`, `MAX_STARTS = 8`.
  - `reliability(position, starts)`: 0 for unknown positions or no starts.
  - `shrunk_per_start(value, starts, position)`: returns `(per_start, projected)`, or `(None, None)` with no starts.
- `reports/player_projections.py`:
  - `player_projections(tagged_rows, season, latest_rosters, owners, names)` groups the season's rows by player in week order, takes the last ≤ 8, and uses `shrunk_per_start`.
  - `merge_player_projections_partials(partials, season)` reuses `prepare_acquisitions` for VOR (so the rolling window spans the prior season) and the latest week's `rosters`.
- `scripts/player_projections.py` loads acquisition partials for `[current − 1, current]` and writes the CSV.
- `draft_value.py` / `waiver_value.py` add the two F9 columns via `shrunk_per_start`.

## Testing
- `reliability`:
  - picks the largest measured k (k=3 → the k=2 value, k=20 → the k=8 value);
  - unknown position → 0;
  - 0 starts → 0.
- `shrunk_per_start`: arithmetic; no starts → `(None, None)`.
- `player_projections`:
  - uses only the last 8 starts;
  - Available vs rostered, by the latest snapshot;
  - ignores other seasons;
  - sorted descending.
- The merge tests check the new columns exist; empty input keeps the columns.
- Real data: run the script for 2026 and sanity-check that the top of the list is RB/WR with many starts, and that K is at 0.

## Self-review
Constants keep this simple and explainable. Their weakness is that they're fit on 2019–2025 started weeks only (survivor bias, noted by the analyst). "Available" relies on the latest box-score roster, which is accurate as of the last completed week.
