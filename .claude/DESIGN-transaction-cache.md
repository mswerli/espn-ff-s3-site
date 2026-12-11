# Design: transactions cache

Phase 4 of the league analytics plan. It feeds phase 5 (waiver value) and phase 6 (acquisition source and trades).

## Purpose and scope
Cache each season's waiver and free-agent transactions, with FAAB bids, from ESPN's `mTransactions2` view, trimmed to what the analytics need.

- Key: `s3://<bucket>/leagues/<id>/raw/<year>/transactions.json`.
- Closed years are cached forever; the current year is always refetched.

**Spike findings that shape the scope** (2025, verified 2026-12-09):
- **Waiver and free-agent records are reliable.**
  - Each record has `type` (`WAIVER` or `FREEAGENT`), `status`, `bidAmount`, `teamId`, `scoringPeriodId` and `items`.
  - `items` holds the `ADD` and `DROP` entries: `playerId`, `fromTeamId`, `toTeamId`, with team 0 meaning free agency.
  - Weekly calls (`scoringPeriodId` 0–18) don't return duplicate ids.
- **Trades are not reliable.**
  - Of 10 `TRADE_ACCEPT` records, only 2 carry their players.
  - Most `relatedTransactionId` proposals aren't returned at all.
  - **Proposal for phase 6:** detect trades from week-to-week roster changes in the box-score cache (full rosters, bench included). A player who moves from team A to team B with no matching waiver or free-agent add is a trade.
- **Out of scope:**
  - Trade detection (phase 6).
  - Any report or Lambda step. Nothing consumes the cache until phase 5.

## Size: S
- New `league_reports/transaction_cache.py`.
- New `tests/test_transaction_cache.py`.
- Small change in `league_reports/cache.py`: pull out generic `get_json(bucket, key)` and `put_json(bucket, key, data)`, which `get_cached_year` and `put_cached_year` then call. Their behavior doesn't change.
- `box_score_cache.py` has a third copy of the same S3 code. Moving it onto these helpers is a later cleanup, not part of this change.

## Implementation
`league_reports/transaction_cache.py`:
- `KEPT_TYPES = {"WAIVER", "FREEAGENT"}`.
- `trim_transactions(raw)` takes the transaction dicts from every weekly call. It:
  - keeps `WAIVER` records of any status (failed bids enable a later "lost bids" view) and `EXECUTED` `FREEAGENT` records;
  - de-duplicates by `id`;
  - returns rows sorted by `(week, process_date or proposed_date)`. Each row is `{id, type, status, team_id, week, bid, date, items: [{type, player_id, from_team_id, to_team_id}]}`.
  - Only `ADD` and `DROP` items are kept.
- `fetch_transactions(league, last_period)` calls `league.espn_request.league_get(params={"view": "mTransactions2", "scoringPeriodId": p})` for each period from 0 to `last_period`, and returns the trimmed rows.
- `get_transactions(league, league_id, year, bucket, is_closed)` has the same contract as `box_score_cache.get_box_scores`.
  - **Closed year:** read the cache; on a miss, fetch and then write it.
  - **Open year:** fetch live with no caching, up to `league.current_week`.
  - Closed years fetch up to `MAX_SCORING_PERIOD = 18`.

## Testing plan
`tests/test_transaction_cache.py`, using inline raw dicts and a `SimpleNamespace` fake league whose `espn_request.league_get` returns canned pages:
1. `trim_transactions`:
   - **Kept:** executed waivers with their bid, failed waivers with their status, and executed free-agent adds.
   - **Dropped:** `LINEUP`, `DRAFT`, `ROSTER` and trade records, and canceled free-agent records.
   - Only `ADD` and `DROP` items are kept, with fields renamed.
   - Ids are de-duplicated, and rows are sorted by week and date.
   - Empty input → `[]`.
2. `fetch_transactions`:
   - calls periods 0 through `last_period` once each;
   - combines the pages.
3. `get_transactions(bucket=None, is_closed=False)` fetches live up to `league.current_week`. The S3 paths aren't unit-tested, matching `box_score_cache`.
4. `cache.get_json` and `cache.put_json`: no new tests. They are a pure extraction, covered by the existing callers.

There are no existing test changes. `make test` must pass.

**Real-data check:** a scratchpad script calls `get_transactions(bucket=None, is_closed=True)` for 2021 and 2025. The executed waiver counts and FAAB totals should match the spike (2021: 307 waivers / $994; 2025: 181 / $1,136).

## Self-review
- **One file per year** rather than per week: about 19 small calls for the current season each run is fine, and it keeps the cache simple.
- **Keeping failed bids** costs little and avoids re-fetching later.
- **Trades via roster diffs** is a change from the plan. It reuses data we already cache and avoids ESPN's broken trade records.
