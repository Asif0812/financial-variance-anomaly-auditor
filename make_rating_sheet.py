import json
import pandas as pd

cases = json.load(open("evidence.json", encoding="utf-8"))
ev = {c["case_id"]: c for c in cases}
rc = pd.read_csv("root_causes.csv")

rows = []
for _, r in rc.iterrows():
    c = ev[int(r["case_id"])]
    tx = "; ".join(
        f'{t["vendor"]} AED {t["amount_aed"]:,.2f} ({t["date"]})'
        for t in c["top_transactions"]
    )
    rows.append({
        "case_id": int(r["case_id"]),
        "month": r["month"],
        "department": r["department"],
        "account": r["account"],
        "budget_aed": r["budget_aed"],
        "actual_aed": r["actual_aed"],
        "top_5_transactions": tx,
        "gemini_verdict": r["verdict"],
        "gemini_root_cause": r["root_cause"],
        "gemini_action": r["recommended_action"],
        "facts_correct": "",
        "verdict_right": "",
        "action_useful": "",
    })

out = pd.DataFrame(rows).sort_values("case_id")
out.to_csv("rating_sheet.csv", index=False, encoding="utf-8-sig")
print("rating_sheet.csv ready:", len(out), "cases")