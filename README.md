# espn-ff-s3-site

ESPN fantasy football league history site, mid-migration to AWS. See
[DESIGN.md](.claude/DESIGN.md) for the target architecture (S3 static hosting + a
scheduled Lambda that regenerates the data files) and the rollout plan.

This repo has completed **Phase 1 (Prep)** and **Phase 2 (static hosting)**: the data-generation
code has been ported into an importable `league_reports/` package, and the S3 site bucket is
deployed and live at `http://espn-ff-site-217412666418.s3-website-us-west-2.amazonaws.com` (stack
`espn-ff-s3-site`, region `us-west-2`), seeded with
`site/` plus real generated data. `lambda_function.py` and its `template.yaml` resources are also built
and deployed (Phase 3+, see .claude/TODO-backend.md for that work's status) - per-year caching, a
cadence-tiered schedule, and multi-league support (two leagues live today, each its own stack - see
DESIGN.md decision #15 and `leagues/registry.json`) are all done.

## Local development

1. Install dependencies (Python 3.9+):

   ```
   pip install -r requirements-dev.txt
   ```

   (`requirements.txt` alone is what `sam build` packages into the Lambda - deliberately just
   `espn-api`, no `pandas`, since the deployed Lambda gets pandas from the `AWSSDKPandas-Python311`
   layer instead, see .claude/DESIGN.md decision #3. `requirements-dev.txt` adds `pandas` on top, for
   running `scripts/*.py` locally.)

2. This repo drives more than one league (DESIGN.md decision #15) - which one local scripts use is
   `FF_LEAGUE` (env var, defaults to `who-dat`; see `leagues/registry.json` for every league's slug).
   Credentials are shared across every league (one ESPN login, decision #12c); the owner map is
   per-league and gitignored, not secret-free:

   ```
   cp config/espn_creds.example.json ignore/espn_creds.json               # fill in swid/espn_s2, shared
   mkdir -p ignore/leagues/who-dat
   cp leagues/owner_map.example.json ignore/leagues/who-dat/owner_map.json  # team_id -> initials
   ```

   (For a different league: `FF_LEAGUE=<slug> ...` and `ignore/leagues/<slug>/owner_map.json`.)

3. League settings live in `leagues/<slug>/league_config.json` (league id, year range, site title,
   award names, lineup slots, survivor cutoff) - not secret, safe to commit.
   `leagues/<slug>/weekly_payouts_config.json` holds that league's weekly side-bet rules (optional -
   not every league runs payouts).

   Each week maps to one rule, e.g. `"9": { "type": "highest_total_points", "result": "loser" }`:

   | `type` | Pays |
   |---|---|
   | `highest_total_points` | the team with the most starter points |
   | `top_player_overall` | the team with the single highest-scoring starter |
   | `top_slot` | the best `slots` group, e.g. `{"WR": 2}` = top two WRs combined |
   | `top_slot_combo` | every listed slot added together, e.g. `{"QB": 1, "WR": 1}` |
   | `biggest_blowout` | the winner of the most lopsided matchup |
   | `smallest_margin_of_victory` | the winner of the closest matchup |

   Optional on any rule: `"result": "winner"` or `"loser"` (only teams that won/lost their matchup
   are eligible) and `"label"` (display text override). In `slots`, `"FLEX"` means the player
   started in the flex slot. `make test` checks every league's config against this list.

4. Generate the data:

   ```
   python scripts/run_all.py
   ```

   This writes `league_history.csv`, `head_to_head_lifetime.csv`,
   `advanced_team_metrics.csv`, `all_time_records.csv`,
   `most_drafted_players.csv`, `weekly_efficiency_awards.csv`,
   `survivor_results.json`, and `weekly_payout_winners.json` to the project
   root. These are gitignored here (see .claude/DESIGN.md - in the target
   architecture only the Lambda writes them, into S3, never into git).
   (`weekly_summary.json`, the landing page's file, is only written by the
   Lambda - see step 5 for previewing it.)

5. Preview the site:

   ```
   make preview                          # who-dat
   make preview LEAGUE=all-for-the-shiva
   # then open http://localhost:8000/
   ```

   The pages use root-relative URLs (`/style.css`, `/league_history.csv`),
   so they need a directory laid out like the bucket root. `make preview`
   builds one in `.preview/` (gitignored) from `site/`, the league's
   `league_config.json`, and its real data downloaded from the live site
   over plain HTTP - no ESPN or AWS credentials, and step 4 isn't needed.
   `weekly_summary.json` is rebuilt locally from that data by
   `scripts/preview_weekly_summary.py`, so the landing page reflects this
   checkout's code. The in-progress week's payout leader needs live box
   scores: `make preview LIVE=1` fetches them from ESPN (needs
   `ignore/espn_creds.json`), otherwise that one cell is blank.

## Site pages

Each page is its own URL (`site/<page>/index.html`), sharing `site/js/common.js`
(sidebar, title, data loading, sortable tables) and `site/style.css`:

| URL | Data |
|---|---|
| `/` | `weekly_summary.json` - every week's payout, payout winner, survivor elimination and award winners; the current week is as of the Lambda's last run |
| `/history/` | `league_history.csv` |
| `/head-to-head/` | `head_to_head_lifetime.csv` |
| `/records/` | `all_time_records.csv` |
| `/habits/` | `most_drafted_players.csv` |
| `/advanced/` | `advanced_team_metrics.csv` |

Adding a page: a new `site/<page>/index.html` (copy an existing one's
shell), its script in `site/js/`, and one entry in `common.js`'s `PAGES`.

## Deploy credentials

Every `make deploy-*`, `publish-site`, `invoke-*` and `destroy-branch` target runs as the
`ff-site-deployer` IAM Identity Center permission set - scoped to this repo's resource names
(`espn-ff-*` stacks, `espn-ff-site-217412666418*` buckets, `espn-ff-data-generator*`
functions/roles/secrets/schedules) plus CloudFront, ACM and Route 53 for the custom domain. Its
policy and Terraform live in the separate
[aws-identity-center](../aws-identity-center) repo; when `template.yaml` gains a new resource type,
that policy needs the matching actions.

```
aws sso login --profile ff-site-deployer
AWS_PROFILE=ff-site-deployer make <target>
```

## Custom domain + HTTPS

Optional per league (DESIGN.md decision #17): add a `domain_name` to the league's entry in
`leagues/registry.json` (the domain needs a Route 53 hosted zone its registrar delegates to - automatic
when it's registered through Route 53), then, once, in order:

```
make deploy-domain   # ACM certificate (us-east-1 stack), validated in the domain's hosted zone
make deploy-league   # adds CloudFront + DNS records to the league's stack
```

The site is then served at `https://<domain_name>` (and `www.`). Published changes can take up to
5 minutes to show through CloudFront's cache. All three take `LEAGUE=<slug>` like every other target.

## Project layout

```
.claude/DESIGN.md                    # AWS architecture design + rollout plan
template.yaml                # SAM stack per league: bucket, Lambda, schedules, optional CloudFront
domain.yaml                  # us-east-1 stack: hosted zone + ACM certificate for a custom domain
leagues/                     # one directory per league (DESIGN.md decision #15) - not secret
  registry.json                 # slug -> deployed stack/bucket/function names
  <slug>/league_config.json        # league id, year range, site title, award names, lineup, ...
  <slug>/weekly_payouts_config.json  # that league's weekly side-bet rules (optional)
  owner_map.example.json        # template - copy to ignore/leagues/<slug>/owner_map.json
config/
  espn_creds.example.json      # template - copy to ignore/espn_creds.json (shared across leagues)
ignore/                      # gitignored: real creds (shared) + per-league owner maps
  espn_creds.json
  leagues/<slug>/owner_map.json
league_reports/              # shared report-building code
  espn_client.py                # retry-wrapped League() construction
  config.py                     # local-file config/credential loading
  reports/
    history.py                   # -> league_history.csv
    head_to_head.py               # -> head_to_head_lifetime.csv
    advanced_history.py           # -> advanced_team_metrics.csv
    owner_habits.py               # -> most_drafted_players.csv
    records.py                    # -> all_time_records.csv
    weekly_summary.py             # -> weekly_efficiency_awards.csv,
                                   #    survivor_results.json,
                                   #    weekly_payout_winners.json
    weekly_payouts.py             # payout rule types (who wins a week's side bet)
    weekly_overview.py            # -> weekly_summary.json (Lambda only)
scripts/                     # thin local CLI wrappers around league_reports/
  run_all.py                    # regenerates every data file
  preview_weekly_summary.py     # `make preview`'s local weekly_summary.json
site/                        # the site itself: one folder per page, js/, style.css
```
