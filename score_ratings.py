import pandas as pd

d = pd.read_csv("rating_sheet.csv", encoding="utf-8-sig")
cols = ["facts_correct", "verdict_right", "action_useful"]
for c in cols:
    d[c] = d[c].astype(str).str.strip().str.upper()

n = len(d)
print("Cases rated:", n)
for c in cols:
    k = (d[c] == "Y").sum()
    print(f"{c:15}: {k} / {n} ({k / n * 100:.1f}%)")

allok = (d[cols] == "Y").all(axis=1)
print(f"All three correct: {allok.sum()} / {n} ({allok.mean() * 100:.1f}%)")

print("\nCases with at least one N:")
print(d.loc[~allok, ["case_id", "month", "department", "account"] + cols].to_string(index=False))