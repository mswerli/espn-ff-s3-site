# Site: draft pick and waiver pickup rankings

## Request
Only the pick-level rankings reach the Lambda output and the website: `draft_pick_value.csv` and `waiver_pickup_value.csv`. Manager grades, trade value and acquisition mix stay local (scripts only). This is for fun, not decisions.

Status: commit 1 approved (2026-12-10, "Option 1, build it and redeploy")

## Size: S, as two commits
- Commit 1 (Lambda): `lambda_function.py`, `template.yaml`, new `tests/test_lambda_uploads.py`. Then a SAM redeploy and one Lambda run.
- Commit 2 (site page + schedule): items 2-4 below. Approved 2026-12-10 ("Build commit 2, add both steps to the schedule").

Found 2026-12-10: the first deployed run failed the draft, waiver and acquisition steps with S3 AccessDenied, because the Lambda role's PutObject list (`template.yaml`) never got their files.

Touches `lambda_function.py`, a new `site/analytics/` page, `site/js/analytics.js` and `site/js/common.js` (nav entry). No changes to `league_reports/`.

## Implementation
1. `lambda_function.py`
   - `_step_draft_value` and `_step_waiver_value` upload only the picks/pickups CSV; the grades frames are discarded.
   - Remove `acquisition_mix` from `DEFAULT_STEPS` and `STEPS`, and remove its label and imports. `scripts/` still produce every CSV locally.
   - `template.yaml`: add `draft_pick_value.csv` and `waiver_pickup_value.csv` to the role's PutObject list.
2. `site/analytics/index.html` + `site/js/analytics.js`, modelled on `records`:
   - Two tables, "Draft picks" and "Waiver pickups", loaded with `loadData` and made sortable with `makeTableSortable`.
   - A season selector (default: latest season) and a Best/Worst toggle (sort by Surplus descending or ascending).
   - Columns:
     - Draft: Season, Owner, Player, Position, Bid, Started Weeks, VOR, Expected VOR, Surplus.
     - Waiver: Season, Week, Owner, Player, Position, Bid, Started Weeks, VOR, Expected VOR, Surplus.
     - The page hides the per-$ and per-start columns; the CSVs keep them.
3. `common.js`: add `{href: "/analytics/", label: "Acquisitions"}` to `PAGES`.
4. `template.yaml`: add `draft_value` and `waiver_value` to the weekly Tuesday schedule's step list, so rankings refresh weekly. `tests/test_lambda_uploads.py` gains a check that every scheduled step is a Lambda step.

## Testing
- `python -m py_compile lambda_function.py`.
- No Lambda handler tests exist and boto3 isn't installed locally, so `tests/test_lambda_uploads.py` reads source text:
  - every root-level `_upload_csv`/`_upload_json` filename in `lambda_function.py` is in the template's PutObject list (fails today for the two pick files);
  - `acquisition_mix` is not a Lambda step.
- After redeploy: run the Lambda's default steps and confirm all succeed and both CSVs are in the bucket.
- The site has no JS tests. Check it manually with the local dev preview, using the CSVs regenerated locally.
- `make test` passes (no Python logic changes).

## Self-review
- Removing `acquisition_mix` from the Lambda drops three S3 outputs. Old copies stay in the bucket until deleted, and nothing deletes them here.
- Pick rows have no Signal column (it is a grade field), so the page shows no luck labels.
- The redeploy and Lambda run for commit 1 are approved. Commit 2: deploying the schedule and publishing site/ need a separate OK.

## Commit 1 result (2026-12-10)
- `lambda_function.py`: draft and waiver steps upload only the picks CSVs; `acquisition_mix` step, label and imports removed.
- `template.yaml`: role may write `draft_pick_value.csv` and `waiver_pickup_value.csv`.
- `tests/test_lambda_uploads.py` added; failed before the change, 149 tests pass after.

## Commit 2 result (2026-12-10)
- `site/analytics/index.html` + `site/js/analytics.js`: season selector (latest first, plus All) and Best/Worst order; both tables sortable.
- `common.js` nav entry "Acquisitions"; `Makefile` preview pulls both CSVs.
- `template.yaml`: weekly Tuesday schedule runs `draft_value` and `waiver_value`.
- Tests: 151 pass. Page checked in headless Chrome against the published CSVs: 2026 shows 168 picks and 357 pickups, no load errors.
- Not deployed: the schedule change needs `make deploy-league`, the page needs `make publish-site`.
