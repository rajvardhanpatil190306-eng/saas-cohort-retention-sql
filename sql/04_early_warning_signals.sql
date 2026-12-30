-- ============================================================================
-- 04_early_warning_signals.sql
-- Early Warning Signals of Churn (30-Day Pre-Churn Usage Drop & At-Risk List)
-- ============================================================================

-- Query 1: Churned Customers - Usage in Last 30 Days vs. Prior 31-60 Days Baseline
WITH churned_usage_windows AS (
    SELECT
        s.customer_id,
        s.plan_tier,
        s.end_date,
        AVG(
            CASE
                WHEN julianday(s.end_date) - julianday(u.event_date) BETWEEN 0 AND 30
                THEN u.api_calls
            END
        ) AS last_30d_avg_calls,
        AVG(
            CASE
                WHEN julianday(s.end_date) - julianday(u.event_date) BETWEEN 31 AND 60
                THEN u.api_calls
            END
        ) AS prior_30d_avg_calls,
        AVG(
            CASE
                WHEN julianday(s.end_date) - julianday(u.event_date) BETWEEN 0 AND 30
                THEN u.active_users
            END
        ) AS last_30d_avg_users,
        AVG(
            CASE
                WHEN julianday(s.end_date) - julianday(u.event_date) BETWEEN 31 AND 60
                THEN u.active_users
            END
        ) AS prior_30d_avg_users
    FROM subscriptions s
    JOIN usage_events u
        ON s.customer_id = u.customer_id
    WHERE s.status = 'churned'
      AND s.end_date IS NOT NULL
    GROUP BY s.customer_id, s.plan_tier, s.end_date
    HAVING prior_30d_avg_calls IS NOT NULL AND last_30d_avg_calls IS NOT NULL
)
SELECT
    plan_tier,
    COUNT(*) AS churned_with_60d_history,
    ROUND(AVG(prior_30d_avg_calls), 1) AS avg_calls_31_60d_before,
    ROUND(AVG(last_30d_avg_calls), 1) AS avg_calls_last_30d,
    ROUND(
        100.0 * (AVG(last_30d_avg_calls) - AVG(prior_30d_avg_calls))
        / NULLIF(AVG(prior_30d_avg_calls), 0),
        1
    ) AS api_calls_pct_change,
    ROUND(AVG(prior_30d_avg_users), 1) AS avg_users_31_60d_before,
    ROUND(AVG(last_30d_avg_users), 1) AS avg_users_last_30d
FROM churned_usage_windows
GROUP BY plan_tier
ORDER BY api_calls_pct_change;


-- Query 2: Active Customer At-Risk Watchlist (Top 15 by Usage Drop > 40% or Failed Invoice)
WITH max_date AS (
    SELECT MAX(event_date) AS ref_date FROM usage_events
),
active_usage_windows AS (
    SELECT
        s.customer_id,
        s.plan_tier,
        s.monthly_price,
        AVG(
            CASE
                WHEN julianday(m.ref_date) - julianday(u.event_date) BETWEEN 0 AND 30
                THEN u.api_calls
            END
        ) AS recent_30d_calls,
        AVG(
            CASE
                WHEN julianday(m.ref_date) - julianday(u.event_date) BETWEEN 31 AND 60
                THEN u.api_calls
            END
        ) AS baseline_30d_calls
    FROM subscriptions s
    CROSS JOIN max_date m
    JOIN usage_events u
        ON s.customer_id = u.customer_id
    WHERE s.status = 'active'
    GROUP BY s.customer_id, s.plan_tier, s.monthly_price
    HAVING baseline_30d_calls > 0 AND recent_30d_calls IS NOT NULL
),
failed_recent_invoices AS (
    SELECT
        customer_id,
        COUNT(*) AS unpaid_invoices
    FROM invoices
    WHERE paid = 0
    GROUP BY customer_id
)
SELECT
    a.customer_id,
    a.plan_tier,
    a.monthly_price,
    ROUND(a.baseline_30d_calls, 1) AS baseline_30d_calls,
    ROUND(a.recent_30d_calls, 1) AS recent_30d_calls,
    ROUND(100.0 * (a.recent_30d_calls - a.baseline_30d_calls) / a.baseline_30d_calls, 1) AS calls_change_pct,
    COALESCE(f.unpaid_invoices, 0) AS unpaid_invoices
FROM active_usage_windows a
LEFT JOIN failed_recent_invoices f
    ON a.customer_id = f.customer_id
WHERE (a.recent_30d_calls - a.baseline_30d_calls) / a.baseline_30d_calls <= -0.40
   OR COALESCE(f.unpaid_invoices, 0) > 0
ORDER BY a.monthly_price DESC, calls_change_pct ASC
LIMIT 15;
