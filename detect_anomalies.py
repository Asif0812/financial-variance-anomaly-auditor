import sqlite3
import pandas as pd

conn = sqlite3.connect("variance_audit.db")
v = pd.read_sql("SELECT * FROM variance", conn)
t = pd.read_sql("SELECT * FROM transactions", conn)
conn.close()

reasons = {}
def add(key, text):
    reasons.setdefault(key, []).append(text)

# Rule 1: bada variance
# Rule 2: z-score (same department + account ke 12 mahino ke hisaab se)
g = v.groupby(["department", "account"])["actual_aed"]
v["z_score"] = ((v["actual_aed"] - g.transform("mean")) / g.transform("std")).round(2)

for _, r in v.iterrows():
    key = (r["month"], r["department"], r["account"])
    if abs(r["variance_pct"]) >= 10 and abs(r["variance_aed"]) >= 2000:
        add(key, f"Large variance ({r['variance_pct']:+.1f}%)")
    if abs(r["z_score"]) >= 2.5:
        add(key, f"Statistical outlier (z={r['z_score']})")

# Rule 3: duplicate invoice
dups = t[t["invoice_no"].duplicated(keep=False)]
for _, r in dups.iterrows():
    add((r["month"], r["department"], r["account"]), f"Duplicate invoice {r['invoice_no']}")

# Rule 4: round-number payment
rnd = t[(t["amount_aed"] >= 10000) & (t["amount_aed"] % 100 == 0)]
for _, r in rnd.iterrows():
    add((r["month"], r["department"], r["account"]),
        f"Round-number payment AED {r['amount_aed']:,.0f} ({r['vendor']})")

# Rule 5: one-time vendor
vc = t["vendor"].value_counts()
once = t[t["vendor"].isin(vc[vc == 1].index)]
for _, r in once.iterrows():
    add((r["month"], r["department"], r["account"]), f"One-time vendor {r['vendor']}")

rows = [{"month": k[0], "department": k[1], "account": k[2],
         "rules_hit": len(x), "reasons": " | ".join(x)} for k, x in reasons.items()]
out = pd.DataFrame(rows).merge(
    v[["month", "department", "account", "budget_aed", "actual_aed",
       "variance_aed", "variance_pct", "z_score"]],
    on=["month", "department", "account"])
out["abs_pct"] = out["variance_pct"].abs()
out = out.sort_values(["rules_hit", "abs_pct"], ascending=False).drop(columns="abs_pct")
out.to_csv("flagged_anomalies.csv", index=False)

print("Flagged rows:", len(out))
pd.set_option("display.width", 250, "display.max_colwidth", 90)
print(out[["month", "department", "account", "variance_pct", "rules_hit", "reasons"]].to_string(index=False))