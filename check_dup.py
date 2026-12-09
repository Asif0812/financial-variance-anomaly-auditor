import sqlite3
import pandas as pd

conn = sqlite3.connect("variance_audit.db")
q = """
SELECT invoice_no, date, month, department, account, vendor, amount_aed
FROM transactions
WHERE invoice_no IN (
    SELECT invoice_no FROM transactions GROUP BY invoice_no HAVING COUNT(*) > 1
)
ORDER BY invoice_no, date
"""
print(pd.read_sql(q, conn).to_string(index=False))
conn.close()