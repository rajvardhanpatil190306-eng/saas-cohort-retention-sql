# SaaS Cohort Retention & Churn Analysis (SQL)

An end-to-end SQL data analysis project simulating 18 months of B2B SaaS subscription, billing, and product usage data (`2025-01` to `2026-06`). Built to demonstrate **intermediate-to-advanced SQL** skills for Data Science and Data Analysis roles.

## Business Questions Answered
1. **Cohort Retention:** When we group users by signup month, what percentage remain active in Months 1 through 6, and how does retention vary by plan tier and acquisition channel?
2. **Customer LTV & Lifespan:** What is the historical Customer Lifetime Value (LTV) and average lifespan before churn across `Starter`, `Pro`, and `Enterprise` plans?
3. **Early Warning Signals:** How much does product usage (`api_calls`, `active_users`) drop in the 30 days prior to cancellation, and which active accounts are currently at risk?

## Project Structure
```text
saas-cohort-retention-sql/
├── data/
│   └── saas_analytics.db            # Generated SQLite database (1,200 customers)
├── scripts/
│   ├── generate_data.py             # Generates realistic SaaS cohorts, invoices & usage
│   ├── run_analysis.py              # Runs all SQL scripts and prints formatted tables
│   └── visualize.py                 # Generates cohort heatmap, MRR/LTV, & churn charts
├── charts/                          # Generated PNG visualizations (after running visualize.py)
├── sql/
│   ├── 01_schema.sql                # Tables & analytical indexes
│   ├── 02_cohort_retention.sql      # Cohort retention matrix & channel breakdown
│   ├── 03_ltv_and_churn_lifespan.sql# LTV, lifespan before churn, & MoM MRR growth
│   └── 04_early_warning_signals.sql # 30-day pre-churn drop & at-risk watchlist
└── README.md
```

## SQL Techniques Demonstrated
- **CTEs & Multi-Table Joins:** Connecting `customers`, `subscriptions`, `invoices`, and `usage_events`.
- **Window Functions:** `FIRST_VALUE()` for dynamic cohort sizing, `LAG()` for Month-over-Month MRR growth.
- **Cohort & Date Math:** Month truncation (`DATE(..., 'start of month')` in SQLite; `DATE_TRUNC('month', ...)` in PostgreSQL/DuckDB) and `julianday()` lifespan calculations.
- **Conditional Aggregation:** Pivoting cohort retention months and comparing 30-day vs. 31–60-day usage windows.

## How to Run
Requires **Python 3.10+** (uses built-in `sqlite3`, no external packages needed):

```bash
# 1. Generate the SQLite database (1,200 customers, 8,246 invoices, 33,850 usage events)
python scripts/generate_data.py

# 2. Run all SQL analysis scripts
python scripts/run_analysis.py

# 3. Generate charts in charts/
python scripts/visualize.py
```

## Visualizations
![Cohort Retention Heatmap](charts/01_cohort_retention_heatmap.png)
![MRR and LTV Overview](charts/02_mrr_and_ltv_overview.png)
![Pre-Churn Usage Drop](charts/03_prechurn_usage_drop.png)

## Key Findings (From Sample Run)
- **Plan Tier Retention & LTV:** `Enterprise` has the lowest overall churn (`21.3%`) and highest historical LTV (`$2,413.84`) with an average churned lifespan of `6.15` months, compared to `Starter` (`53.3%` churn, `$170.06` LTV, `4.66` months lifespan).
- **Channel Quality:** Within `Pro` and `Starter`, `Referral` cohorts retain significantly better at Month 6 (`80.6%` for Pro, `57.5%` for Starter) than `Paid Search` (`62.6%` for Pro, `43.7%` for Starter).
- **Pre-Churn Usage Drop:** Churned accounts across all tiers show an average `~62%–63%` drop in `api_calls` in the final 30 days before cancellation compared to the prior 31–60 day window—making usage decay a strong early-warning trigger for Customer Success outreach.

## Next Steps to Extend This Project
- Load `data/saas_analytics.db` into **Tableau / Power BI** or **Python (`matplotlib`/`seaborn`)** to visualize the cohort retention heatmap.
- Add a **PostgreSQL / DuckDB** version using `DATE_TRUNC` and `GENERATE_SERIES` for missing cohort months.
- Build a logistic regression or survival analysis model in Python on top of the SQL feature views.
