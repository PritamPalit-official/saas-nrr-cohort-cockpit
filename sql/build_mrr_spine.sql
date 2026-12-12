-- DuckDB SQL: Continuous Calendar Spine, Monthly MRR Waterfall Classification & SaaS NRR Views

CREATE OR REPLACE TABLE staging_account_monthly_spine AS
WITH max_horizon AS (
    SELECT MAX(CAST(billing_month AS DATE)) AS max_month
    FROM raw_subscriptions
),
account_bounds AS (
    SELECT
        a.account_id,
        CAST(a.signup_month AS DATE) AS signup_month,
        a.industry,
        MAX(CAST(s.billing_month AS DATE)) AS last_active_month,
        -- Extend +1 month beyond last_active_month (capped at max_horizon) so churned accounts register current_mrr = 0
        LEAST(
            (MAX(CAST(s.billing_month AS DATE)) + INTERVAL 1 MONTH)::DATE,
            (SELECT max_month FROM max_horizon)
        ) AS end_spine_month
    FROM raw_accounts a
    JOIN raw_subscriptions s ON a.account_id = s.account_id
    GROUP BY a.account_id, a.signup_month, a.industry
),
calendar_spine AS (
    SELECT
        b.account_id,
        b.signup_month,
        b.industry,
        gs.billing_month::DATE AS billing_month
    FROM account_bounds b,
    LATERAL GENERATE_SERIES(b.signup_month, b.end_spine_month, INTERVAL 1 MONTH) AS gs(billing_month)
),
sub_monthly AS (
    SELECT
        account_id,
        CAST(billing_month AS DATE) AS billing_month,
        ANY_VALUE(plan_tier) AS plan_tier,
        SUM(seat_count) AS seat_count,
        ROUND(SUM(mrr_amount), 2) AS current_mrr
    FROM raw_subscriptions
    GROUP BY account_id, CAST(billing_month AS DATE)
),
usage_monthly AS (
    SELECT
        account_id,
        CAST(usage_month AS DATE) AS billing_month,
        MAX(monthly_active_features) AS monthly_active_features,
        SUM(api_calls_count) AS api_calls_count
    FROM raw_feature_usage
    GROUP BY account_id, CAST(usage_month AS DATE)
),
tickets_monthly AS (
    SELECT
        account_id,
        CAST(ticket_month AS DATE) AS billing_month,
        SUM(CASE WHEN severity = 'High' THEN 1 ELSE 0 END) AS high_severity_tickets
    FROM raw_support_tickets
    GROUP BY account_id, CAST(ticket_month AS DATE)
)
SELECT
    c.account_id,
    c.billing_month,
    c.signup_month,
    DATE_DIFF('month', c.signup_month, c.billing_month) AS months_since_signup,
    c.industry,
    COALESCE(s.plan_tier, 'Churned') AS plan_tier,
    COALESCE(s.seat_count, 0) AS seat_count,
    COALESCE(s.current_mrr, 0.0) AS current_mrr,
    COALESCE(u.monthly_active_features, 0) AS monthly_active_features,
    COALESCE(u.api_calls_count, 0) AS api_calls_count,
    COALESCE(t.high_severity_tickets, 0) AS high_severity_tickets
FROM calendar_spine c
LEFT JOIN sub_monthly s
    ON c.account_id = s.account_id AND c.billing_month = s.billing_month
LEFT JOIN usage_monthly u
    ON c.account_id = u.account_id AND c.billing_month = u.billing_month
LEFT JOIN tickets_monthly t
    ON c.account_id = t.account_id AND c.billing_month = t.billing_month;


CREATE OR REPLACE TABLE mart_saas_mrr_monthly AS
WITH mrr_lagged AS (
    SELECT
        *,
        COALESCE(LAG(current_mrr) OVER (PARTITION BY account_id ORDER BY billing_month), 0.0) AS prev_mrr,
        LEAD(current_mrr) OVER (PARTITION BY account_id ORDER BY billing_month) AS next_mrr
    FROM staging_account_monthly_spine
)
SELECT
    account_id,
    billing_month,
    signup_month,
    months_since_signup,
    industry,
    plan_tier,
    seat_count,
    ROUND(current_mrr, 2) AS current_mrr,
    ROUND(prev_mrr, 2) AS prev_mrr,
    ROUND(current_mrr - prev_mrr, 2) AS mrr_delta,
    CASE
        WHEN prev_mrr = 0 AND current_mrr > 0 AND billing_month = signup_month THEN 'New'
        WHEN prev_mrr = 0 AND current_mrr > 0 AND billing_month > signup_month THEN 'Reactivation'
        WHEN prev_mrr > 0 AND current_mrr > prev_mrr THEN 'Expansion'
        WHEN prev_mrr > 0 AND current_mrr < prev_mrr AND current_mrr > 0 THEN 'Contraction'
        WHEN prev_mrr > 0 AND current_mrr = 0 THEN 'Churn'
        ELSE 'Retained'
    END AS mrr_movement_type,
    monthly_active_features,
    api_calls_count,
    high_severity_tickets,
    CASE
        WHEN current_mrr > 0 AND next_mrr = 0 THEN 1
        ELSE 0
    END AS churn_next_month_flag
FROM mrr_lagged
ORDER BY account_id, billing_month;


CREATE OR REPLACE VIEW v_monthly_nrr_waterfall AS
SELECT
    billing_month,
    ROUND(SUM(prev_mrr), 2) AS starting_mrr,
    ROUND(SUM(CASE WHEN mrr_movement_type = 'New' THEN mrr_delta ELSE 0.0 END), 2) AS new_mrr,
    ROUND(SUM(CASE WHEN mrr_movement_type = 'Expansion' THEN mrr_delta ELSE 0.0 END), 2) AS expansion_mrr,
    ROUND(SUM(CASE WHEN mrr_movement_type = 'Reactivation' THEN mrr_delta ELSE 0.0 END), 2) AS reactivation_mrr,
    ROUND(SUM(CASE WHEN mrr_movement_type = 'Contraction' THEN ABS(mrr_delta) ELSE 0.0 END), 2) AS contraction_mrr,
    ROUND(SUM(CASE WHEN mrr_movement_type = 'Churn' THEN ABS(mrr_delta) ELSE 0.0 END), 2) AS churn_mrr,
    ROUND(SUM(current_mrr), 2) AS ending_mrr,
    ROUND(
        CASE
            WHEN SUM(prev_mrr) = 0 THEN 100.0
            ELSE 100.0 * (
                SUM(prev_mrr)
                + SUM(CASE WHEN mrr_movement_type = 'Expansion' THEN mrr_delta ELSE 0.0 END)
                - SUM(CASE WHEN mrr_movement_type = 'Contraction' THEN ABS(mrr_delta) ELSE 0.0 END)
                - SUM(CASE WHEN mrr_movement_type = 'Churn' THEN ABS(mrr_delta) ELSE 0.0 END)
            ) / SUM(prev_mrr)
        END,
        2
    ) AS nrr_pct,
    ROUND(
        CASE
            WHEN SUM(prev_mrr) = 0 THEN 100.0
            ELSE 100.0 * (
                SUM(prev_mrr)
                - SUM(CASE WHEN mrr_movement_type = 'Contraction' THEN ABS(mrr_delta) ELSE 0.0 END)
                - SUM(CASE WHEN mrr_movement_type = 'Churn' THEN ABS(mrr_delta) ELSE 0.0 END)
            ) / SUM(prev_mrr)
        END,
        2
    ) AS grr_pct,
    ROUND(
        SUM(current_mrr) - (
            SUM(prev_mrr)
            + SUM(CASE WHEN mrr_movement_type = 'New' THEN mrr_delta ELSE 0.0 END)
            + SUM(CASE WHEN mrr_movement_type = 'Expansion' THEN mrr_delta ELSE 0.0 END)
            + SUM(CASE WHEN mrr_movement_type = 'Reactivation' THEN mrr_delta ELSE 0.0 END)
            - SUM(CASE WHEN mrr_movement_type = 'Contraction' THEN ABS(mrr_delta) ELSE 0.0 END)
            - SUM(CASE WHEN mrr_movement_type = 'Churn' THEN ABS(mrr_delta) ELSE 0.0 END)
        ),
        4
    ) AS waterfall_discrepancy
FROM mart_saas_mrr_monthly
GROUP BY billing_month
ORDER BY billing_month;


CREATE OR REPLACE VIEW v_cohort_retention_nrr AS
WITH cohort_base AS (
    SELECT
        signup_month,
        COUNT(DISTINCT CASE WHEN months_since_signup = 0 AND current_mrr > 0 THEN account_id END) AS initial_accounts,
        ROUND(SUM(CASE WHEN months_since_signup = 0 THEN current_mrr ELSE 0.0 END), 2) AS initial_mrr
    FROM mart_saas_mrr_monthly
    GROUP BY signup_month
)
SELECT
    m.signup_month,
    m.months_since_signup,
    b.initial_accounts,
    b.initial_mrr,
    COUNT(DISTINCT CASE WHEN m.current_mrr > 0 THEN m.account_id END) AS active_accounts,
    ROUND(SUM(m.current_mrr), 2) AS cohort_mrr,
    ROUND(100.0 * COUNT(DISTINCT CASE WHEN m.current_mrr > 0 THEN m.account_id END) / NULLIF(b.initial_accounts, 0), 2) AS logo_retention_pct,
    ROUND(100.0 * SUM(m.current_mrr) / NULLIF(b.initial_mrr, 0), 2) AS net_dollar_retention_pct
FROM mart_saas_mrr_monthly m
JOIN cohort_base b ON m.signup_month = b.signup_month
GROUP BY m.signup_month, m.months_since_signup, b.initial_accounts, b.initial_mrr
ORDER BY m.signup_month, m.months_since_signup;


CREATE OR REPLACE VIEW v_early_warning_accounts AS
WITH latest_month AS (
    SELECT MAX(billing_month) AS max_b
    FROM mart_saas_mrr_monthly
    WHERE current_mrr > 0
)
SELECT
    account_id,
    billing_month,
    months_since_signup,
    industry,
    plan_tier,
    seat_count,
    current_mrr,
    monthly_active_features,
    api_calls_count,
    high_severity_tickets,
    churn_next_month_flag,
    CASE
        WHEN monthly_active_features <= 3 AND high_severity_tickets >= 2 THEN 'CRITICAL_RISK'
        WHEN monthly_active_features <= 4 OR high_severity_tickets >= 2 THEN 'WATCHLIST'
        ELSE 'HEALTHY'
    END AS risk_tier
FROM mart_saas_mrr_monthly
WHERE current_mrr > 0
  AND billing_month >= ((SELECT max_b FROM latest_month) - INTERVAL 2 MONTH)::DATE
ORDER BY current_mrr DESC;
