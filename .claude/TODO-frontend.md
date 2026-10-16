# Frontend TODO — Serving the S3 Site

Execution checklist for getting `site/` (and the data the Lambda produces) actually served from S3.
Rationale lives in [DESIGN.md](DESIGN.md); this is just the ordered work. Companion:
[TODO-backend.md](TODO-backend.md).

`site/`, the bucket-side `template.yaml` infrastructure, and the `Makefile` deploy tooling are done
and deployed — see DESIGN.md decisions #1/#4/#7 for the rationale, `git log` for when, and
[[espn-ff-live-infra]] memory for what's actually live today.

## Local dev fix (currently broken)

- [x] Fixed by `make preview` (Makefile): builds a bucket-root lookalike in `.preview/` from `site/`
      + the league's live data, and serves that. README step 5 updated.
- [x] Browser pass done with headless Chrome screenshots (desktop, phone width, sidebar open/closed,
      missing-file error state) for both leagues, at the multi-page overhaul.

## Deferred / later (DESIGN.md "Open items")

- [ ] Custom domain + HTTPS (CloudFront + ACM + Route 53) — templates/Makefile written (DESIGN.md
      decision #17), not yet deployed: `durr.dad` registered through Route 53, then
      `make deploy-domain`, `make deploy-league`
- [ ] CI (GitHub Actions) to auto-sync `site/` on push
- [x] Front-end error-handling gap (decision #8): every page now loads through `common.js`'s
      `loadText`/`loadJSON` + `reportLoadError` (visible message, not an empty table), and the
      landing page shows `weekly_summary.json`'s `generated_at` as "updated ...".
- ~~Breaking, flagged by the backend's multi-league work~~ — resolved by DESIGN.md decision #15
      (supersedes decision #12): multi-league support landed as **separate per-league sites** (their
      own bucket, deployed via the same `site/`), not one shared bucket with a `leagues/<league_id>/`
      prefix — so `index.html`'s bare-filename `fetch()` calls never needed to change at all. Two
      leagues live today (`who-dat`, `all-for-the-shiva`); the same `site/` is deployed
      identically to both via `make publish-site LEAGUE=<slug>`.

## Multi-page site (done)

`site/` is now one folder per page (`/`, `/history/`, `/head-to-head/`, `/records/`, `/habits/`,
`/advanced/`) with a collapsible sidebar, and the landing page is the per-week summary table read
from the Lambda's new `weekly_summary.json`. Fetches are root-relative (`/league_history.csv`) since
pages no longer all sit at the bucket root. See README "Site pages".
