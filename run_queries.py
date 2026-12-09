import os
import sqlite3
import pandas as pd

conn = sqlite3.connect("variance_audit.db")
os.makedirs("powerbi_data", exist_ok=True)

# Root causes ko database me daalo
pd.read_csv("root_causes.csv").to_sql("root_causes", conn, if_exists="replace", index=False)

queries = {
    "variance_full": """
        SELECT month, department, account, budget_aed, actual_aed,
               variance_aed, variance_pct, txn_count, status
        FROM variance
    """,
    "monthly_trend": """
        SELECT v.month,
               ROUND(SUM(v.budget_aed), 0) AS budget_aed,
               ROUND(SUM(v.actual_aed), 0) AS actual_aed,
               ROUND(SUM(v.actual_aed) - SUM(v.budget_aed), 0) AS variance_aed,
               ROUND((SUM(v.actual_aed) - SUM(v.budget_aed)) * 100.0 / SUM(v.budget_aed), 2) AS variance_pct,
               (SELECT COUNT(*) FROM root_causes r WHERE r.month = v.month) AS flagged_cases
        FROM variance v GROUP BY v.month ORDER BY v.month
    """,
    "dept_summary": """
        SELECT v.department,
               ROUND(SUM(v.budget_aed), 0) AS budget_aed,
               ROUND(SUM(v.actual_aed), 0) AS actual_aed,
               ROUND(SUM(v.actual_aed) - SUM(v.budget_aed), 0) AS variance_aed,
               ROUND((SUM(v.actual_aed) - SUM(v.budget_aed)) * 100.0 / SUM(v.budget_aed), 2) AS variance_pct,
               (SELECT COUNT(*) FROM root_causes r WHERE r.department = v.department) AS flagged_cases
        FROM variance v GROUP BY v.department ORDER BY variance_aed DESC
    """,
    "account_summary": """
        SELECT v.account,
               ROUND(SUM(v.budget_aed), 0) AS budget_aed,
               ROUND(SUM(v.actual_aed), 0) AS actual_aed,
               ROUND(SUM(v.actual_aed) - SUM(v.budget_aed), 0) AS variance_aed,
               ROUND((SUM(v.actual_aed) - SUM(v.budget_aed)) * 100.0 / SUM(v.budget_aed), 2) AS variance_pct
        FROM variance v GROUP BY v.account ORDER BY variance_aed DESC
    """,
    "dept_month_heatmap": """
        SELECT department, month,
               ROUND((SUM(actual_aed) - SUM(budget_aed)) * 100.0 / SUM(budget_aed), 2) AS variance_pct
        FROM variance GROUP BY department, month
    """,
    "anomaly_cases": """
        SELECT case_id, month, department, account, budget_aed, actual_aed,
               variance_aed, variance_pct, rules_hit, reasons,
               verdict, severity, root_cause, evidence, recommended_action, confidence
        FROM root_causes ORDER BY rules_hit DESC, ABS(variance_pct) DESC
    """,
    "verdict_summary": """
        SELECT verdict, severity, COUNT(*) AS cases,
               ROUND(SUM(variance_aed), 0) AS total_variance_aed
        FROM root_causes GROUP BY verdict, severity ORDER BY cases DESC
    """,
    "top_vendors": """
        SELECT vendor, COUNT(*) AS txn_count,
               ROUND(SUM(amount_aed), 0) AS total_spend_aed
        FROM transactions GROUP BY vendor ORDER BY total_spend_aed DESC
    """,
}

for name, q in queries.items():
    df = pd.read_sql(q, conn)
    df.to_csv(f"powerbi_data/{name}.csv", index=False)
    print(f"{name}.csv saved ({len(df)} rows)")

pd.set_option("display.width", 200)
print("\n--- Department summary ---")
print(pd.read_sql(queries["dept_summary"], conn).to_string(index=False))
print("\n--- Verdict summary ---")
print(pd.read_sql(queries["verdict_summary"], conn).to_string(index=False))
print("\n--- Case-wise verdicts ---")
print(pd.read_sql("SELECT case_id, month, department, account, verdict, severity, confidence FROM root_causes ORDER BY case_id", conn).to_string(index=False))
conn.close()