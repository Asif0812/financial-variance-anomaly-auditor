import sqlite3
import pandas as pd

b = pd.read_csv("budget.csv")
t = pd.read_csv("transactions.csv", parse_dates=["date"])
t["month"] = t["date"].dt.strftime("%Y-%m")
t["date"] = t["date"].dt.strftime("%Y-%m-%d")

conn = sqlite3.connect("variance_audit.db")
b.to_sql("budget", conn, if_exists="replace", index=False)
t.to_sql("transactions", conn, if_exists="replace", index=False)

cur = conn.cursor()
print("budget rows       :", cur.execute("SELECT COUNT(*) FROM budget").fetchone()[0])
print("transactions rows :", cur.execute("SELECT COUNT(*) FROM transactions").fetchone()[0])
print("\nSample join (Jan 2025, Marketing):")
for row in cur.execute("""
    SELECT b.account, b.budget_aed, ROUND(SUM(t.amount_aed), 2) AS actual_aed
    FROM budget b
    JOIN transactions t
      ON t.month = b.month AND t.department = b.department AND t.account = b.account
    WHERE b.month = '2025-01' AND b.department = 'Marketing'
    GROUP BY b.account, b.budget_aed
"""):
    print(row)
conn.close()