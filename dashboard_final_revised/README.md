# AI Workforce Investment Planner

The Streamlit deployment package is located in [`AI_Workforce_Streamlit/`](AI_Workforce_Streamlit/).

Use `dashboard_final/AI_Workforce_Streamlit/streamlit_app.py` as the Streamlit Community Cloud main file path. Complete setup, local testing, deployment, and verification instructions are provided in the package README.


## Feedback revision

- Occupation filters now show job titles without appending SOC codes. Data Scientists is normalized to Data Scientist in the bundled data, including tables and CSV exports. OCC_CODE retains the original identifier (15-2051).
- Added Job decline ranking, showing the top 20, top 50, or all 214 declining occupations by percentage decline. Each occupation is counted once across areas; missing, zero, and positive changes are excluded. The chart includes occupations without priority scores and is independent of table filters.
- The source projection horizon remains unconfirmed and is stated below the chart. Declines are not presented as observed AI-caused job losses.
- Both standalone and Streamlit HTML copies are synchronized. All 11,847 rows retain their original numeric values, codes, scores, and ranks.
- Validation: JavaScript syntax and initialization with DOM/Plotly stubs, ranking order, deduplication, missing/zero/growth handling, and data preservation passed. Browser visual verification was not available.

To open directly, use AI_Workforce_Investment_Planner.html. To run from this extracted folder:

```powershell
python -m pip install -r AI_Workforce_Streamlit/requirements.txt
python -m streamlit run AI_Workforce_Streamlit/streamlit_app.py
```

- Area filter labels now display area names only; AREA identifiers are retained for filtering, tables, and CSV exports.
