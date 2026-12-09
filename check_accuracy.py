import pandas as pd

key = pd.read_csv("answer_key.csv")
rc = pd.read_csv("root_causes.csv")


def midx(m):
    return int(m[:4]) * 12 + int(m[5:7])


rc["midx"] = rc["month"].apply(midx)

OK_VERDICTS = {
    "extra": ["Overspend", "Suspicious vendor or payment"],
    "duplicate": ["Duplicate payment"],
    "cut": ["Underspend / missing invoice"],
}

matched_rows = set()
results = []
for _, k in key.iterrows():
    cand = rc[(rc["department"] == k["department"])
              & (rc["account"] == k["account"])
              & ((rc["midx"] - midx(k["month"])).abs() <= 1)]
    matched_rows.update(cand.index)
    detected = len(cand) > 0
    verdict_ok = detected and cand["verdict"].isin(OK_VERDICTS[k["anomaly_type"]]).any()
    results.append({
        "month": k["month"],
        "department": k["department"],
        "account": k["account"],
        "planted_type": k["anomaly_type"],
        "detected": "YES" if detected else "NO",
        "gemini_verdict": " / ".join(cand["verdict"]) if detected else "-",
        "verdict_correct": "YES" if verdict_ok else "NO",
    })

res = pd.DataFrame(results)
pd.set_option("display.width", 220)
print("=== PLANTED ANOMALIES vs AUDITOR ===")
print(res.to_string(index=False))

n = len(res)
print(f"\nAnomalies detected      : {(res['detected'] == 'YES').sum()} / {n}")
print(f"Gemini verdict correct  : {(res['verdict_correct'] == 'YES').sum()} / {n}")

fp = rc[~rc.index.isin(matched_rows)]
print(f"\nFlagged rows total      : {len(rc)}")
print(f"Linked to a real anomaly: {len(matched_rows)}")
print(f"False alarms            : {len(fp)}")
if len(fp):
    print("\n=== FALSE ALARMS (flagged but nothing was planted) ===")
    print(fp[["month", "department", "account", "variance_pct", "verdict"]].to_string(index=False))
    dismissed = (fp["verdict"] == "Likely false positive").sum()
    print(f"\nFalse alarms Gemini correctly dismissed: {dismissed} / {len(fp)}")