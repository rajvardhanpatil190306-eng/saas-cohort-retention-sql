-- ============================================================================
-- 02_cohort_retention.sql
-- Cohort Retention Analysis (Monthly Signup Cohorts, Month 0..12 Matrix)
-- Note: SQLite uses DATE(col, 'start of month'); in PostgreSQL/DuckDB use
--       DATE_TRUNC('month', col).
-- ============================================================================

-- Query 1: Monthly Cohort Retention Matrix (Retention % for Months 0 to 6)
WITH customer_cohorts AS (
    SELECT
        customer_id,
        DATE(signup_date, 'start of month') AS cohort_month
    FROM customers
),
monthly_activity AS (
    SELECT DISTINCT
        i.customer_id,
        DATE(i.invoice_date, 'start of month') AS activity_month
    FROM invoices i
    WHERE i.paid = 1
),
cohort_activity AS (
    SELECT
        c.cohort_month,
        c.customer_id,
        (
            (CAST(strftime('%Y', a.activity_month) AS INTEGER) - CAST(strftime('%Y', c.cohort_month) AS INTEGER)) * 12
            + (CAST(strftime('%m', a.activity_month) AS INTEGER) - CAST(strftime('%m', c.cohort_month) AS INTEGER))
        ) AS month_number
    FROM customer_cohorts c
    JOIN monthly_activity a
        ON c.customer_id = a.customer_id
),
cohort_counts AS (
    SELECT
        cohort_month,
        month_number,
        COUNT(DISTINCT customer_id) AS active_customers
    FROM cohort_activity
    WHERE month_number BETWEEN 0 AND 12
    GROUP BY cohort_month, month_number
),
cohort_with_size AS (
    SELECT
        cohort_month,
        month_number,
        active_customers,
        FIRST_VALUE(active_customers) OVER (
            PARTITION BY cohort_month
            ORDER BY month_number
        ) AS cohort_size
    FROM cohort_counts
)
SELECT
    strftime('%Y-%m', cohort_month) AS cohort,
    MAX(cohort_size) AS cohort_size,
    ROUND(100.0 * MAX(CASE WHEN month_number = 0 THEN active_customers END) / MAX(cohort_size), 1) AS m0_pct,
    ROUND(100.0 * MAX(CASE WHEN month_number = 1 THEN active_customers END) / MAX(cohort_size), 1) AS m1_pct,
    ROUND(100.0 * MAX(CASE WHEN month_number = 2 THEN active_customers END) / MAX(cohort_size), 1) AS m2_pct,
    ROUND(100.0 * MAX(CASE WHEN month_number = 3 THEN active_customers END) / MAX(cohort_size), 1) AS m3_pct,
    ROUND(100.0 * MAX(CASE WHEN month_number = 4 THEN active_customers END) / MAX(cohort_size), 1) AS m4_pct,
    ROUND(100.0 * MAX(CASE WHEN month_number = 5 THEN active_customers END) / MAX(cohort_size), 1) AS m5_pct,
    ROUND(100.0 * MAX(CASE WHEN month_number = 6 THEN active_customers END) / MAX(cohort_size), 1) AS m6_pct
FROM cohort_with_size
GROUP BY cohort_month
ORDER BY cohort_month;


-- Query 2: Retention at Month 3 & Month 6 by Plan Tier and Acquisition Channel
WITH customer_base AS (
    SELECT
        c.customer_id,
        c.acquisition_channel,
        s.plan_tier,
        DATE(c.signup_date, 'start of month') AS cohort_month
    FROM customers c
    JOIN subscriptions s
        ON c.customer_id = s.customer_id
    WHERE DATE(c.signup_date, 'start of month') <= DATE('2025-12-01') -- Ensure at least 6 months of maturity
),
activity AS (
    SELECT DISTINCT
        i.customer_id,
        DATE(i.invoice_date, 'start of month') AS activity_month
    FROM invoices i
    WHERE i.paid = 1
),
cohort_offsets AS (
    SELECT
        cb.plan_tier,
        cb.acquisition_channel,
        cb.customer_id,
        (
            (CAST(strftime('%Y', a.activity_month) AS INTEGER) - CAST(strftime('%Y', cb.cohort_month) AS INTEGER)) * 12
            + (CAST(strftime('%m', a.activity_month) AS INTEGER) - CAST(strftime('%m', cb.cohort_month) AS INTEGER))
        ) AS month_number
    FROM customer_base cb
    JOIN activity a
        ON cb.customer_id = a.customer_id
)
SELECT
    plan_tier,
    acquisition_channel,
    COUNT(DISTINCT CASE WHEN month_number = 0 THEN customer_id END) AS total_customers,
    ROUND(
        100.0 * COUNT(DISTINCT CASE WHEN month_number = 3 THEN customer_id END)
        / NULLIF(COUNT(DISTINCT CASE WHEN month_number = 0 THEN customer_id END), 0),
        1
    ) AS m3_retention_pct,
    ROUND(
        100.0 * COUNT(DISTINCT CASE WHEN month_number = 6 THEN customer_id END)
        / NULLIF(COUNT(DISTINCT CASE WHEN month_number = 0 THEN customer_id END), 0),
        1
    ) AS m6_retention_pct
FROM cohort_offsets
GROUP BY plan_tier, acquisition_channel
ORDER BY plan_tier, m6_retention_pct DESC;
