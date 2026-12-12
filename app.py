"""Interactive Streamlit SaaS Net Revenue Retention (NRR) & Cohort Cockpit."""

from __future__ import annotations

import json
from pathlib import Path
import pandas as pd
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent
SNAPSHOT = BASE_DIR / "assets" / "readout_snapshot.json"

st.set_page_config(
    page_title="SaaS NRR & Cohort Cockpit",
    page_icon="📈",
    layout="wide",
)


@st.cache_data
def load_snapshot() -> dict:
    return json.loads(SNAPSHOT.read_text(encoding="utf-8"))


data = load_snapshot()
latest = data["latest_month"]

st.title("SaaS Net Revenue Retention (NRR) & Subscription Cohort Cockpit")
st.caption(
    "DuckDB Continuous Calendar Spine (GENERATE_SERIES + LAG) · Zero-Discrepancy MRR Waterfall · "
    "FIXED-LOD Cohort Retention & Early-Warning Risk Matrix."
)

k1, k2, k3, k4 = st.columns(4)
k1.metric("Latest Ending MRR", f"${latest['ending_mrr']:,.0f}", f"${latest['ending_mrr'] - latest['starting_mrr']:+,.0f} MoM")
k2.metric("Latest Monthly NRR", f"{latest['nrr_pct']:.2f}%", f"GRR: {latest['grr_pct']:.2f}%")
k3.metric("Avg Month-3 Cohort NDR", f"{data['avg_month3_ndr_pct']:.2f}%", "Onboarding cliff metric")
k4.metric("Critical-Risk ARR", f"${data['critical_risk_arr_usd']:,.0f}", "Low adoption + High tickets")

tab_wf, tab_coh, tab_ew = st.tabs(
    [
        "1. Monthly MRR Waterfall & NRR%",
        "2. Cohort Logo & Dollar Retention",
        "3. Early-Warning Churn Matrix",
    ]
)

with tab_wf:
    wf_df = pd.DataFrame(data["waterfall"])
    wf_df["Month"] = wf_df["billing_month"].str[:7]
    st.subheader("Monthly MRR Bridge (`Discrepancy = 0.0`)")
    st.dataframe(wf_df, use_container_width=True)
    st.line_chart(wf_df[wf_df["starting_mrr"] > 0].set_index("Month")[["nrr_pct", "grr_pct"]])

with tab_coh:
    coh_df = pd.DataFrame(data["cohort_retention"])
    coh_df["Cohort"] = coh_df["signup_month"].str[:7]
    metric_choice = st.radio("Select Cohort Metric", ["net_dollar_retention_pct", "logo_retention_pct"], horizontal=True)
    piv = coh_df.pivot(index="Cohort", columns="months_since_signup", values=metric_choice)
    st.dataframe(piv, use_container_width=True)

with tab_ew:
    ew_df = pd.DataFrame(data["early_warning"])
    tiers = sorted(ew_df["risk_tier"].unique())
    sel = st.multiselect("Risk Tier Filter", tiers, default=tiers)
    st.dataframe(ew_df[ew_df["risk_tier"].isin(sel)], use_container_width=True)
