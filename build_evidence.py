import json
import sqlite3
import pandas as pd

conn = sqlite3.connect("variance_audit.db")
v = pd.read_sql("SELECT * FROM variance", conn)
t = pd.read_sql("SELECT * FROM transactions", conn)
conn.close()

flagged = pd.read_csv("flagged_anomalies.csv")
cases = []

for i, r in flagged.iterrows():
    tx = t[(t["month"] == r["month"]) & (t["department"] == r["department"])
           & (t["account"] == r["account"])].sort_values("amount_aed", ascending=False)
    hist = v[(v["department"] == r["department"]) & (v["account"] == r["account"])
             & (v["month"] < r["month"])].tail(3)
    cases.append({
        "case_id": i + 1,
        "month": r["month"],
        "department": r["department"],
        "account": r["account"],
        "budget_aed": float(r["budget_aed"]),
        "actual_aed": float(r["actual_aed"]),
        "variance_pct": float(r["variance_pct"]),
        "rules_triggered": r["reasons"],
        "last_3_months_avg_actual": round(float(hist["actual_aed"].mean()), 2) if len(hist) else None,
        "top_transactions": tx.head(5)[["invoice_no", "date", "vendor", "amount_aed", "description"]].to_dict("records"),
    })

with open("evidence.json", "w", encoding="utf-8") as f:
    json.dump(cases, f, indent=2, default=str)

print("Cases saved:", len(cases))
print("\nCase 1 preview:")
print(json.dumps(cases[0], indent=2, default=str))