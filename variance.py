import sqlite3
import pandas as pd

conn = sqlite3.connect("variance_audit.db")

conn.executescript("""
DROP TABLE IF EXISTS variance;
CREATE TABLE variance AS
SELECT
    b.month,
    b.department,
    b.account,
    b.budget_aed,
    ROUND(SUM(t.amount_aed), 2) AS actual_aed,
    ROUND(SUM(t.amount_aed) - b.budget_aed, 2) AS variance_aed,
    ROUND((SUM(t.amount_aed) - b.budget_aed) * 100.0 / b.budget_aed, 2) AS variance_pct,
    COUNT(t.invoice_no) AS txn_count,
    CASE WHEN SUM(t.amount_aed) > b.budget_aed THEN 'Unfavorable' ELSE 'Favorable' END AS status
FROM budget b
JOIN transactions t
  ON t.month = b.month AND t.department = b.department AND t.account = b.account
GROUP BY b.month, b.department, b.account, b.budget_aed;
""")
conn.commit()

v = pd.read_sql("SELECT * FROM variance", conn)
v.to_csv("variance.csv", index=False)

print("Variance rows:", len(v))
print("\nRows by |variance %| size:")
for th in [5, 10, 20, 50]:
    print(f"  >= {th}% : {(v['variance_pct'].abs() >= th).sum()}")

print("\nTop 15 by |variance %|:")
top = v.reindex(v["variance_pct"].abs().sort_values(ascending=False).index).head(15)
print(top[["month", "department", "account", "budget_aed", "actual_aed",
           "variance_pct", "txn_count"]].to_string(index=False))
conn.close()