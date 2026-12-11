"""Owner labels per season, from owner_map.json:

{"seasons": {"2023": {"9": "CC", ...}, ...}}

Team IDs survive takeovers, ESPN lists co-owners in any order and some
names are lowercase, so the map is the source of truth. A team missing
from the map falls back to its first ESPN owner's initials, uppercased.
"""


def espn_initials(owners):
    """owners: espn_api team.owners (list of member dicts)."""
    if not owners:
        return "??"
    first = owners[0]
    return f"{first.get('firstName', '?')[:1]}{first.get('lastName', '?')[:1]}".upper()


def mapped_owner(owner_map, season, team_id):
    return (owner_map or {}).get("seasons", {}).get(str(season), {}).get(str(team_id))


def owner_label(owner_map, season, team_id, fallback):
    return mapped_owner(owner_map, season, team_id) or (fallback or "??").upper()


def unmapped_teams(owner_map, season, team_ids):
    return sorted(t for t in team_ids if mapped_owner(owner_map, season, t) is None)


def warn_unmapped(owner_map, season, team_ids):
    missing = unmapped_teams(owner_map, season, team_ids)
    if missing:
        print(f"  owner_map.json has no {season} entry for team(s) {missing}; using ESPN initials")


def relabel_rows(rows, owner_map, season_key="Year", team_key="Owner ID", name_key="Owner Name"):
    """Rows keyed by team ID per season -> Owner ID and Owner Name both set to the owner label."""
    out = []
    for r in rows:
        label = owner_label(owner_map, r[season_key], r[team_key], r.get(name_key))
        out.append({**r, team_key: label, name_key: label})
    return out


def merge_season(owner_map, season, teams):
    """teams: {team_id: initials}. Adds only entries the map lacks; returns the added team IDs."""
    seasons = owner_map.setdefault("seasons", {})
    current = seasons.setdefault(str(season), {})
    added = [t for t in sorted(teams) if str(t) not in current]
    for t in added:
        current[str(t)] = teams[t]
    return added
