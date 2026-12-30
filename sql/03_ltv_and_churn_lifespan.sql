-- ============================================================================
-- 03_ltv_and_churn_lifespan.sql
-- Customer Lifetime Value (LTV), Average Lifespan Before Churn, & MRR Dynamics
-- ============================================================================

-- Query 1: Historical LTV, Churn Rate, and Average Lifespan Before Churn by Plan Tier
WITH customer_revenue AS (
    SELECT
        s.customer_id,
        s.plan_tier,
        s.monthly_price,
        s.status,
        s.start_date,
        s.end_date,
        COALESCE(SUM(CASE WHEN i.paid = 1 THEN i.amount ELSE 0 END), 0) AS total_paid_ltv,
        COUNT(CASE WHEN i.paid = 1 THEN 1 END) AS paid_invoices
    FROM subscriptions s
    LEFT JOIN invoices i
        ON s.subscription_id = i.subscription_id
    GROUP BY
        s.customer_id, s.plan_tier, s.monthly_price,
        s.status, s.start_date, s.end_date
)
SELECT
    plan_tier,
    COUNT(*) AS total_customers,
    SUM(CASE WHEN status = 'churned' THEN 1 ELSE 0 END) AS churned_customers,
    ROUND(100.0 * SUM(CASE WHEN status = 'churned' THEN 1 ELSE 0 END) / COUNT(*), 1) AS overall_churn_pct,
    ROUND(AVG(total_paid_ltv), 2) AS avg_historical_ltv,
    ROUND(AVG(CASE WHEN status = 'churned' THEN total_paid_ltv END), 2) AS avg_churned_ltv,
    ROUND(
        AVG(
            CASE
                WHEN status = 'churned'
                THEN (julianday(end_date) - julianday(start_date)) / 30.44
            END
        ),
        2
    ) AS avg_lifespan_months_before_churn
FROM customer_revenue
GROUP BY plan_tier
ORDER BY avg_historical_ltv DESC;


-- Query 2: Average Lifespan & Churn Rate by Company Size
SELECT
    c.company_size,
    COUNT(*) AS customers,
    ROUND(100.0 * SUM(CASE WHEN s.status = 'churned' THEN 1 ELSE 0 END) / COUNT(*), 1) AS churn_pct,
    ROUND(
        AVG(
            CASE
                WHEN s.status = 'churned'
                THEN julianday(s.end_date) - julianday(s.start_date)
            END
        ),
        1
    ) AS avg_days_before_churn
FROM customers c
JOIN subscriptions s
    ON c.customer_id = s.customer_id
GROUP BY c.company_size
ORDER BY churn_pct DESC;


-- Query 3: Monthly Recurring Revenue (MRR) & Month-over-Month Growth using LAG()
WITH monthly_mrr AS (
    SELECT
        strftime('%Y-%m', DATE(invoice_date, 'start of month')) AS billing_month,
        COUNT(DISTINCT customer_id) AS paying_customers,
        ROUND(SUM(amount), 2) AS mrr
    FROM invoices
    WHERE paid = 1
    GROUP BY DATE(invoice_date, 'start of month')
)
SELECT
    billing_month,
    paying_customers,
    mrr,
    LAG(mrr) OVER (ORDER BY billing_month) AS prev_month_mrr,
    ROUND(mrr - LAG(mrr) OVER (ORDER BY billing_month), 2) AS mrr_change,
    ROUND(
        100.0 * (mrr - LAG(mrr) OVER (ORDER BY billing_month))
        / NULLIF(LAG(mrr) OVER (ORDER BY billing_month), 0),
        1
    ) AS mom_growth_pct
FROM monthly_mrr
ORDER BY billing_month;
