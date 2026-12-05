# Regional Map and Ranking — Validation Report

## Execution scope

Validated the supplied revised standalone HTML against independently aggregated embedded occupation-area records. SHA-256: `5aa67a733302019f0b7d9487f03146aac4fa0f582c879203ea41f053f8ad30e2`. Standalone and Streamlit HTML copies byte-identical: True. Original workbook, official geography assets, and deployed URL were not supplied. Browser navigation was blocked by the execution environment.

## Results

| Check performed | Expected result | Actual result | Pass/Fail | Evidence |
|---|---|---|---|---|
| Canonical row uniqueness | No duplicate release/AREA/OCC_CODE | 0 | PASS | embedded-data.rows |
| Map AREA join | One nonempty polygon per canonical AREA | 28 paths; 28 data areas | PASS | iframe SVG path data-area and embedded rows; not external boundary verification |
| Map metric options | ['median_priority_score', 'top_priority_score', 'score_coverage_pct', 'visible_record_count'] | ['median_priority_score', 'top_priority_score', 'score_coverage_pct', 'visible_record_count'] | PASS | #map-metric |
| Recalculate median_priority_score | All area values agree | 28/28 agree | PASS | Independent aggregation from embedded occupation-area rows; tolerance 1e-8 |
| Recalculate top_priority_score | All area values agree | 28/28 agree | PASS | Independent aggregation from embedded occupation-area rows; tolerance 1e-8 |
| Recalculate score_coverage_pct | All area values agree | 28/28 agree | PASS | Independent aggregation from embedded occupation-area rows; tolerance 1e-8 |
| Recalculate visible_record_count | All area values agree | 28/28 agree | PASS | Independent aggregation from embedded occupation-area rows; tolerance 1e-8 |
| Recalculate valid_score_count | All area values agree | 28/28 agree | PASS | Independent aggregation from embedded occupation-area rows; tolerance 1e-8 |
| Recalculate regional_priority_score | All area values agree | 28/28 agree | PASS | Independent aggregation from embedded occupation-area rows; tolerance 1e-8 |
| Recalculate total_record_count | All area values agree | 28/28 agree | PASS | Independent aggregation from embedded occupation-area rows; tolerance 1e-8 |
| Recalculate scored_record_count | All area values agree | 28/28 agree | PASS | Independent aggregation from embedded occupation-area rows; tolerance 1e-8 |
| Recalculate record_coverage | All area values agree | 28/28 agree | PASS | Independent aggregation from embedded occupation-area rows; tolerance 1e-8 |
| Recalculate summary_record_count | All area values agree | 28/28 agree | PASS | Independent aggregation from embedded occupation-area rows; tolerance 1e-8 |
| Recalculate summary_scored_record_count | All area values agree | 28/28 agree | PASS | Independent aggregation from embedded occupation-area rows; tolerance 1e-8 |
| Recalculate summary_record_coverage | All area values agree | 28/28 agree | PASS | Independent aggregation from embedded occupation-area rows; tolerance 1e-8 |
| Recalculate excluded_aggregate_records | All area values agree | 28/28 agree | PASS | Independent aggregation from embedded occupation-area rows; tolerance 1e-8 |
| Recalculate scored_employment | All area values agree | 28/28 agree | PASS | Independent aggregation from embedded occupation-area rows; tolerance 1e-8 |
| Recalculate total_known_published_employment | All area values agree | 28/28 agree | PASS | Independent aggregation from embedded occupation-area rows; tolerance 1e-8 |
| Recalculate unknown_employment_record_count | All area values agree | 28/28 agree | PASS | Independent aggregation from embedded occupation-area rows; tolerance 1e-8 |
| Recalculate employment_coverage | All area values agree | 28/28 agree | PASS | Independent aggregation from embedded occupation-area rows; tolerance 1e-8 |
| Recalculate regional_exposure_contribution | All area values agree | 28/28 agree | PASS | Independent aggregation from embedded occupation-area rows; tolerance 1e-8 |
| Recalculate regional_employment_contribution | All area values agree | 28/28 agree | PASS | Independent aggregation from embedded occupation-area rows; tolerance 1e-8 |
| Recalculate regional_wage_contribution | All area values agree | 28/28 agree | PASS | Independent aggregation from embedded occupation-area rows; tolerance 1e-8 |
| Recalculate regional_outlook_contribution | All area values agree | 28/28 agree | PASS | Independent aggregation from embedded occupation-area rows; tolerance 1e-8 |
| Recalculate map regional_priority_score | All area values agree | 28/28 agree | PASS | Independent aggregation from embedded occupation-area rows; tolerance 1e-8 |
| Recalculate map employment_coverage | All area values agree | 28/28 agree | PASS | Independent aggregation from embedded occupation-area rows; tolerance 1e-8 |
| Recalculate map summary_record_coverage | All area values agree | 28/28 agree | PASS | Independent aggregation from embedded occupation-area rows; tolerance 1e-8 |
| Recalculate map summary_record_count | All area values agree | 28/28 agree | PASS | Independent aggregation from embedded occupation-area rows; tolerance 1e-8 |
| Recalculate map summary_scored_record_count | All area values agree | 28/28 agree | PASS | Independent aggregation from embedded occupation-area rows; tolerance 1e-8 |
| Recalculate map record_coverage | All area values agree | 28/28 agree | PASS | Independent aggregation from embedded occupation-area rows; tolerance 1e-8 |
| Recalculate component sum | All area values agree | 28/28 agree | PASS | Independent aggregation from embedded occupation-area rows; tolerance 1e-8 |
| Regional ranking and order | Descending unrounded weighted score, AREA tie-break | ['41940', '41860', '31080', '41740', '40900'] | PASS | D.areas and iframe regions |
| Original workbook reconciliation | Independently verified | final_cleaned_core.xlsx not supplied; embedded rows are not independent source provenance | NOT RUN | Missing input or unavailable execution environment |
| Official geometry verification | Independently verified | County crosswalk, GeoJSON, source archive and geography audit not supplied | NOT RUN | Missing input or unavailable execution environment |
| Remaining browser checks | Independently verified | Page.goto: net::ERR_BLOCKED_BY_ADMINISTRATOR at file:///mnt/data/skillwork/AI_Workforce_Investment_Planner.html Call log:   - navigating to "file:///mnt/data/skillwork/AI_Workforce_Investment_Planner.html", waiting until "load"  | NOT RUN | Missing input or unavailable execution environment |

## Representative numerical checks

| AREA | Median | Top | Coverage % | Records | Weighted score |
|---|---:|---:|---:|---:|---:|
| 41940 | 55.7166 | 92.5833 | 86.6554 | 592 | 69.5267 |
| 31080 | 58.9137 | 93.6134 | 84.3501 | 754 | 68.3509 |
| 0600003 | 44.6974 | 83.9894 | 88.6628 | 344 | 55.4332 |

## Findings and recommended follow-up

- All 28 area aggregates, rank order and four contribution sums agree with independent calculations from embedded rows. This is not source-workbook verification.
- Static inspection: the tooltip shows the selected metric, counts, coverage, weighted rank/score and known employment coverage, but does not always show both median and top scores simultaneously as requested in the original prompt. Consider adding both, or document an intentional simplification. Browser observation and team decision pending.
- The original prompt describes five-component v1.0 scoring; embedded configuration and current UI use four-component v2.0. Recommend updating or labeling the old prompt as historical; do not revert the current score merely to match the old prompt.
- Verify source workbook, county crosswalk, geometry audit, live site, pan/mobile/hover behavior and absent edge cases before claiming complete validation. Run the browser test locally and capture screenshots for all four metrics.
- Team acceptance/rejection and resulting fixes: pending actual team decision and recheck. Do not describe suggestions as implemented until verified.
