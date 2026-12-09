import pandas as pd

b = pd.read_csv("budget.csv")
t = pd.read_csv("transactions.csv", parse_dates=["date"])
t["month"] = t["date"].dt.strftime("%Y-%m")

print("=== SHAPES ===")
print("Budget rows      :", len(b))
print("Transaction rows :", len(t))

print("\n=== NULL VALUES ===")
print("Budget       :", b.isnull().sum().sum())
print("Transactions :", t.isnull().sum().sum())

print("\n=== COVERAGE ===")
print("Months      :", b["month"].nunique(), "|", b["month"].min(), "to", b["month"].max())
print("Departments :", b["department"].nunique())
print("Accounts    :", b["account"].nunique())
print("Rows per month (budget):", sorted(b.groupby("month").size().unique()))

print("\n=== SANITY CHECKS ===")
print("Negative / zero amounts :", (t["amount_aed"] <= 0).sum())
print("Date range              :", t["date"].min().date(), "to", t["date"].max().date())

tg = t.groupby(["month", "department", "account"], as_index=False)["amount_aed"].sum()
m = tg.merge(b, on=["month", "department", "account"], how="outer", indicator=True)
print("Transactions bina budget ke :", (m["_merge"] == "left_only").sum())
print("Budget bina transactions ke :", (m["_merge"] == "right_only").sum())

print("\n=== OVERALL TOTALS (AED) ===")
tb, ta = b["budget_aed"].sum(), t["amount_aed"].sum()
print(f"Total budget : {tb:,.0f}")
print(f"Total actual : {ta:,.0f}")
print(f"Overall variance : {(ta - tb) / tb * 100:.2f}%")