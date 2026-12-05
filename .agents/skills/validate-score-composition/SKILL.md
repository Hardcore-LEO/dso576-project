---
name: validate-score-composition
description: Audit the AI Workforce Investment Planner's scope, data coverage, and record-components priority-score composition chart against embedded data and the cleaned workbook.
---

# Purpose

Validate only the assigned sections: scope/data coverage and **What makes up a high score?** (`record-components`). Do not validate the score distribution, histogram, decline chart, regional charts, map, table, or CSV export.

# Outputs

Produce `VALIDATION_REPORT.md`, JSON/CSV evidence, self-test output, runtime/browser observations, and exact input SHA-256 hashes. Use `PASS`, `FAIL`, and `NOT VERIFIED`; distinguish independent calculations, isolated JavaScript traces, and browser observations.

Use the team's exact report table:

| Check performed | Expected result | Actual result | Pass/Fail | Evidence |
| --- | --- | --- | --- | --- |

# Rules

- Use `#embedded-data` in the current standalone HTML as the dashboard baseline and reconcile all eleven source fields to `final_cleaned_core.xlsx`, sheet `cleaned_data`, when supplied. Preserve string identifiers, leading zeros, nulls, and original units. Allow only the documented `15-2051` title cleanup.
- Independently calculate record count, distinct occupations, distinct areas, release, missing values, eligible/ineligible records, scored/unscored records, and coverage. For v2.0 require finite exposure, employment, wage, and employment-change values; exposure must be nonnegative and employment/wage positive. Never impute missing values.
- Validate `record-components`: sort eligible records by unrounded priority score with deterministic tie-breaking, deduplicate by `OCC_CODE`, retain the highest-ranked area record for each occupation, and verify SOC codes, titles, areas, ranks, scores, hover values, order, all four contribution fields, and contribution sums within tolerance.
- Validate the currently fixed Top 12 independently. Require Top 20, Top 50, and All controls for this chart; report each missing option as a separate dashboard `FAIL`, not as a validator failure.
- Exercise unrelated occupation, area, employment, map-metric, and reset controls only to confirm they do not alter the assigned scope summary or composition chart. Do not validate those controls' own outputs.
- Include deliberate invalid fixtures for missing/zero/nonfinite values, duplicate keys, repeated occupations, unsorted records, ties, wrong contribution totals, wrong occupation selection/order, wrong highest-ranked area, missing controls, and filter interference.

# Tools

Use Python standard library and Node.js when available. Do not require Streamlit, Playwright, public deployment, or dashboard/workbook edits. Run:

```powershell
python validate.py --self-test
python validate.py --source supporting-evidence/inputs/final_cleaned_core.xlsx --html supporting-evidence/inputs/AI_Workforce_Investment_Planner.html --out supporting-evidence/evidence/source-checks.json
```

The validator exits `1` for genuine dashboard failures, `2` for invalid inputs, and preserves completed evidence. Missing browser or JavaScript execution is `NOT VERIFIED`; it is never reported as passing.

# Sources

Use only the current HTML and workbook snapshots in `supporting-evidence/inputs/`. Refresh `supporting-evidence/evidence/` after input or validator changes. Do not reuse older HTML or another contributor's evidence without labeling provenance.

# Validation Workflow

Run the validator, preserve its exit code, and report stable IDs: `SCOPE-01`/`SCOPE-02`, `COVERAGE-01`/`COVERAGE-02`, `COMP-01` through `COMP-06`, `CTRL-01` through `CTRL-03`, `PRESENT-01`, and `FILTER-01`. Include defects with reproduction and recheck advice, a Phase 5 advice log with team decisions only when known, and a coordinator handoff listing failures and blocked checks. Missing Top 20, Top 50, or All controls are individual dashboard `FAIL` findings. Never claim unexecuted JavaScript or browser checks passed.
