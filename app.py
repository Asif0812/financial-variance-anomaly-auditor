import pandas as pd
import plotly.express as px
import streamlit as st

import audit_engine as ae

st.set_page_config(page_title="Financial Variance & Anomaly Auditor", layout="wide")


@st.cache_data
def load_data():
    v = pd.read_csv("variance.csv")
    rc = pd.read_csv("root_causes.csv")
    tx = pd.read_csv("transactions.csv", parse_dates=["date"])
    tx["month"] = tx["date"].dt.strftime("%Y-%m")
    return v, rc, tx


v_all, rc_all, tx_all = load_data()


def page_home():
    st.title("Financial Variance & Anomaly Auditor")
    st.caption("AI root cause agent for budget vs actual variances. No machine learning: SQL-style rules plus Gemini.")
    st.markdown(
        """
**How it works**
1. Actual spend is compared with budget for every month, department and account.
2. Five simple rules flag suspicious rows: large variance, statistical outlier (z-score), duplicate invoice, round-number payment and one-time vendor.
3. Gemini reads the evidence for each flagged row and explains the likely root cause, severity and next action.
"""
    )
    st.subheader("How well did it work?")
    st.caption("Tested on synthetic FY2025 data (576 budget lines, 2,624 transactions) with 8 planted anomalies.")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Planted anomalies caught", "8 / 8")
    c2.metric("Flagged rows that were false alarms", "3 / 12")
    c3.metric("AI facts fully correct", "11 / 12")
    c4.metric("AI facts + verdict + action all correct", "9 / 12")
    with st.expander("Limitations (please read)"):
        st.markdown(
            """
- The data is synthetic. The planted anomalies are large (60% to 300% over budget), so catching them is easier than in real books.
- Gemini can make mistakes: in one case it called normal invoices duplicates, and for one half of a real duplicate it said false positive. Always verify before acting.
- A duplicate invoice posted at month end can show up in the next month's variance.
"""
        )


def page_dashboard():
    st.title("Dashboard")
    f1, f2 = st.columns(2)
    months = f1.multiselect("Month", sorted(v_all["month"].unique()))
    depts = f2.multiselect("Department", sorted(v_all["department"].unique()))
    v, rc = v_all, rc_all
    if months:
        v, rc = v[v["month"].isin(months)], rc[rc["month"].isin(months)]
    if depts:
        v, rc = v[v["department"].isin(depts)], rc[rc["department"].isin(depts)]
    if v.empty:
        st.warning("No data for this selection.")
        return

    tb, ta = v["budget_aed"].sum(), v["actual_aed"].sum()
    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Total budget (AED)", f"{tb:,.0f}")
    k2.metric("Total actual (AED)", f"{ta:,.0f}")
    k3.metric("Variance (AED)", f"{ta - tb:,.0f}")
    k4.metric("Variance %", f"{(ta - tb) / tb * 100:.2f}%")
    k5.metric("Flagged cases", len(rc))

    left, right = st.columns(2)
    m = v.groupby("month")[["actual_aed", "budget_aed"]].sum().reset_index()
    m = m.rename(columns={"actual_aed": "Actual", "budget_aed": "Budget"})
    m = m.melt(id_vars="month", var_name="Type", value_name="AED")
    fig1 = px.bar(m, x="month", y="AED", color="Type", barmode="group",
                  color_discrete_map={"Actual": "#38BDF8", "Budget": "#F59E0B"},
                  title="Monthly budget vs actual")
    left.plotly_chart(fig1)

    d = v.groupby("department")[["actual_aed", "budget_aed"]].sum().reset_index()
    d["Variance AED"] = d["actual_aed"] - d["budget_aed"]
    d["Result"] = d["Variance AED"].apply(lambda x: "Over budget" if x >= 0 else "Under budget")
    d = d.sort_values("Variance AED")
    fig2 = px.bar(d, x="Variance AED", y="department", orientation="h", color="Result",
                  color_discrete_map={"Over budget": "#EF4444", "Under budget": "#22C55E"},
                  title="Variance by department (AED)")
    right.plotly_chart(fig2)

    h = v.groupby(["department", "month"])[["actual_aed", "budget_aed"]].sum().reset_index()
    h["Variance %"] = (h["actual_aed"] - h["budget_aed"]) / h["budget_aed"] * 100
    piv = h.pivot(index="department", columns="month", values="Variance %").round(1)
    fig3 = px.imshow(piv, aspect="auto", text_auto=True,
                     color_continuous_scale=[[0, "#22C55E"], [0.5, "#334155"], [1, "#EF4444"]],
                     color_continuous_midpoint=0,
                     title="Variance % heatmap (department x month)")
    st.plotly_chart(fig3)
    st.caption("The heatmap works at department level, so a big anomaly in one account can look small here. "
               "The Anomaly cases page works at account level.")


def page_cases():
    st.title("Anomaly cases")
    c1, c2 = st.columns(2)
    sev = c1.multiselect("Severity", ["High", "Medium", "Low"])
    ver = c2.multiselect("Verdict", sorted(rc_all["verdict"].unique()))
    rc = rc_all
    if sev:
        rc = rc[rc["severity"].isin(sev)]
    if ver:
        rc = rc[rc["verdict"].isin(ver)]
    if rc.empty:
        st.warning("No cases for this selection.")
        return
    show = rc[["month", "department", "account", "variance_pct", "verdict", "severity", "confidence"]]
    st.dataframe(show, hide_index=True)

    labels = {int(r["case_id"]): f"{r['month']} | {r['department']} | {r['account']} ({r['variance_pct']:+.1f}%)"
              for _, r in rc.iterrows()}
    cid = st.selectbox("Open a case", list(labels.keys()), format_func=lambda x: labels[x])
    r = rc[rc["case_id"] == cid].iloc[0]

    st.subheader(f"{r['verdict']}  |  severity {r['severity']}  |  confidence {r['confidence']}")
    a, b, c = st.columns(3)
    a.metric("Budget (AED)", f"{r['budget_aed']:,.0f}")
    b.metric("Actual (AED)", f"{r['actual_aed']:,.0f}")
    c.metric("Variance", f"{r['variance_pct']:+.1f}%")
    st.markdown("**AI root cause**")
    st.write(r["root_cause"])
    st.markdown("**Evidence**")
    for e in str(r["evidence"]).split(" | "):
        st.markdown(f"- {e}")
    st.markdown("**Recommended action**")
    st.info(r["recommended_action"])
    st.markdown("**Rules triggered**")
    st.write(r["reasons"])
    st.markdown("**Transactions behind this number**")
    t = tx_all[(tx_all["month"] == r["month"]) & (tx_all["department"] == r["department"])
               & (tx_all["account"] == r["account"])].sort_values("amount_aed", ascending=False)
    st.dataframe(t[["invoice_no", "date", "vendor", "amount_aed", "description"]], hide_index=True)


def page_audit():
    st.title("Audit your own data")
    st.write("Upload a budget file and a transactions file. Rules run instantly. "
             "For AI root causes, paste your own Gemini API key (it is used only for this session and is not stored).")
    st.markdown("**Budget CSV columns:** `month` (like 2025-01), `department`, `account`, `budget_aed`  \n"
                "**Transactions CSV columns:** `invoice_no`, `date`, `department`, `account`, `vendor`, `amount_aed`, optional `description`")
    source = st.radio("Data source", ["Use sample data", "Upload my files"], horizontal=True)
    if source == "Use sample data":
        budget_raw = pd.read_csv("budget.csv")
        tx_raw = pd.read_csv("transactions.csv")
    else:
        fb = st.file_uploader("Budget CSV", type="csv")
        ft = st.file_uploader("Transactions CSV", type="csv")
        if fb is None or ft is None:
            st.info("Upload both files to continue.")
            return
        budget_raw, tx_raw = pd.read_csv(fb), pd.read_csv(ft)

    try:
        budget, tx = ae.prepare(budget_raw, tx_raw)
        v = ae.compute_variance(budget, tx)
        flagged = ae.detect_anomalies(v, tx)
    except Exception as e:
        st.error(f"Could not process the files: {e}")
        return

    st.success(f"{len(v)} budget lines checked, {len(flagged)} flagged.")
    if flagged.empty:
        st.info("No anomalies found with the current rules.")
        return
    st.dataframe(flagged[["month", "department", "account", "variance_pct", "rules_hit", "reasons"]],
                 hide_index=True)

    st.subheader("AI root cause (optional)")
    key = st.text_input("Gemini API key", type="password")
    n = st.slider("How many top cases to explain", 1, min(5, len(flagged)), min(3, len(flagged)))
    if st.button("Explain with Gemini"):
        if not key:
            st.error("Paste your Gemini API key first.")
            return
        for i in range(n):
            row = flagged.iloc[i]
            title = f"{row['month']} | {row['department']} | {row['account']} ({row['variance_pct']:+.1f}%)"
            with st.spinner(f"Analysing {title}"):
                try:
                    res = ae.ask_gemini(ae.build_case(row, v, tx, i + 1), key)
                except Exception as e:
                    st.error(f"{title}: {e}")
                    continue
            with st.expander(f"{title} : {res.get('verdict')} ({res.get('severity')})", expanded=(i == 0)):
                st.write(res.get("root_cause"))
                for e in res.get("evidence", []):
                    st.markdown(f"- {e}")
                st.info(res.get("recommended_action"))
                st.caption(f"Confidence: {res.get('confidence')}")


page = st.sidebar.radio("Page", ["Home", "Dashboard", "Anomaly cases", "Audit your own data"])
{"Home": page_home, "Dashboard": page_dashboard,
 "Anomaly cases": page_cases, "Audit your own data": page_audit}[page]()