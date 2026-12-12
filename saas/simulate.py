"""Generate RavenStack-schema SaaS tables (accounts, subscriptions, feature_usage, support_tickets) or load raw CSVs."""

from __future__ import annotations

from pathlib import Path
from typing import Dict
import numpy as np
import pandas as pd

from saas.config import (
    INDUSTRIES,
    MAX_FEATURES,
    N_ACCOUNTS,
    N_MONTHS,
    PLAN_TIERS,
    SEED,
    TIER_BASE_PRICE,
)


def load_or_generate_saas_tables(
    raw_dir: Path | None = None,
    n_accounts: int = N_ACCOUNTS,
    n_months: int = N_MONTHS,
    seed: int = SEED,
) -> Dict[str, pd.DataFrame]:
    """Load RavenStack CSVs from data/raw/ if present; otherwise generate synthetic tables."""
    if raw_dir is not None:
        req = ["accounts.csv", "subscriptions.csv", "feature_usage.csv", "support_tickets.csv"]
        if all((Path(raw_dir) / f).exists() for f in req):
            return {
                "raw_accounts": pd.read_csv(Path(raw_dir) / "accounts.csv"),
                "raw_subscriptions": pd.read_csv(Path(raw_dir) / "subscriptions.csv"),
                "raw_feature_usage": pd.read_csv(Path(raw_dir) / "feature_usage.csv"),
                "raw_support_tickets": pd.read_csv(Path(raw_dir) / "support_tickets.csv"),
            }

    rng = np.random.default_rng(seed)
    start_month = pd.Timestamp("2024-01-01")
    end_horizon = start_month + pd.DateOffset(months=n_months - 1)

    acc_rows = []
    sub_rows = []
    usage_rows = []
    ticket_rows = []

    for i in range(1, n_accounts + 1):
        acc_id = f"ACC-{1000 + i}"
        signup_offset = int(rng.integers(0, max(n_months - 4, 2)))
        signup_m = start_month + pd.DateOffset(months=signup_offset)
        industry = str(rng.choice(INDUSTRIES))
        tier = str(rng.choice(PLAN_TIERS, p=[0.30, 0.36, 0.24, 0.10]))
        seats = int(
            {"Starter": rng.integers(3, 10), "Growth": rng.integers(10, 30), "Business": rng.integers(25, 70), "Enterprise": rng.integers(60, 180)}[tier]
        )
        mrr = float(round(TIER_BASE_PRICE[tier] + seats * 14.0, 2))
        acc_rows.append({"account_id": acc_id, "signup_month": signup_m.strftime("%Y-%m-%d"), "industry": industry})

        # Determine latent onboarding health (drives Month-3 contraction/churn risk & usage/tickets)
        poor_onboarding = bool(rng.random() < 0.24)
        churned_already = False
        reactivated = False

        curr_m = signup_m
        while curr_m <= end_horizon:
            m_since = (curr_m.year - signup_m.year) * 12 + (curr_m.month - signup_m.month)
            if churned_already:
                # 10% chance an account reactivates 2 months later
                if not reactivated and rng.random() < 0.07:
                    churned_already = False
                    reactivated = True
                    mrr = float(round(TIER_BASE_PRICE[tier] * 0.85 + seats * 12.0, 2))
                else:
                    curr_m = curr_m + pd.DateOffset(months=1)
                    continue

            # Month-3 onboarding cliff & ongoing expansion/contraction dynamics
            if m_since > 0:
                cliff_mult = 2.6 if (m_since == 3 and poor_onboarding) else 1.0
                p_churn = min(0.28, (0.045 if poor_onboarding else 0.015) * cliff_mult)
                p_contract = min(0.22, (0.09 if poor_onboarding else 0.03) * cliff_mult)
                p_expand = 0.03 if poor_onboarding else 0.11

                roll = rng.random()
                if roll < p_churn:
                    churned_already = True
                    curr_m = curr_m + pd.DateOffset(months=1)
                    continue
                elif roll < p_churn + p_contract:
                    seats = max(2, int(round(seats * rng.uniform(0.65, 0.85))))
                    mrr = float(round(max(79.0, mrr * rng.uniform(0.68, 0.86)), 2))
                elif roll < p_churn + p_contract + p_expand:
                    seats = int(round(seats * rng.uniform(1.12, 1.32)))
                    mrr = float(round(mrr * rng.uniform(1.10, 1.28), 2))

            sub_rows.append(
                {
                    "account_id": acc_id,
                    "billing_month": curr_m.strftime("%Y-%m-%d"),
                    "plan_tier": tier,
                    "seat_count": seats,
                    "mrr_amount": mrr,
                }
            )

            # Usage & support tickets aligned with health & upcoming Month-3 cliff
            active_feats = int(
                np.clip(
                    rng.normal(2.6 if poor_onboarding else 7.1, 1.3),
                    1,
                    MAX_FEATURES,
                ).round()
            )
            api_calls = int(max(100, rng.normal(1200 if poor_onboarding else 6800, 900)))
            usage_rows.append(
                {
                    "account_id": acc_id,
                    "usage_month": curr_m.strftime("%Y-%m-%d"),
                    "monthly_active_features": active_feats,
                    "api_calls_count": api_calls,
                }
            )

            n_high = int(rng.poisson(2.1 if poor_onboarding else 0.35))
            for _ in range(n_high):
                ticket_rows.append({"account_id": acc_id, "ticket_month": curr_m.strftime("%Y-%m-%d"), "severity": "High"})
            for _ in range(int(rng.poisson(1.1))):
                ticket_rows.append({"account_id": acc_id, "ticket_month": curr_m.strftime("%Y-%m-%d"), "severity": "Low"})

            curr_m = curr_m + pd.DateOffset(months=1)

    return {
        "raw_accounts": pd.DataFrame(acc_rows),
        "raw_subscriptions": pd.DataFrame(sub_rows),
        "raw_feature_usage": pd.DataFrame(usage_rows),
        "raw_support_tickets": pd.DataFrame(ticket_rows),
    }
