"""Best possible lineup points from a roster. See .claude/DESIGN-trade-lineup-gain.md."""
from collections import Counter

NON_LINEUP_SLOTS = {"BE", "IR"}
OP_POSITIONS = {"QB", "RB", "WR", "TE"}
SINGLE_POSITIONS = {"QB", "RB", "WR", "TE", "K", "D/ST"}


def slot_eligibility(slot):
    if slot in SINGLE_POSITIONS:
        return {slot}
    if slot == "OP":
        return OP_POSITIONS
    return set(slot.split("/"))


def lineup_slots(players):
    """Counter of lineup slots used by a roster's players (bench and IR excluded)."""
    return Counter(p["slot"] for p in players if p["slot"] not in NON_LINEUP_SLOTS)


def optimal_points(players, slots):
    """Greedy best lineup: most restrictive slots first, each takes the best unused
    eligible player. Exact for nested slot sets (QB/RB/WR/TE/FLEX/K/D/ST)."""
    pool = sorted(players, key=lambda p: p["points"] or 0, reverse=True)
    used = set()
    total = 0.0
    for slot in sorted(slots.elements(), key=lambda s: len(slot_eligibility(s))):
        eligible = slot_eligibility(slot)
        for i, p in enumerate(pool):
            if i not in used and p["position"] in eligible:
                used.add(i)
                total += p["points"] or 0
                break
    return total
