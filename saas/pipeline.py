"""End-to-end SaaS NRR Cockpit pipeline exporting mart CSV, charts, and JSON snapshot."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

from saas.config import N_ACCOUNTS, N_MONTHS, SEED
from saas.engine import build_saas_mart
from saas.simulate import load_or_generate_saas_tables

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
IMG_DIR = BASE_DIR / "images"
ASSETS_DIR = BASE_DIR / "assets"


def save_cockpit_charts(
    wf_df: pd.DataFrame,
    cohort_df: pd.DataFrame,
    ew_df: pd.DataFrame,
) -> None:
    """Save the 3 Tableau-matching Cockpit charts to images/."""
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    sns.set_theme(style="whitegrid", palette="deep")

    # 1. Monthly MRR Waterfall Movements & NRR%
    wf_p = wf_df.copy()
    wf_p["month_lbl"] = wf_p["billing_month"].astype(str).str[:7]
    fig, axes = plt.subplots(2, 1, figsize=(13, 8), sharex=True, gridspec_kw={"height_ratios": [1.4, 1]})
    axes[0].bar(wf_p["month_lbl"], wf_p["new_mrr"] / 1e3, label="New MRR", color="#2563eb")
    axes[0].bar(wf_p["month_lbl"], wf_p["expansion_mrr"] / 1e3, bottom=wf_p["new_mrr"] / 1e3, label="Expansion MRR", color="#16a34a")
    axes[0].bar(wf_p["month_lbl"], -wf_p["contraction_mrr"] / 1e3, label="Contraction MRR", color="#f59e0b")
    axes[0].bar(wf_p["month_lbl"], -wf_p["churn_mrr"] / 1e3, bottom=-wf_p["contraction_mrr"] / 1e3, label="Churn MRR", color="#dc2626")
    axes[0].axhline(0, color="black", linewidth=0.9)
    axes[0].set_title("Monthly MRR Waterfall Movements ($ Thousands)", fontweight="bold")
    axes[0].set_ylabel("MRR Delta ($K)")
    axes[0].legend(ncol=4, fontsize=8.5)

    wf_nrr = wf_p[wf_p["starting_mrr"] > 0]
    axes[1].plot(wf_nrr["month_lbl"], wf_nrr["nrr_pct"], marker="o", linewidth=2.3, color="#16a34a", label="Net Revenue Retention (NRR %)")
    axes[1].plot(wf_nrr["month_lbl"], wf_nrr["grr_pct"], marker="s", linewidth=2.0, color="#2563eb", label="Gross Revenue Retention (GRR %)")
    axes[1].axhline(100, color="black", linestyle="--", linewidth=0.9)
    axes[1].set_title("Monthly Net Revenue Retention (NRR %) vs. Gross Retention (GRR %)", fontweight="bold")
    axes[1].set_ylabel("Retention (%)")
    axes[1].tick_params(axis="x", rotation=30)
    axes[1].legend()
    plt.tight_layout()
    fig.savefig(IMG_DIR / "mrr_waterfall_and_nrr.png", dpi=150, bbox_inches="tight")
    plt.close(fig)

    # 2. Triangular Cohort Logo & Net Dollar Retention Heatmaps
    piv_logo = cohort_df.pivot(index="signup_month", columns="months_since_signup", values="logo_retention_pct").iloc[:12, :13]
    piv_ndr = cohort_df.pivot(index="signup_month", columns="months_since_signup", values="net_dollar_retention_pct").iloc[:12, :13]
    piv_logo.index = [str(i)[:7] for i in piv_logo.index]
    piv_ndr.index = [str(i)[:7] for i in piv_ndr.index]

    fig, axes = plt.subplots(1, 2, figsize=(15, 5.4))
    sns.heatmap(piv_logo, annot=True, fmt=".0f", cmap="YlGnBu", ax=axes[0], annot_kws={"size": 7})
    axes[0].set_title("Logo Retention % (Triangular Cohort Heatmap)", fontweight="bold")
    axes[0].set_xlabel("Months Since Signup")
    axes[0].set_ylabel("Signup Cohort")

    sns.heatmap(piv_ndr, annot=True, fmt=".0f", cmap="RdYlGn", center=100, ax=axes[1], annot_kws={"size": 7})
    axes[1].set_title("Net Dollar Retention % (NRR Cohort Heatmap)", fontweight="bold")
    axes[1].set_xlabel("Months Since Signup")
    axes[1].set_ylabel("")
    plt.tight_layout()
    fig.savefig(IMG_DIR / "cohort_nrr_heatmap.png", dpi=150, bbox_inches="tight")
    plt.close(fig)

    # 3. Early-Warning Churn Matrix (Feature Adoption vs High-Severity Support Tickets)
    fig, ax = plt.subplots(figsize=(9.5, 5.2))
    palette = {"HEALTHY": "#16a34a", "WATCHLIST": "#f59e0b", "CRITICAL_RISK": "#dc2626"}
    sns.scatterplot(
        data=ew_df,
        x="monthly_active_features",
        y="high_severity_tickets",
        size="current_mrr",
        hue="risk_tier",
        palette=palette,
        sizes=(35, 340),
        alpha=0.72,
        ax=ax,
    )
    ax.axvline(3.5, color="#dc2626", linestyle="--", linewidth=1.1, label="Low-Adoption Cutoff (<=3 features)")
    ax.axhline(1.5, color="#f59e0b", linestyle="--", linewidth=1.1, label="High Ticket Escalation (>=2)")
    ax.set_title("Early-Warning Account Matrix: Feature Adoption vs. High-Severity Tickets", fontweight="bold")
    ax.set_xlabel("Monthly Active Features (1-10)")
    ax.set_ylabel("High-Severity Support Tickets")
    ax.legend(bbox_to_anchor=(1.02, 1), loc="upper left", fontsize=8.5)
    plt.tight_layout()
    fig.savefig(IMG_DIR / "early_warning_churn_matrix.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def run_pipeline(
    n_accounts: int = N_ACCOUNTS,
    n_months: int = N_MONTHS,
    seed: int = SEED,
) -> Dict[str, object]:
    """Build DuckDB SaaS mart, export mart_saas_mrr_monthly.csv, charts & snapshot JSON."""
    tables = load_or_generate_saas_tables(raw_dir=RAW_DIR, n_accounts=n_accounts, n_months=n_months, seed=seed)
    con = build_saas_mart(tables)

    mart_df = con.execute("SELECT * FROM mart_saas_mrr_monthly").df()
    wf_df = con.execute("SELECT * FROM v_monthly_nrr_waterfall").df()
    cohort_df = con.execute("SELECT * FROM v_cohort_retention_nrr").df()
    ew_df = con.execute("SELECT * FROM v_early_warning_accounts").df()

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    mart_out = DATA_DIR / "mart_saas_mrr_monthly.csv"
    mart_df.assign(
        billing_month=lambda d: d["billing_month"].astype(str),
        signup_month=lambda d: d["signup_month"].astype(str),
    ).to_csv(mart_out, index=False)

    save_cockpit_charts(wf_df, cohort_df, ew_df)

    max_discrepancy = float(wf_df["waterfall_discrepancy"].abs().max())
    latest_wf = wf_df.iloc[-1].to_dict()
    latest_wf["billing_month"] = str(latest_wf["billing_month"])

    # Compute Month-3 contraction cliff + high-risk ARR recoverable metric
    m3_df = cohort_df[cohort_df["months_since_signup"] == 3]
    avg_m3_ndr = float(m3_df["net_dollar_retention_pct"].mean()) if not m3_df.empty else 100.0
    crit_arr = float(
        ew_df[ew_df["risk_tier"] == "CRITICAL_RISK"]
        .drop_duplicates("account_id")["current_mrr"]
        .sum()
        * 12.0
    )

    summary = {
        "accounts": int(mart_df["account_id"].nunique()),
        "mart_rows": int(len(mart_df)),
        "max_waterfall_discrepancy": max_discrepancy,
        "latest_month": latest_wf,
        "avg_month3_ndr_pct": round(avg_m3_ndr, 2),
        "critical_risk_arr_usd": round(crit_arr, 2),
        "waterfall": wf_df.assign(billing_month=lambda d: d["billing_month"].astype(str)).to_dict(orient="records"),
        "cohort_retention": cohort_df.assign(signup_month=lambda d: d["signup_month"].astype(str)).to_dict(orient="records"),
        "early_warning": ew_df.assign(billing_month=lambda d: d["billing_month"].astype(str)).head(150).to_dict(orient="records"),
    }

    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    (ASSETS_DIR / "readout_snapshot.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    con.close()

    print(
        f"Accounts: {summary['accounts']} | Spine rows: {summary['mart_rows']:,} | "
        f"Max Waterfall Discrepancy: {max_discrepancy} | Latest NRR: {latest_wf['nrr_pct']}% | "
        f"Critical Risk ARR: ${crit_arr:,.2f}"
    )
    return summary


if __name__ == "__main__":
    run_pipeline()
