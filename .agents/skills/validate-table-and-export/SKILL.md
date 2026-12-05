---
name: validate-table-and-export
description: Validate Section 05 of the AI Workforce Investment Planner against the final cleaned workbook, including record filters, pagination, unchanged scores and ranks, and actual CSV downloads. Use for this section's audit and regression checks.
---

# Validate table and export

## Purpose
Check that **05 Browse occupation × area records** lets the California workforce planner inspect and export the correct records. Own the table, occupation/area/employment controls, pagination, reset, column toggle, and CSV export. Other skills own charts and independent score construction.

## Outputs
Produce `VALIDATION_REPORT.md` with input versions/hashes, expected versus actual results, evidence paths, defects, and remaining checks. Use PASS, FAIL, and NOT VERIFIED explicitly. Distinguish source reconciliation, source-code inspection, browser observations, and actual CSV comparisons. A successful data check does not establish that the interface works.

## Rules
- Use the user-confirmed `final_cleaned_core.xlsx`, sheet `cleaned_data`, as the independent source of the eleven original fields. Preserve `release`, `AREA`, and `OCC_CODE` as strings; the three together identify a record.
- The approved title cleanup is `Data Scientists` → `Data Scientist` for SOC `15-2051`. Keep the code. Document any further title change rather than silently accepting it.
- Occupations are OR selections; areas are OR selections; combine occupation, area, and employment constraints with AND. Empty selection sets mean all. Employment bounds are inclusive. Missing employment is retained without bounds and excluded when a bound is applied.
- Search narrows the available choices; it is not itself an applied occupation/area filter. Apply Range commits employment inputs. Verify the actual controls, not just a duplicated Python calculation.
- The current app rejects combinations with zero source records and retains the previous valid filters/table. Verify the message and restored controls; do not require an empty table unless the team changes this contract.
- Successful filter changes return to page 1; page size is 50. Reset clears searches, checkboxes, and bounds and restores the full table. Verify Previous/Next boundaries and the final partial page.
- Table filters must preserve existing full-reference `priority_score` and `global_rank`. Compare to the pinned embedded baseline for preservation; this is not independent verification of the scoring formula.
- A CSV must contain **all matching rows across pages**, all export columns, original numeric precision, blank missing values, and intact identifiers. Capture a real browser download. Do not create an expected CSV and call it actual output.
- Select records using unrounded values. Display rounding, currency, percent suffixes, and missing-value dashes do not alter raw CSV values. `claude_usage_pct` is already in percentage points.
- Stop interactive checks if rendering or initialization fails; save the browser errors and screenshot, report FAIL for the observed failure and NOT VERIFIED for dependent interactions. Never mark blocked checks as passed.
- Do not edit the app, source data, GitHub, deployment, or sharing permissions as part of validation. Report defects for the team to fix.

## Tools
Use a browser to operate the real app and download CSVs. Use `validate.py` with Python 3.10+, pandas, NumPy, and openpyxl for independent data comparisons. The script reads local inputs, writes evidence summaries, and exits 1 on failed checks or 2 on invalid inputs. It does not drive the browser or certify UI behavior.

```bash
python validate.py --self-test
python validate.py --source final_cleaned_core.xlsx --html AI_Workforce_Investment_Planner.html --out evidence/source-checks.json
# After choosing these two occupations in the actual browser and downloading:
python validate.py --source final_cleaned_core.xlsx --html AI_Workforce_Investment_Planner.html --csv workforce_priority_filtered.csv --occupation 15-1232 --occupation 43-9021 --out evidence/export-checks.json
# Other supported selectors: --area 31080 --employment-min 10000 --employment-max 20000
```

## Sources
- Workbook: https://docs.google.com/spreadsheets/d/1C7jQB6IQvlVwZQU-kisjqAyjTR2-6a66/edit
- App: `dashboard_final_revised/AI_Workforce_Investment_Planner.html`, branch `Qiyue-Zhao`, repository https://github.com/Hardcore-LEO/dso576-project . Record the actual commit and SHA256 on every run; the initial audit used `433b9b7db7f6d4b8eb1d43d816a64ea8f243186b`.
- Course sources: Phase 5 instruction and Module 13 PORTS workflow, supplied by the user. This procedure implements Purpose, Outputs, Rules, Tools, Sources explicitly.
- The source workbook does not contain priority scores/ranks. Obtain the scoring skill's independently accepted baseline if mathematical score correctness is requested.

## Browser cases and stopping rule
First confirm the table renders. If it does, compare baseline and filtered records to the independent source; exercise a single occupation, multiple occupations, a single area, combined area+occupation, inclusive exact bounds, missing employment, invalid bounds, zero-result rejection, search, reset, pagination, and column toggle. Download baseline and a selection larger than 50 rows. Include an unscored row and an area code with a leading zero. Derive expectations dynamically with the script, rather than assuming fixed counts after future data updates.

For the initial data, useful regression cases are two occupations `15-1232` OR `43-9021` (53 records) and area `31080` AND occupation `43-9021` (one record; global rank stays 42). These are reference examples, not universal acceptance constants.

Finish when all in-scope cases have evidence or an explicit reason they remain NOT VERIFIED. Hand findings to the coordinating agent with the tested commit, report path, and any blocking defect. Do not state that a later live deployment is validated by an earlier local-file run.
