# Site: draft pick and waiver pickup rankings

## Request
Only the pick-level rankings reach the Lambda output and the website: `draft_pick_value.csv` and `waiver_pickup_value.csv`. Manager grades, trade value and acquisition mix stay local (scripts only). This is for fun, not decisions.

## Size: S
Touches `lambda_function.py`, a new `site/analytics/` page, `site/js/analytics.js` and `site/js/common.js` (nav entry). No changes to `league_reports/`.

## Implementation
1. `lambda_function.py`
   - `_step_draft_value` and `_step_waiver_value` upload only the picks/pickups CSV; the grades frames are discarded.
   - Remove `acquisition_mix` from `DEFAULT_STEPS` and `STEPS`, and remove its label and imports. `scripts/` still produce every CSV locally.
2. `site/analytics/index.html` + `site/js/analytics.js`, modelled on `records`:
   - Two tables, "Draft picks" and "Waiver pickups", loaded with `loadData` and made sortable with `makeTableSortable`.
   - A season selector (default: latest season) and a Best/Worst toggle (sort by Surplus descending or ascending).
   - Columns:
     - Draft: Season, Owner, Player, Position, Bid, Started Weeks, VOR, Expected VOR, Surplus.
     - Waiver: Season, Week, Owner, Player, Position, Bid, Started Weeks, VOR, Expected VOR, Surplus.
     - The page hides the per-$ and per-start columns; the CSVs keep them.
3. `common.js`: add `{href: "/analytics/", label: "Acquisitions"}` to `PAGES`.

## Testing
- `python -m py_compile lambda_function.py`.
- Existing Lambda handler test for unknown steps, if one exists, is updated for the removed `acquisition_mix` step.
- The site has no JS tests. Check it manually with the local dev preview, using the CSVs regenerated locally.
- `make test` passes (no Python logic changes).

## Self-review
- Removing `acquisition_mix` from the Lambda drops three S3 outputs. Old copies stay in the bucket until deleted, and nothing deletes them here.
- Pick rows have no Signal column (it is a grade field), so the page shows no luck labels.
- Deploying (SAM) and the S3 upload are not part of this change. Each needs a separate OK.
