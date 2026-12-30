# Financial Variance & Anomaly Auditor (AI Root Cause Agent)

[![Live Demo](https://img.shields.io/badge/LIVE_DEMO-Streamlit-00ffa3?style=flat-square&logo=streamlit&logoColor=000000)](https://finance-variance-anomaly-auditor.streamlit.app/)
[![Stack](https://img.shields.io/badge/STACK-Python_|_SQLite_|_Power_BI_|_Gemini-05070c?style=flat-square&logoColor=eef4ff)](#tech-stack)

An automated auditor that compares budget vs actual spend, flags suspicious variances with simple rules (no machine learning), and uses Gemini to explain the likely root cause of each flagged case with evidence from the transactions.

**Live demo:** https://finance-variance-anomaly-auditor.streamlit.app/

![Overview dashboard](screenshots/overview.png)
![Anomaly deep dive](screenshots/deep_dive.png)

## What it does

1. Compares actual spend with budget for every month, department and account (576 budget lines, 2,624 transactions, FY2025, AED).
2. Flags suspicious rows with five rules: large variance (10% or more and over AED 2,000), statistical outlier (z-score 2.5 or more), duplicate invoice, round-number payment (over AED 10,000), and one-time vendor.
3. Builds a case file for each flagged row (top transactions, last 3 months average) and sends it to Gemini.
4. Gemini returns a verdict, severity, plain-English root cause, evidence and a recommended action. It is told to use only the evidence and to say "unverified" when the data does not explain a spike.
5. Everything is shown in a Power BI dashboard (2 pages) and a Streamlit app.

## Key numbers

| Metric | Value |
|---|---|
| Total budget | AED 15,681,000 |
| Total actual | AED 15,925,195 |
| Overall variance | +AED 244,195 (+1.56%) |
| Largest overspend | IT, +AED 89,282 (+3.17%) |
| Only department under budget | Finance, -AED 20,496 (-1.00%) |
| Flagged cases | 12 |

## How accurate is it?

The dataset is synthetic with 8 anomalies planted on purpose (overspends, a duplicate invoice, a missed invoice, a one-time vendor payment), so the answer key is known.

| Check | Result |
|---|---|
| Planted anomalies caught by the rules | 8 / 8 |
| Flagged rows with no planted anomaly (false alarms) | 3 of 12 |
| False alarms Gemini correctly dismissed | 2 of 3 |
| Manual review of Gemini output (12 cases): facts correct | 11 / 12 (91.7%) |
| Manual review: verdict correct | 10 / 12 (83.3%) |
| Manual review: recommended action useful | 11 / 12 (91.7%) |
| Manual review: all three correct | 9 / 12 (75.0%) |

### What went wrong (honest notes)

- In the duplicate-invoice case, Gemini also named three normal invoices as duplicates. Only INV-000960 was a real duplicate.
- The same duplicate shows up in two months (31 May and 2 June). For the May half, Gemini said "likely false positive".
- Gemini called a +10.2% rent variance an overspend, although nothing was planted there.
- The department-level heatmap hides account-level anomalies. For example, a +59% utilities spike is only +1.9% for the whole Operations department. The case view works at account level to avoid this.

## Limitations

- The data is synthetic and the planted anomalies are large (60% to 300%). Real books have smaller and subtler problems, so real-world accuracy will be lower.
- Rule thresholds were chosen by hand for this dataset.
- Gemini can make factual mistakes. Treat its output as a first draft for an auditor, never as a final finding.

## Tech stack

Python (pandas), SQLite and SQL, Power BI, Streamlit and Plotly, Gemini API (`google-genai`).

## Project structure

| File | Purpose |
|---|---|
| `generate_data.py` | Creates the synthetic budget and transactions data with planted anomalies |
| `check_data.py`, `load_sqlite.py` | Data quality checks and loading into SQLite |
| `variance.py` | Variance calculation (actual minus budget, percent, status) |
| `detect_anomalies.py` | Five rule-based checks, writes `flagged_anomalies.csv` |
| `build_evidence.py` | Builds a case file for each flagged row |
| `root_cause_agent.py` | Gemini root cause agent, saves `root_causes.csv` |
| `run_queries.py` | SQL queries that create the Power BI input CSVs |
| `check_accuracy.py`, `make_rating_sheet.py`, `score_ratings.py` | Accuracy check against the answer key and manual rating |
| `audit_engine.py`, `app.py` | Streamlit app (dashboard, case explorer, audit your own data) |
| `project9_dashboard.pbix` | Power BI dashboard |

## Run it locally

```bash
pip install -r requirements.txt
python -m streamlit run app.py
```

The "Audit your own data" page accepts a budget CSV (`month`, `department`, `account`, `budget_aed`) and a transactions CSV (`invoice_no`, `date`, `department`, `account`, `vendor`, `amount_aed`). Gemini explanations are optional and need your own API key, which is used only for that session.
