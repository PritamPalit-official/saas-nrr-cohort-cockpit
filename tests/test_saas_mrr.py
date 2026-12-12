"""Unit and accounting-identity tests for the SaaS MRR Waterfall & Cohort Cockpit."""

import pandas as pd

from saas.engine import build_saas_mart
from saas.simulate import load_or_generate_saas_tables


def test_continuous_spine_churn_zero_row_and_reactivation():
    # Account A1 signs up Jan ($100), expands Feb ($150), contracts Mar ($120), churns Apr ($0), reactivates Jun ($90)
    tables = {
        "raw_accounts": pd.DataFrame(
            [{"account_id": "A1", "signup_month": "2024-01-01", "industry": "FinTech"}]
        ),
        "raw_subscriptions": pd.DataFrame(
            [
                {"account_id": "A1", "billing_month": "2024-01-01", "plan_tier": "Starter", "seat_count": 2, "mrr_amount": 100.0},
                {"account_id": "A1", "billing_month": "2024-02-01", "plan_tier": "Growth", "seat_count": 3, "mrr_amount": 150.0},
                {"account_id": "A1", "billing_month": "2024-03-01", "plan_tier": "Growth", "seat_count": 2, "mrr_amount": 120.0},
                {"account_id": "A1", "billing_month": "2024-06-01", "plan_tier": "Starter", "seat_count": 2, "mrr_amount": 90.0},
            ]
        ),
        "raw_feature_usage": pd.DataFrame(
            [{"account_id": "A1", "usage_month": "2024-03-01", "monthly_active_features": 2, "api_calls_count": 400}]
        ),
        "raw_support_tickets": pd.DataFrame(
            [{"account_id": "A1", "ticket_month": "2024-03-01", "severity": "High"}]
        ),
    }

    con = build_saas_mart(tables)
    mart = con.execute("SELECT billing_month, current_mrr, prev_mrr, mrr_movement_type, churn_next_month_flag FROM mart_saas_mrr_monthly ORDER BY billing_month").df()

    # Jan..Jun = 6 continuous months
    assert len(mart) == 6
    assert mart["mrr_movement_type"].tolist() == [
        "New",           # Jan: 0 -> 100
        "Expansion",     # Feb: 100 -> 150
        "Contraction",   # Mar: 150 -> 120
        "Churn",         # Apr: 120 -> 0
        "Retained",      # May: 0 -> 0 gap month
        "Reactivation",  # Jun: 0 -> 90
    ]
    assert mart.iloc[2]["churn_next_month_flag"] == 1
    assert mart.iloc[3]["current_mrr"] == 0.0 and mart.iloc[3]["prev_mrr"] == 120.0


def test_monthly_mrr_waterfall_identity_has_zero_discrepancy():
    tables = load_or_generate_saas_tables(n_accounts=150, n_months=10, seed=42)
    con = build_saas_mart(tables)
    wf = con.execute("SELECT * FROM v_monthly_nrr_waterfall").df()

    assert len(wf) >= 9
    assert (wf["waterfall_discrepancy"].abs() < 1e-4).all()
    # Composite PK uniqueness check on (account_id, billing_month)
    dups = con.execute(
        "SELECT COUNT(*) FROM (SELECT account_id, billing_month FROM mart_saas_mrr_monthly GROUP BY 1, 2 HAVING COUNT(*) > 1)"
    ).fetchone()[0]
    assert dups == 0


def test_cohort_retention_month_zero_equals_100_percent():
    tables = load_or_generate_saas_tables(n_accounts=200, n_months=12, seed=7)
    con = build_saas_mart(tables)
    m0 = con.execute("SELECT * FROM v_cohort_retention_nrr WHERE months_since_signup = 0").df()
    assert not m0.empty
    assert (m0["logo_retention_pct"] == 100.0).all()
    assert (m0["net_dollar_retention_pct"] == 100.0).all()
