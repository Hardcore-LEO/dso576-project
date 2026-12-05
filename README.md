# AI Workforce Investment Planner

A decision-support dashboard for California workforce planning. It ranks occupation × area records by a **Workforce Transition Priority Score** so planners can pick where to look first for AI upskilling and transition support.

The score is a screening aid for further review, not a forecast of AI job loss or an automatic funding decision.

## Repository structure

```text
.
├── app/                         Deployed Streamlit app
│   ├── streamlit_app.py         Entry point (Streamlit main file path)
│   ├── AI_Workforce_Investment_Planner.html   Dashboard with embedded data and scores
│   └── requirements.txt
├── data_pipeline/
│   ├── data_clean_new.py        Cleans and merges the raw sources
│   └── sample/                  56-row sample of the cleaned, scored data
├── .codex/agents/               Validation coordinator agent
├── .agents/skills/              Four validation skills, one per dashboard section
├── validation/run_all.py        Runs all skills and writes a combined report
├── docs/
│   ├── dashboard_spec.md        Dashboard specification
│   ├── change-requests.md       Audit findings and change requests
│   └── planning/                Early project planning notes
└── archive/                     Earlier work kept for reference
```

## Data flow

```mermaid
flowchart LR
    A["Anthropic Economic Index<br/>Claude usage"] --> P
    B["Job exposure"] --> P
    C["BLS OEWS May 2025<br/>metro + nonmetro"] --> P
    D["BLS Employment Projections"] --> P
    P["data_clean_new.py"] --> X["final_cleaned_core.xlsx<br/>11,847 occupation × area records"]
    X --> H["Dashboard HTML<br/>data and scores embedded"]
    H --> S["streamlit_app.py"]
    S --> U["Live app"]
```

Raw sources and the full cleaned dataset are not stored in Git. `data_pipeline/sample/` holds a small sample.

## Priority score (v2.0)

```mermaid
flowchart LR
    R["Occupation × area record"] --> E{"Four indicators<br/>present and valid?"}
    E -- No --> N["Not scored<br/>shown as missing, never zero"]
    E -- Yes --> P["Percentile rank of each indicator<br/>across all 10,487 eligible records"]
    P --> W["Weighted sum<br/>Exposure 35.3% · Employment 35.3%<br/>Wage 11.8% · Weaker outlook 17.6%"]
    W --> S["Priority score 0–100<br/>and global rank"]
    S --> G["Regional score<br/>employment-weighted by area"]
```

Claude usage is shown as context only and does not affect the score.

## Dashboard sections

| Section | What it answers |
| --- | --- |
| 01 Scope & data coverage | What data is behind the dashboard and how complete it is |
| 02 What does the priority score mean? | How the score is built and which occupations score highest |
| 03 Priority score distribution | How scores are spread across all scored records |
| Job decline ranking | Which occupations have the largest projected employment decline |
| 04 Explore California areas | How the 28 OEWS areas compare on a map and in a fixed ranking |
| 05 Browse occupation × area records | Filter, page through and export individual records |

## Validation

```mermaid
flowchart TD
    C["Coordinator agent<br/>.codex/agents/"] --> R["validation/run_all.py"]
    R --> S1["validate-score-composition<br/>01–02"]
    R --> S2["validate-distribution-and-decline<br/>03 + decline"]
    R --> S3["validate-regional-map<br/>04"]
    R --> S4["validate-table-and-export<br/>05"]
    S1 & S2 & S3 & S4 --> F{"Any FAIL?"}
    F -- Yes --> I["Independent recheck"]
    I --> V["Dashboard defect or validator defect"]
    F -- No --> O["Combined report"]
    V --> O
```

Every check is reported as PASS, FAIL or NOT VERIFIED in one table format: Check performed → Expected result → Actual result → Pass/Fail → Evidence.

## Run locally

```powershell
python -m pip install -r app/requirements.txt
python -m streamlit run app/streamlit_app.py
```

Run the validation (needs the local `final_cleaned_core.xlsx` in `data_pipeline/outputs/`, plus pandas and openpyxl):

```powershell
python validation/run_all.py
```

Rebuild the cleaned data from the raw sources:

```powershell
python data_pipeline/data_clean_new.py --source-dir <raw-data-folder>
```

## Limitations

- AI exposure is a global occupation-level measure applied to California areas, not a local observation.
- The projection horizon of the employment-change data is unconfirmed.
- 1,360 records lack a required indicator and are not scored.
