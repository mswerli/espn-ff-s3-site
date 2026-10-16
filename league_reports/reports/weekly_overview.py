"""weekly_summary.json - the site landing page's one data file: every week
of the season in one list, each with what the payout is, who won it, who
went out of the survivor pool and who took the weekly awards.

Pure - no ESPN or S3 calls. build_weekly_overview() only reshapes what
weekly_summary_v2's builders already computed (the efficiency DataFrame,
survivor results, payout winners) plus the two things none of those files
carry: the payout rule for weeks that haven't been played yet, and which
week is still in progress.

Week status:

  "final"        fully played - week < current_week, or any week of a
                 season that's over (current_week=None)
  "in_progress"  current_week, once anyone has scored. Everything on it is
                 provisional: "as of generated_at", not a result
  "upcoming"     after current_week, or current_week itself while every
                 team is still on 0 (Tuesday-Thursday, after ESPN rolls the
                 week over but before kickoff) - shows only what the payout
                 will be, since a "lowest score" among all-zero teams is
                 just sort order

Survivor: weekly_summary_v2.build_survivor_results_v2 runs over the
in-progress week like any other, so its "eliminated" map names someone for
a week that isn't over. Here that pick is pulled back out -
"survivor.eliminated" only ever holds final weeks, and the current week's
lowest scorer is reported separately as "survivor.at_risk" (and on the
week's own row).
"""
from league_reports.reports.weekly_payouts import describe_rule
from league_reports.reports.weekly_summary_v2 import split_awards

# Column order on the site, and the weekly_summary_v2 awards-config keys.
AWARD_KEYS = ["top_score", "bottom_score", "least_efficient"]


def season_week_count(reg_season_count, rules):
    """How many week rows a season gets: the regular season, stretched to
    cover any payout rule set for a later (playoff) week."""
    rule_weeks = [int(week) for week in rules if str(week).isdigit()]
    return max([reg_season_count or 0] + rule_weeks)


def _week_rows(efficiency_df, week):
    if efficiency_df is None or efficiency_df.empty:
        return []
    return efficiency_df[efficiency_df["Week"] == week].to_dict(orient="records")


def _week_status(week, current_week, rows):
    if current_week is None or week < current_week:
        return "final"
    if week == current_week and any(row["Actual Points"] > 0 for row in rows):
        return "in_progress"
    return "upcoming"


def _award_winners(rows, award_names):
    winners = {}
    for key in AWARD_KEYS:
        for row in rows:
            if award_names[key] in split_awards(row["Award"]):
                winners[key] = {
                    "owner": row["Owner"],
                    "team": row["Team Name"],
                    "points": float(row["Actual Points"]),
                    "efficiency": float(row["Efficiency %"]),
                }
                break
    return winners


def _payout(rule, winner):
    """{"text"} alone while there's no winner yet (or nobody qualified);
    None for a week with no payout at all."""
    if winner:
        return {
            "text": winner["payout_text"],
            "owner": winner["owner"],
            "team": winner["team"],
            "points": winner["points"],
            "players": winner["players"],
        }
    text = describe_rule(rule) if rule else None
    return {"text": text} if text else None


def build_weekly_overview(efficiency_df, survivor_result, winners, provisional_winner, rules,
                          awards, current_week, total_weeks, year, last_elimination_week,
                          generated_at):
    """efficiency_df / survivor_result / winners: weekly_summary_v2's three
    outputs for `year`, as published. provisional_winner: the in-progress
    week's payout leader (pick_payout_winner's row shape) or None - winners
    itself only ever holds completed weeks. rules: that year's week -> rule
    map (resolve_payout_rules). awards: {key: display name} for AWARD_KEYS.
    current_week: the week being played, or None for a finished season.
    generated_at: ISO-8601 string, passed in so this stays pure."""
    winners_by_week = {w["week"]: w for w in winners}
    out_by_week = {week: owner for owner, week in survivor_result.get("eliminated", {}).items()}

    eliminated = {}
    at_risk = None
    weeks = []

    for week in range(1, total_weeks + 1):
        rows = _week_rows(efficiency_df, week)
        status = _week_status(week, current_week, rows)
        rule = rules.get(str(week))
        out = out_by_week.get(week)

        if status == "final":
            entry_payout = _payout(rule, winners_by_week.get(week))
            if out is not None:
                eliminated[out] = week
        elif status == "in_progress":
            entry_payout = _payout(rule, provisional_winner)
            if out is not None:
                at_risk = {"owner": out, "week": week}
        else:
            entry_payout = _payout(rule, None)
            rows = []
            out = None

        weeks.append({
            "week": week,
            "status": status,
            "payout": entry_payout,
            "survivor_eliminated": out,
            "awards": _award_winners(rows, awards),
        })

    everyone = set(survivor_result.get("remaining", [])) | set(survivor_result.get("eliminated", {}))

    return {
        "generated_at": generated_at,
        "year": year,
        "current_week": current_week if current_week is not None and current_week <= total_weeks else None,
        "awards": [{"key": key, "name": awards[key]} for key in AWARD_KEYS],
        "survivor": {
            "remaining": sorted(everyone - set(eliminated)),
            "eliminated": eliminated,
            "at_risk": at_risk,
            "last_elimination_week": last_elimination_week,
        },
        "weeks": weeks,
    }
