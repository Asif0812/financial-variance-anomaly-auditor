import os
import json
import time
import pandas as pd
from google import genai
from google.genai import types

api_key = os.environ.get("GEMINI_API_KEY") or input("Gemini API key paste karo: ").strip()
client = genai.Client(api_key=api_key)

MODELS = ["gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-2.5-flash-lite"]

SYSTEM = """You are a senior financial auditor reviewing one flagged budget variance.
Use ONLY the evidence in the case file. Never invent vendors, events or reasons.
If a transaction description explains the spike, cite it. If the evidence does not
explain it, say the cause is unverified and say what to check.
If the variance looks like normal fluctuation, say it is a likely false positive.
Reply ONLY with a JSON object having exactly these keys:
- verdict: one of "Overspend", "Duplicate payment", "Underspend / missing invoice",
  "Suspicious vendor or payment", "Likely false positive"
- severity: "High", "Medium" or "Low"
- root_cause: max 3 simple sentences, plain English
- evidence: list of 2 to 4 short facts taken from the case file (with AED amounts)
- recommended_action: one line for the finance team
- confidence: "High", "Medium" or "Low"
"""

cases = json.load(open("evidence.json", encoding="utf-8"))

out_file = "root_causes.json"
done = {}
if os.path.exists(out_file):
    done = {r["case_id"]: r for r in json.load(open(out_file, encoding="utf-8"))}


def ask(case):
    prompt = "Case file:\n" + json.dumps(case, indent=2, default=str)
    last_err = None
    for model in MODELS:
        for attempt in range(2):
            try:
                resp = client.models.generate_content(
                    model=model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM,
                        response_mime_type="application/json",
                        temperature=0.2,
                    ),
                )
                data = json.loads(resp.text)
                data["model_used"] = model
                return data
            except Exception as e:
                last_err = e
                time.sleep(3)
    raise RuntimeError(f"All models failed: {last_err}")


for c in cases:
    if c["case_id"] in done:
        continue
    print(f"Case {c['case_id']}: {c['month']} {c['department']} {c['account']} ...")
    res = ask(c)
    res["case_id"] = c["case_id"]
    done[c["case_id"]] = res
    json.dump(list(done.values()), open(out_file, "w", encoding="utf-8"), indent=2)
    time.sleep(2)

# Final table: flagged rows + Gemini analysis
rc = pd.DataFrame(done.values())
rc["evidence"] = rc["evidence"].apply(lambda x: " | ".join(x) if isinstance(x, list) else x)
fl = pd.read_csv("flagged_anomalies.csv")
fl["case_id"] = range(1, len(fl) + 1)
final = fl.merge(rc, on="case_id")
final.to_csv("root_causes.csv", index=False)

print("\nDone. Cases analysed:", len(final))
print("\nVerdict counts:")
print(final["verdict"].value_counts().to_string())
print("\n--- Case 1 ---")
r = final.iloc[0]
for k in ["month", "department", "account", "variance_pct", "verdict", "severity",
          "root_cause", "evidence", "recommended_action", "confidence"]:
    print(f"{k}: {r[k]}")