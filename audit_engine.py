import json
import time
import pandas as pd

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
- evidence: list of 2 to 4 short facts taken from the case file (with amounts)
- recommended_action: one line for the finance team
- confidence: "High", "Medium" or "Low"
"""

BUDGET_COLS = ["month", "department", "account", "budget_aed"]
TX_COLS = ["invoice_no", "date", "department", "account", "vendor", "amount_aed"]


def prepare(budget, tx):
    """Check columns and add a month column to transactions."""
    miss_b = [c for c in BUDGET_COLS if c not in budget.columns]
    miss_t = [c for c in TX_COLS if c not in tx.columns]
    if miss_b:
        raise ValueError(f"Budget file me yeh columns nahi mile: {miss_b}")
    if miss_t:
        raise ValueError(f"Transactions file me yeh columns nahi mile: {miss_t}")
    tx = tx.copy()
    if "description" not in tx.columns:
        tx["description"] = ""
    tx["date"] = pd.to_datetime(tx["date"])
    tx["month"] = tx["date"].dt.strftime("%Y-%m")
    budget = budget.copy()
    budget["month"] = budget["month"].astype(str).str[:7]
    return budget, tx


def compute_variance(budget, tx):
    actual = (tx.groupby(["month", "department", "account"], as_index=False)
                .agg(actual_aed=("amount_aed", "sum"), txn_count=("invoice_no", "count")))
    v = budget.merge(actual, on=["month", "department", "account"], how="inner")
    v["actual_aed"] = v["actual_aed"].round(2)
    v["variance_aed"] = (v["actual_aed"] - v["budget_aed"]).round(2)
    v["variance_pct"] = ((v["actual_aed"] - v["budget_aed"]) * 100.0 / v["budget_aed"]).round(2)
    v["status"] = v["actual_aed"].gt(v["budget_aed"]).map({True: "Unfavorable", False: "Favorable"})
    return v


def detect_anomalies(v, tx):
    v = v.copy()
    g = v.groupby(["department", "account"])["actual_aed"]
    v["z_score"] = ((v["actual_aed"] - g.transform("mean")) / g.transform("std")).round(2)

    reasons = {}

    def add(key, text):
        reasons.setdefault(key, []).append(text)

    for _, r in v.iterrows():
        key = (r["month"], r["department"], r["account"])
        if abs(r["variance_pct"]) >= 10 and abs(r["variance_aed"]) >= 2000:
            add(key, f"Large variance ({r['variance_pct']:+.1f}%)")
        if pd.notna(r["z_score"]) and abs(r["z_score"]) >= 2.5:
            add(key, f"Statistical outlier (z={r['z_score']})")

    dups = tx[tx["invoice_no"].duplicated(keep=False)]
    for _, r in dups.iterrows():
        add((r["month"], r["department"], r["account"]), f"Duplicate invoice {r['invoice_no']}")

    rnd = tx[(tx["amount_aed"] >= 10000) & (tx["amount_aed"] % 100 == 0)]
    for _, r in rnd.iterrows():
        add((r["month"], r["department"], r["account"]),
            f"Round-number payment AED {r['amount_aed']:,.0f} ({r['vendor']})")

    vc = tx["vendor"].value_counts()
    once = tx[tx["vendor"].isin(vc[vc == 1].index)]
    for _, r in once.iterrows():
        add((r["month"], r["department"], r["account"]), f"One-time vendor {r['vendor']}")

    cols = ["month", "department", "account", "rules_hit", "reasons",
            "budget_aed", "actual_aed", "variance_aed", "variance_pct", "z_score"]
    if not reasons:
        return pd.DataFrame(columns=cols)

    rows = [{"month": k[0], "department": k[1], "account": k[2],
             "rules_hit": len(x), "reasons": " | ".join(x)} for k, x in reasons.items()]
    out = pd.DataFrame(rows).merge(
        v[["month", "department", "account", "budget_aed", "actual_aed",
           "variance_aed", "variance_pct", "z_score"]],
        on=["month", "department", "account"], how="inner")
    out["abs_pct"] = out["variance_pct"].abs()
    out = out.sort_values(["rules_hit", "abs_pct"], ascending=False).drop(columns="abs_pct")
    return out.reset_index(drop=True)


def build_case(row, v, tx, case_id=1):
    t = tx[(tx["month"] == row["month"]) & (tx["department"] == row["department"])
           & (tx["account"] == row["account"])].sort_values("amount_aed", ascending=False)
    hist = v[(v["department"] == row["department"]) & (v["account"] == row["account"])
             & (v["month"] < row["month"])].tail(3)
    return {
        "case_id": case_id,
        "month": row["month"],
        "department": row["department"],
        "account": row["account"],
        "budget_aed": float(row["budget_aed"]),
        "actual_aed": float(row["actual_aed"]),
        "variance_pct": float(row["variance_pct"]),
        "rules_triggered": row["reasons"],
        "last_3_months_avg_actual": round(float(hist["actual_aed"].mean()), 2) if len(hist) else None,
        "top_transactions": t.head(5)[["invoice_no", "date", "vendor", "amount_aed", "description"]]
                             .astype(str).to_dict("records"),
    }


def ask_gemini(case, api_key):
    from google import genai
    from google.genai import types
    client = genai.Client(api_key=api_key)
    prompt = "Case file:\n" + json.dumps(case, indent=2, default=str)
    last_err = None
    for model in MODELS:
        for _ in range(2):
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
                time.sleep(2)
    raise RuntimeError(f"Gemini call fail ho gayi: {last_err}")