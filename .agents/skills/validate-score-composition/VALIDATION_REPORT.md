# Scope and priority-score composition validation

**Audit date:** 2026-12-04  
**Assigned sections:** scope/data coverage and **What makes up a high score?** (`record-components`)  
**Excluded:** histogram, employment decline, regional charts, map, table, and CSV export.

## Inputs and method

| Input | SHA-256 |
| --- | --- |
| `supporting-evidence/inputs/AI_Workforce_Investment_Planner.html` | `352c3c47f0d745d798909525be73086938ba506303309ff2ba151db7fa24b4cd` |
| `supporting-evidence/inputs/final_cleaned_core.xlsx`, `cleaned_data` | `a261f94835f13e5fcb485b7df87cc7ed8015308bd0eb750d0a4e2f0566b8f209` |

**Release:** May 2025. **Score version:** v2.0. **Test method:** independent Python calculations against embedded HTML data and workbook reconciliation. Node.js was unavailable; browser access was unavailable. No dashboard or workbook files were modified.

## Validation table

| Check performed | Expected result | Actual result | Pass/Fail | Evidence |
| --- | --- | --- | --- | --- |
| **SCOPE-01** Embedded keys | One nonblank string key per release-area-occupation record | 11,847 records; 0 duplicate keys | Pass | `source-checks.json` |
| **SCOPE-02** Workbook reconciliation | Eleven source fields match, allowing only documented title cleanup | 11,847 matched keys; 0 field mismatches after approved cleanup | Pass | `source-checks.json` |
| **COVERAGE-01** Eligibility/status | v2.0 eligibility agrees with scored status; unscored score/rank values are null | 10,487 eligible/scored; 1,360 unscored; no violations | Pass | `source-checks.json` |
| **COVERAGE-02** Scope counts and missingness | Counts, release, areas, occupations, missingness, and coverage reconcile to configuration | 783 occupations, 28 areas, 88.5203% coverage; missing counts independently match | Pass | `source-checks.json` |
| **COMP-01** Contribution values/totals | Four finite contributions sum to each unrounded priority score within 1e-9 | `exposure`, `employment`, `wage`, and `outlook` contributions present; 0 violations | Pass | `source-checks.json`; `expected-score-composition.csv` |
| **COMP-02** Composition markup | `record-components` and assigned supporting markup exist | Required composition markup present | Pass | `source-checks.json` |
| **COMP-03** Occupation deduplication/highest area | One record per SOC code; selected record has highest priority score for that occupation | 783 total distinct occupations; 694 distinct eligible scored occupations; highest-area check passed | Pass | `source-checks.json`; `expected-score-composition.csv` |
| **COMP-04** Ordering | Occupations descend by unrounded priority score | Independent ordering check passed | Pass | `source-checks.json`; `expected-score-composition.csv` |
| **COMP-05** Fixed Top 12 | Current fixed chart contains 12 distinct occupations in expected order | 12 distinct occupations selected; fixed Top 12 confirmed independently | Pass | `source-checks.json` |
| **COMP-06** Actual composition traces | Plotly traces match independent codes, areas, ranks, scores, hover data, and contributions | Not executed because Node.js is unavailable | Not tested | `app-runtime-errors.json` |
| **CTRL-01** Top 20 | A Top 20 control selects the first 20 distinct occupations | Control value `20` is absent | Fail | `source-checks.json`; `chart-validation.json` |
| **CTRL-02** Top 50 | A Top 50 control selects the first 50 distinct occupations | Control value `50` is absent | Fail | `source-checks.json`; `chart-validation.json` |
| **CTRL-03** All | An All control selects every distinct occupation | Control value `all` is absent | Fail | `source-checks.json`; `chart-validation.json` |
| **FILTER-01** Filter independence | Unrelated controls leave scope and composition chart unchanged | Not executed because Node.js/browser access is unavailable | Not tested | `browser-observations.json`; `app-runtime-errors.json` |
| **PRESENT-01** Presentation/rendering | Browser chart renders with correct labels and hover content | Browser observation unavailable | Not tested | `browser-observations.json` |

## Independent results

- Total records: **11,847**
- Eligible/scored: **10,487**
- Unscored: **1,360**
- Coverage: **88.5203%**
- Distinct occupations: **783**
- Distinct eligible scored occupations: **694**
- Distinct areas: **28**
- Missing values: `job_exposure` 1,037; `claude_usage_pct` 5,387; `TOT_EMP` 215; `A_MEAN` 169; `employment_change_pct` 0.

## Defects

### DEF-CTRL-01 — Missing Top 20 control

- **Impact:** Required composition view cannot display the first 20 distinct occupations.
- **Reproduction:** Open the tested HTML and inspect the composition controls; no option with value `20` is present.
- **Correction:** Add a Top 20 control that uses the same independent SOC deduplication, highest-ranked-area selection, contribution values, hover data, and ordering.
- **Recheck:** Rerun `CTRL-01`, `COMP-06`, and the filter-independence regression.

### DEF-CTRL-02 — Missing Top 50 control

- **Impact:** Required composition view cannot display the first 50 distinct occupations.
- **Reproduction:** Inspect the composition controls; no option with value `50` is present.
- **Correction/recheck:** Add the control and rerun `CTRL-02`, `COMP-06`, and filter independence.

### DEF-CTRL-03 — Missing All control

- **Impact:** Required composition view cannot display all distinct occupations.
- **Reproduction:** Inspect the composition controls; no option with value `all` is present.
- **Correction/recheck:** Add the control and rerun `CTRL-03`, `COMP-06`, and filter independence.

## Phase 5 advice log

| Suggestion | Decision | Reason/evidence |
| --- | --- | --- |
| Add Top 20/Top 50/All controls to `record-components` | Pending coordinator/team decision | Required controls are absent; see `CTRL-01` through `CTRL-03`. |
| Execute isolated JavaScript and browser checks | Pending environment access | Node.js and browser evidence were unavailable; no pass is claimed. |

No team acceptance, modification, or rejection decisions were invented.

## Coordinator handoff

- **Failures:** `CTRL-01`, `CTRL-02`, `CTRL-03`.
- **Blocked/not tested:** `COMP-06`, `FILTER-01`, `PRESENT-01`.
- **Passing core checks:** scope, coverage, eligibility, deduplication, highest-ranked-area selection, contribution values/totals, ordering, and fixed Top 12.
- **Priority rechecks:** add the three controls, then run the validator with Node.js and capture browser evidence for the exact HTML hash.

## Reproduction

```powershell
python validate.py --self-test
python validate.py --source supporting-evidence/inputs/final_cleaned_core.xlsx --html supporting-evidence/inputs/AI_Workforce_Investment_Planner.html --out supporting-evidence/evidence/source-checks.json
```

The validator returns `1` for the demonstrated missing controls, `2` for invalid inputs or execution errors, and preserves completed evidence.
