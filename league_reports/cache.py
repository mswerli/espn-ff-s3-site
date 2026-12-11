"""S3-only per-year cache for report partials (.claude/DESIGN.md decision #10a,
extended for the current year vs. per-week question in
.claude/DESIGN-incremental-espn-pipeline.md decision #13).

Lambda-only, like config.py's S3 backend - local scripts never touch this,
so boto3 is imported lazily inside the functions below rather than at
module load time.

Key shape: s3://<bucket>/leagues/<league_id>/cache/<report>/<year>.json -
one JSON object per (league, report, year). "report" is a report-module
name (e.g. "head_to_head"), not a filename - this is intermediate computed
data, not a published output, so it doesn't need to match any CSV/JSON
filename the front-end fetches.

A year is "closed" once it can never produce different data again
(year < league_config["years"]["current"]) - that comparison is the
caller's job, not this module's (this module has no opinion on what
"closed" means, it just reads/writes/orchestrates against whatever the
caller decides). Closed years are cached forever once computed; the
current year is always recomputed and never read from or written to cache.
"""
import json


def _cache_key(league_id, report, year):
    return f"leagues/{league_id}/cache/{report}/{year}.json"


def get_json(bucket, key):
    """JSON object at s3://bucket/key, or None if it doesn't exist."""
    import boto3
    from botocore.exceptions import ClientError

    client = boto3.client("s3")
    try:
        obj = client.get_object(Bucket=bucket, Key=key)
    except ClientError as e:
        if e.response.get("Error", {}).get("Code") in ("NoSuchKey", "404"):
            return None
        raise
    return json.loads(obj["Body"].read())


def put_json(bucket, key, data):
    """Writes (overwrites) data as JSON at s3://bucket/key."""
    import boto3

    boto3.client("s3").put_object(
        Bucket=bucket,
        Key=key,
        Body=json.dumps(data).encode("utf-8"),
        ContentType="application/json",
    )


def get_cached_year(bucket, league_id, report, year):
    """Returns the cached partial for (league_id, report, year), or None if
    nothing's cached yet for it."""
    return get_json(bucket, _cache_key(league_id, report, year))


def put_cached_year(bucket, league_id, report, year, data):
    """Writes (overwrites) the cached partial for (league_id, report, year)."""
    put_json(bucket, _cache_key(league_id, report, year), data)


def get_or_compute_year(bucket, league_id, report, year, is_closed, compute_fn):
    """The per-year cache-or-compute decision every report's orchestrator
    makes, in one place instead of copy-pasted per report:

    - is_closed=True: read the cache; on a hit, return it without calling
      compute_fn at all (no ESPN call). On a miss (first time this season
      is ever processed), call compute_fn(), cache the result, return it.
    - is_closed=False (the current season): always call compute_fn(), never
      read or write the cache - decision #10a's "current year is never
      cached" rule.
    """
    if is_closed:
        cached = get_cached_year(bucket, league_id, report, year)
        if cached is not None:
            return cached

    data = compute_fn()

    if is_closed:
        put_cached_year(bucket, league_id, report, year, data)

    return data
