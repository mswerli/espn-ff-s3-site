"""Projected VOR per start: recent VOR per start shrunk toward replacement (0).
See .claude/DESIGN-player-projections.md."""

# Slope of next-4-start VOR/start on the trailing-k mean (analyst R2, 2019-2025), clamped >= 0.
RELIABILITY = {
    "RB": {1: 0.13, 2: 0.23, 4: 0.37, 8: 0.46},
    "WR": {1: 0.04, 2: 0.09, 4: 0.21, 8: 0.44},
    "TE": {1: 0.11, 2: 0.20, 4: 0.28, 8: 0.41},
    "QB": {1: 0.03, 2: 0.06, 4: 0.17, 8: 0.18},
    "K": {1: 0.0, 2: 0.0, 4: 0.0, 8: 0.0},
    "D/ST": {1: 0.06, 2: 0.12, 4: 0.17, 8: 0.17},
}
MAX_STARTS = 8


def reliability(position, starts):
    """Slope for the largest measured k <= starts; 0 when unknown or no starts."""
    by_k = RELIABILITY.get(position, {})
    measured = [k for k in by_k if k <= starts]
    return by_k[max(measured)] if measured else 0.0


def shrunk_per_start(value, starts, position):
    """(VOR per start, projected VOR per start); (None, None) with no starts."""
    if not starts:
        return None, None
    per_start = value / starts
    return per_start, reliability(position, starts) * per_start
