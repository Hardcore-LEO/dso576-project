# Table, filters, pagination, and CSV export

**Owner:** Yunyi Zhang  
**Section:** 05 Browse occupation × area records  
**Audit date:** December 4, 2026 (America/Los_Angeles)  
**Overall outcome:** **FAIL — the tested GitHub HTML does not initialize the records table.** Source-to-embedded-data reconciliation passes; dependent UI and download checks remain NOT VERIFIED.

## 1. Exact inputs and scope

- Repository: https://github.com/Hardcore-LEO/dso576-project
- Branch: `Qiyue-Zhao`
- Commit: `433b9b7db7f6d4b8eb1d43d816a64ea8f243186b`
- Tested file: [dashboard_final_revised/AI_Workforce_Investment_Planner.html](https://github.com/Hardcore-LEO/dso576-project/blob/433b9b7db7f6d4b8eb1d43d816a64ea8f243186b/dashboard_final_revised/AI_Workforce_Investment_Planner.html)
- Independent source: [final_cleaned_core.xlsx](https://docs.google.com/spreadsheets/d/1C7jQB6IQvlVwZQU-kisjqAyjTR2-6a66/edit), worksheet `cleaned_data`, downloaded read-only from Google Drive.
- Browser run: Chrome, unchanged pinned HTML served locally over HTTP; this is **not** a test of the later live Streamlit deployment.
- Browser error capture timestamp: `2026-12-04T08:23:17Z`; source comparison timestamp: `2026-12-04T08:25:53Z`.

| Artifact | SHA256 |
| --- | --- |
| Tested GitHub HTML | `366483140d10ecdc18e5e90686b4f732fd739dc801f1d1877f3c13dbad7075ba` |
| Downloaded workbook | `a261f94835f13e5fcb485b7df87cc7ed8015308bd0eb750d0a4e2f0566b8f209` |

The app declares a different original XLSX hash (`fff5d5f578cb1f864f669de6cca7d37d5f4cab4f5fd515ac155649c3b344ba3f`). A Google export can rewrite the XLSX container, so this audit compares worksheet content, not binary workbook identity. All content checks described below pass. It does not certify that the downloaded XLSX bytes are the original uploaded bytes.

This audit owns Section 05 only. It checks the preservation of precomputed scores/ranks during selection and export; independent mathematical validation of the scoring formula belongs to the scoring skill. The workbook has no score/rank columns.

## 2. Results with evidence

| Check | Expected | Observed | Result / evidence |
| --- | --- | --- | --- |
| Original record coverage | Same unique `(release, AREA, OCC_CODE)` records in workbook and embedded app JSON | 11,847 on each side; 11,847 matched; zero unmatched; zero duplicate keys | **PASS**, `evidence/source-checks.json` |
| Original fields | Matching area class/title and all five numeric source fields | Zero mismatches, numeric tolerance `rtol=1e-12, atol=1e-12`, including matching missingness | **PASS**, `evidence/source-checks.json` |
| Approved occupation label cleanup | `Data Scientists` becomes `Data Scientist` for `15-2051`, code unchanged | 23 source rows normalized for comparison; zero remaining title mismatches | **PASS**, `evidence/source-checks.json` |
| Table initialization | Header, records, match count, and page label should populate | `#records` and match/page labels empty; zero table body rows | **FAIL**, `evidence/section05-runtime.png`, `evidence/browser-observations.json` |
| Runtime prerequisites | App JavaScript should run without initialization errors | `SyntaxError: Invalid regular expression: missing /`, then `ReferenceError: Plotly is not defined` | **FAIL**, `evidence/app-runtime-errors.json` |
| Apply employment filter | After entering 10,000 and clicking Apply Range, matching rows/count should render | Table remained empty and count/page labels remained blank | **FAIL** for observed nonresponse; filtering correctness **NOT VERIFIED**, `evidence/browser-observations.json` |
| Occupation/area selection, search, inclusive bounds, missing employment, invalid/zero-result handling, reset | Operable UI matching independently selected source rows | Cannot meaningfully exercise without initialized table/options | **NOT VERIFIED**, blocked by initialization defect |
| Pagination and column toggle | Correct 50-row pages, boundaries, unchanged records and scores | Cannot meaningfully exercise on empty table | **NOT VERIFIED**, blocked by initialization defect |
| Actual CSV and score/rank preservation | Actual browser download matches all selected source rows and unchanged embedded score/rank values | No actual CSV obtained; no generated expected file was substituted | **NOT VERIFIED**, blocked by initialization defect |
| Validator behavior | Good fixtures pass; deliberately corrupted fixtures fail | Correctly detects a dropped row, changed rank, and lost leading zero; tests inclusive bounds, OR/AND selection, missing employment | **PASS**, `evidence/validator-self-test.txt` |

The embedded data contains 10,487 scored rows, 1,360 unscored rows, and 215 rows with missing employment. These counts describe data, **not successful table rendering**.

## 3. Defect to hand to the app owner

**S4-01 — High priority: the pinned revised standalone HTML fails during JavaScript initialization.**

Reproduce by serving the exact file from commit `433b9b7`, opening it in Chrome, and navigating to Section 05. The browser reports an invalid regular expression followed by `Plotly is not defined` (the latter points to the app HTML at line 3784). Section 05 has no rendered table rows, matching count, or page label. Entering an employment minimum of 10,000 and clicking Apply Range does not populate it.

Impact: a user cannot reliably browse, select, paginate, or export the intended records in this tested artifact. Correct embedded data alone does not make the delivered app usable.

Suggested next action: have the app owner inspect/regenerate the bundled plotting script from an intact dependency and regenerate the HTML without altering its contents during transfer. This is a proposed fix direction, not a confirmed root-cause repair. Then rerun browser checks on the repaired commit and the actual deployed app. This audit did **not** modify app code, source data, GitHub, or deployment.

The user's local `AI_Workforce_Investment_Planner (2).html` had identical embedded data but different overall bytes in the preceding provenance check. Do not substitute that file for this tested commit or assume the live deployment shares this defect without testing it.

## 4. Ready-to-run cases after initialization is repaired

These expected counts were derived from the confirmed source data and pinned baseline; they are **not observed UI passes**. Recompute after a data update.

| Case | Expected for this snapshot | What to check in the actual UI |
| --- | --- | --- |
| No filters | 11,847 rows, 237 pages, last page 47 rows | Counts, first/last page, Previous/Next disabled boundaries; export all 11,847 |
| Occupation `15-1232` | 28 rows | Selection applies; search alone does not apply a filter |
| Occupations `15-1232` OR `43-9021` | 53 rows, two pages of 50 and 3 | OR behavior; downloaded CSV includes all 53, not only 50 |
| Area `31080` | 754 rows, 16 pages | Area selection, pagination, current page returns to 1 after new filters |
| Area `31080` AND occupation `43-9021` | One row; employment 5,900; original global rank 42; score about 88.8 displayed | AND behavior; global rank stays 42, not 1; raw score remains unrounded in CSV |
| Employment 10,000–20,000 | 195 rows | Both limits inclusive, missing employment excluded |
| Employment exactly 5,900 | 3 rows | `min == max` accepted and inclusive |
| No employment bounds | Retain 215 rows with missing employment in the baseline | Missing remains missing, not zero |
| Invalid or empty-result range | Reject invalid input / retain prior valid state with clear message | Negative, fractional, min greater than max, and minimum above all employment values |
| Leading-zero and unscored records | Preserve area code such as `0600003`; preserve missing score/rank on unscored rows | Read CSV identifiers as strings; missing numeric values blank |
| Reset / toggle columns | Reset restores all rows and clears filters/searches; toggle changes columns only | Scores, ranks, and selected row set unchanged by column toggle |

## 5. Use and rerun instructions

The Drive folder contains `SKILL.md`, `validate.py`, this report, and `supporting-evidence.zip`. Extract the archive beside the three files to restore `inputs/` and `evidence/`. The inputs are read-only snapshots; use an updated HTML and record its commit/hash when retesting a repair.

Dependencies: Python 3.10+, pandas, NumPy, openpyxl. In a project using uv, add any missing dependencies to that project's environment rather than changing system Python.

```bash
python validate.py --self-test
python validate.py --source inputs/final_cleaned_core.xlsx --html inputs/AI_Workforce_Investment_Planner.html --out evidence/source-checks-rerun.json
python -m http.server 8876 --bind 127.0.0.1 --directory inputs
```

Open `http://127.0.0.1:8876/AI_Workforce_Investment_Planner.html` in the browser and perform the cases above. The server command runs until stopped. After the UI works, select the two occupations and download the actual CSV; then run:

```bash
python validate.py --source inputs/final_cleaned_core.xlsx --html inputs/AI_Workforce_Investment_Planner.html --csv workforce_priority_filtered.csv --occupation 15-1232 --occupation 43-9021 --out evidence/export-checks.json
```

The script checks all source columns against an independent source selection, then all embedded fields for score/rank and other-value preservation. A script exit code of zero only means the supplied automated comparisons passed; absence of `--csv` explicitly produces NOT VERIFIED for exports and does not verify the UI. Browser evidence must be recorded separately.

## 6. PORTS and contribution

This skill applies the course's five elements: **Purpose** (correct record inspection/export for the workforce planner), **Outputs** (evidence-based report), **Rules** (selection, missingness, no reranking, complete exports), **Tools** (browser plus deterministic Python comparisons), and **Sources** (confirmed workbook, versioned app, course instructions).

The skill was used on the real revised artifact: it reconciled all source records and exposed a browser initialization failure that a data-only check would miss. The resulting improvement is a reusable validation procedure and an actionable defect report, not a claimed app repair. The human teammate should review and record their actual accepted and changed/rejected AI suggestions for the Phase 5 response letter; this report does not invent those decisions.

**Handoff:** resolve S4-01, rerun the pending cases, attach real CSV evidence, and check the no-login deployed app before claiming that Section 05 passed. No conclusion about other sections or overall deployment readiness is established here.
