import pandas as pd
import numpy as np
import random

random.seed(42)
np.random.seed(42)

months = pd.period_range("2025-01", "2025-12", freq="M")
depts = {"Sales": 1.2, "Marketing": 1.0, "IT": 1.1,
         "HR": 0.7, "Operations": 1.3, "Finance": 0.8}

# account: (base monthly budget in AED, vendors)
accounts = {
    "Salaries": (100000, ["Payroll Run"]),
    "Marketing Spend": (30000, ["Gulf Ads LLC", "Dubai Media House", "Social Boost FZE"]),
    "Software Licenses": (15000, ["Microsoft", "Salesforce", "Adobe"]),
    "Travel": (12000, ["Emirates Travel", "Etihad Corporate", "Careem Business"]),
    "Rent": (25000, ["Emaar Properties"]),
    "Utilities": (8000, ["DEWA", "Etisalat"]),
    "Consulting": (20000, ["Deloitte ME", "Gulf Advisory", "KPMG Lower Gulf"]),
    "Office Supplies": (4000, ["Staples UAE", "Office Depot"]),
}

# Planted anomalies: (dept, account, month) -> (type, value, vendor, description)
anomalies = {
    ("Marketing", "Marketing Spend", "2025-03"): ("extra", 0.80, "Gulf Ads LLC", "Ramadan campaign extra media buy"),
    ("IT", "Software Licenses", "2025-05"): ("duplicate", 0, "", ""),
    ("Sales", "Travel", "2025-07"): ("extra", 1.20, "Emirates Travel", "Europe client roadshow flights"),
    ("Operations", "Utilities", "2025-08"): ("extra", 0.60, "DEWA", "Summer cooling emergency repair"),
    ("HR", "Consulting", "2025-09"): ("extra", 2.50, "Gulf Advisory", "Consulting fee"),
    ("Finance", "Office Supplies", "2025-10"): ("cut", 0.25, "", ""),
    ("IT", "Consulting", "2025-11"): ("extra", 3.00, "NewTech Solutions FZE", "Implementation services"),
    ("Sales", "Salaries", "2025-12"): ("extra", 0.25, "Payroll Run", "Year-end bonus payout"),
}

budget_rows, tx_rows, key_rows = [], [], []
tid = 1

for m in months:
    for d, scale in depts.items():
        for a, (base, vendors) in accounts.items():
            budget = round(base * scale * np.random.uniform(0.95, 1.05), -2)
            actual = budget * np.random.normal(1, 0.04)
            n = random.randint(3, 6)
            amts = (np.random.dirichlet(np.ones(n)) * actual).round(2)
            row_tx = []
            for amt in amts:
                day = random.randint(0, m.days_in_month - 1)
                row_tx.append({
                    "invoice_no": f"INV-{tid:06d}",
                    "date": m.start_time + pd.Timedelta(days=day),
                    "department": d, "account": a,
                    "vendor": random.choice(vendors),
                    "amount_aed": float(amt),
                    "description": f"{a} payment",
                })
                tid += 1

            key = (d, a, str(m))
            if key in anomalies:
                kind, val, vendor, desc = anomalies[key]
                if kind == "extra":
                    day = random.randint(0, m.days_in_month - 1)
                    row_tx.append({
                        "invoice_no": f"INV-{tid:06d}",
                        "date": m.start_time + pd.Timedelta(days=day),
                        "department": d, "account": a, "vendor": vendor,
                        "amount_aed": round(budget * val, -2) if a == "Consulting" and d == "HR" else round(budget * val, 2),
                        "description": desc,
                    })
                    tid += 1
                elif kind == "duplicate":
                    dup = dict(row_tx[0])
                    dup["date"] = dup["date"] + pd.Timedelta(days=2)
                    row_tx.append(dup)
                elif kind == "cut":
                    for t in row_tx:
                        t["amount_aed"] = round(t["amount_aed"] * val, 2)
                key_rows.append({"month": str(m), "department": d,
                                 "account": a, "anomaly_type": kind})

            tx_rows.extend(row_tx)
            budget_rows.append({"month": str(m), "department": d,
                                "account": a, "budget_aed": budget})

pd.DataFrame(budget_rows).to_csv("budget.csv", index=False)
pd.DataFrame(tx_rows).to_csv("transactions.csv", index=False)
pd.DataFrame(key_rows).to_csv("answer_key.csv", index=False)
print("Budget rows:", len(budget_rows), "| Transactions:", len(tx_rows), "| Planted anomalies:", len(key_rows))