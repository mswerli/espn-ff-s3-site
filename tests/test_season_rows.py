"""Shared per-season helpers (no ESPN, no S3)."""
from types import SimpleNamespace

from league_reports.season_rows import owner_initials


def team(*owners):
    return SimpleNamespace(owners=[{"firstName": f, "lastName": l} for f, l in owners])


def test_owner_initials_uppercases():
    assert owner_initials(team(("dan", "kim"))) == "DK"
    assert owner_initials(team(("Dan", "Kim"))) == "DK"


def test_owner_initials_no_owner():
    assert owner_initials(team()) == "??"
