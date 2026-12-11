"""Per-season waiver/free-agent transactions cache (.claude/DESIGN-transaction-cache.md).

Source: ESPN's mTransactions2 view, one call per scoring period. Drops with no
add come as type ROSTER and are kept too. Trades are
deliberately not kept - ESPN's trade records are incomplete; trades are
detected from roster changes instead (phase 6).

Key: s3://<bucket>/leagues/<league_id>/raw/<year>/transactions_v2.json
Row: {id, type, status, team_id, week, bid, date,
      items: [{type, player_id, from_team_id, to_team_id}]}
team id 0 means free agency.
"""
from league_reports.cache import get_json, put_json

MAX_SCORING_PERIOD = 18
KEPT_ITEM_TYPES = {"ADD", "DROP"}


def _cache_key(league_id, year):
    return f"leagues/{league_id}/raw/{year}/transactions_v2.json"


def _is_kept(t):
    if t["type"] == "WAIVER":
        return True
    return t["type"] in ("FREEAGENT", "ROSTER") and t.get("status") == "EXECUTED"


def _trim(t):
    return {
        "id": t["id"],
        "type": t["type"],
        "status": t.get("status"),
        "team_id": t.get("teamId"),
        "week": t.get("scoringPeriodId"),
        "bid": t.get("bidAmount", 0),
        "date": t.get("processDate") or t.get("proposedDate"),
        "items": [
            {"type": i["type"], "player_id": i["playerId"],
             "from_team_id": i["fromTeamId"], "to_team_id": i["toTeamId"]}
            for i in t.get("items", []) if i["type"] in KEPT_ITEM_TYPES
        ],
    }


def trim_transactions(raw):
    by_id = {t["id"]: _trim(t) for t in raw if _is_kept(t)}
    return sorted(by_id.values(), key=lambda r: (r["week"] or 0, r["date"] or 0))


def fetch_transactions(league, last_period):
    raw = []
    for period in range(0, last_period + 1):
        data = league.espn_request.league_get(params={"view": "mTransactions2", "scoringPeriodId": period})
        raw.extend(data.get("transactions", []))
    return trim_transactions(raw)


def get_transactions(league, league_id, year, bucket, is_closed):
    """Same contract as box_score_cache.get_box_scores: closed years read from /
    write to cache; the open year is fetched live up to league.current_week."""
    if is_closed and bucket is not None:
        cached = get_json(bucket, _cache_key(league_id, year))
        if cached is not None:
            return cached

    last_period = MAX_SCORING_PERIOD if is_closed else league.current_week
    rows = fetch_transactions(league, last_period)

    if is_closed and bucket is not None:
        put_json(bucket, _cache_key(league_id, year), rows)
    return rows
