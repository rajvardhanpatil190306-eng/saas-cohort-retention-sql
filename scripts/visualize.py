"""Generate portfolio-ready visualizations from the SaaS SQLite database."""

from pathlib import Path
import sqlite3

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

ROOT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = ROOT_DIR / "data" / "saas_analytics.db"
CHARTS_DIR = ROOT_DIR / "charts"

sns.set_theme(style="whitegrid", context="notebook")


def plot_cohort_heatmap(conn: sqlite3.Connection) -> Path:
    """Plot monthly signup cohort retention heatmap (Months 0 to 6)."""
    query = """
    WITH customer_cohorts AS (
        SELECT customer_id, DATE(signup_date, 'start of month') AS cohort_month
        FROM customers
    ),
    monthly_activity AS (
        SELECT DISTINCT customer_id, DATE(invoice_date, 'start of month') AS activity_month
        FROM invoices
        WHERE paid = 1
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
        JOIN monthly_activity a ON c.customer_id = a.customer_id
    ),
    cohort_counts AS (
        SELECT cohort_month, month_number, COUNT(DISTINCT customer_id) AS active_customers
        FROM cohort_activity
        WHERE month_number BETWEEN 0 AND 6
        GROUP BY cohort_month, month_number
    ),
    cohort_with_size AS (
        SELECT
            cohort_month,
            month_number,
            active_customers,
            FIRST_VALUE(active_customers) OVER (
                PARTITION BY cohort_month ORDER BY month_number
            ) AS cohort_size
        FROM cohort_counts
    )
    SELECT
        strftime('%Y-%m', cohort_month) AS cohort,
        MAX(cohort_size) AS cohort_size,
        ROUND(100.0 * MAX(CASE WHEN month_number = 0 THEN active_customers END) / MAX(cohort_size), 1) AS M0,
        ROUND(100.0 * MAX(CASE WHEN month_number = 1 THEN active_customers END) / MAX(cohort_size), 1) AS M1,
        ROUND(100.0 * MAX(CASE WHEN month_number = 2 THEN active_customers END) / MAX(cohort_size), 1) AS M2,
        ROUND(100.0 * MAX(CASE WHEN month_number = 3 THEN active_customers END) / MAX(cohort_size), 1) AS M3,
        ROUND(100.0 * MAX(CASE WHEN month_number = 4 THEN active_customers END) / MAX(cohort_size), 1) AS M4,
        ROUND(100.0 * MAX(CASE WHEN month_number = 5 THEN active_customers END) / MAX(cohort_size), 1) AS M5,
        ROUND(100.0 * MAX(CASE WHEN month_number = 6 THEN active_customers END) / MAX(cohort_size), 1) AS M6
    FROM cohort_with_size
    GROUP BY cohort_month
    ORDER BY cohort_month;
    """
    df = pd.read_sql_query(query, conn)
    df["label"] = df["cohort"] + " (n=" + df["cohort_size"].astype(str) + ")"
    heatmap_df = df.set_index("label")[["M0", "M1", "M2", "M3", "M4", "M5", "M6"]]

    fig, ax = plt.subplots(figsize=(10, 7))
    sns.heatmap(
        heatmap_df,
        annot=True,
        fmt=".1f",
        cmap="YlGnBu",
        vmin=40,
        vmax=100,
        linewidths=0.5,
        cbar_kws={"label": "Retention (%)"},
        ax=ax,
    )
    ax.set_title("SaaS Monthly Cohort Retention Matrix (%)", fontsize=14, fontweight="bold", pad=12)
    ax.set_xlabel("Months Since Signup", fontsize=11)
    ax.set_ylabel("Signup Cohort", fontsize=11)
    plt.tight_layout()

    out_path = CHARTS_DIR / "01_cohort_retention_heatmap.png"
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path


def plot_mrr_and_ltv(conn: sqlite3.Connection) -> Path:
    """Plot Monthly Recurring Revenue (MRR) trend and Historical LTV by Plan Tier."""
    mrr_query = """
    SELECT
        strftime('%Y-%m', DATE(invoice_date, 'start of month')) AS billing_month,
        ROUND(SUM(amount), 2) AS mrr
    FROM invoices
    WHERE paid = 1
    GROUP BY DATE(invoice_date, 'start of month')
    ORDER BY billing_month;
    """
    ltv_query = """
    WITH customer_revenue AS (
        SELECT
            s.customer_id,
            s.plan_tier,
            s.status,
            COALESCE(SUM(CASE WHEN i.paid = 1 THEN i.amount ELSE 0 END), 0) AS total_paid_ltv
        FROM subscriptions s
        LEFT JOIN invoices i ON s.subscription_id = i.subscription_id
        GROUP BY s.customer_id, s.plan_tier, s.status
    )
    SELECT
        plan_tier,
        ROUND(AVG(total_paid_ltv), 2) AS avg_ltv,
        ROUND(100.0 * SUM(CASE WHEN status = 'churned' THEN 1 ELSE 0 END) / COUNT(*), 1) AS churn_pct
    FROM customer_revenue
    GROUP BY plan_tier
    ORDER BY avg_ltv DESC;
    """
    mrr_df = pd.read_sql_query(mrr_query, conn)
    ltv_df = pd.read_sql_query(ltv_query, conn)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.5))

    # Panel 1: MRR Trend
    ax1.plot(mrr_df["billing_month"], mrr_df["mrr"] / 1000.0, marker="o", color="#1f77b4", linewidth=2.2)
    ax1.fill_between(mrr_df["billing_month"], mrr_df["mrr"] / 1000.0, alpha=0.15, color="#1f77b4")
    ax1.set_title("Monthly Recurring Revenue (MRR)", fontsize=13, fontweight="bold")
    ax1.set_xlabel("Billing Month")
    ax1.set_ylabel("MRR ($ Thousands)")
    ax1.tick_params(axis="x", rotation=45)

    # Panel 2: LTV & Churn by Plan Tier
    bars = ax2.bar(ltv_df["plan_tier"], ltv_df["avg_ltv"], color=["#2ca02c", "#1f77b4", "#ff7f0e"], width=0.55)
    ax2.set_title("Average Historical LTV & Churn Rate by Tier", fontsize=13, fontweight="bold")
    ax2.set_xlabel("Plan Tier")
    ax2.set_ylabel("Average Historical LTV ($)")
    ax2.set_ylim(0, ltv_df["avg_ltv"].max() * 1.22)

    for bar, (_, row) in zip(bars, ltv_df.iterrows()):
        ax2.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 45,
            f"${row['avg_ltv']:,.0f}\n({row['churn_pct']}% churn)",
            ha="center",
            va="bottom",
            fontsize=9.5,
            fontweight="bold",
        )

    plt.tight_layout()
    out_path = CHARTS_DIR / "02_mrr_and_ltv_overview.png"
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path


def plot_prechurn_usage_drop(conn: sqlite3.Connection) -> Path:
    """Plot API call drop in the final 30 days before churn vs prior 31-60 days."""
    query = """
    WITH churned_usage_windows AS (
        SELECT
            s.customer_id,
            s.plan_tier,
            AVG(CASE WHEN julianday(s.end_date) - julianday(u.event_date) BETWEEN 0 AND 30 THEN u.api_calls END) AS last_30d_calls,
            AVG(CASE WHEN julianday(s.end_date) - julianday(u.event_date) BETWEEN 31 AND 60 THEN u.api_calls END) AS prior_30d_calls
        FROM subscriptions s
        JOIN usage_events u ON s.customer_id = u.customer_id
        WHERE s.status = 'churned' AND s.end_date IS NOT NULL
        GROUP BY s.customer_id, s.plan_tier
        HAVING prior_30d_calls IS NOT NULL AND last_30d_calls IS NOT NULL
    )
    SELECT
        plan_tier,
        ROUND(AVG(prior_30d_calls), 1) AS prior_31_60d,
        ROUND(AVG(last_30d_calls), 1) AS last_30d,
        ROUND(100.0 * (AVG(last_30d_calls) - AVG(prior_30d_calls)) / NULLIF(AVG(prior_30d_calls), 0), 1) AS pct_change
    FROM churned_usage_windows
    GROUP BY plan_tier
    ORDER BY prior_31_60d DESC;
    """
    df = pd.read_sql_query(query, conn)
    melted = df.melt(
        id_vars=["plan_tier", "pct_change"],
        value_vars=["prior_31_60d", "last_30d"],
        var_name="window",
        value_name="avg_api_calls",
    )
    melted["window"] = melted["window"].map({
        "prior_31_60d": "31–60 Days Before Churn",
        "last_30d": "Final 30 Days Before Churn",
    })

    fig, ax = plt.subplots(figsize=(9, 5.2))
    sns.barplot(
        data=melted,
        x="plan_tier",
        y="avg_api_calls",
        hue="window",
        palette=["#4c72b0", "#dd8452"],
        ax=ax,
    )
    ax.set_title("Early Warning Signal: API Usage Drop Before Churn", fontsize=13, fontweight="bold")
    ax.set_xlabel("Plan Tier")
    ax.set_ylabel("Average Weekly API Calls")
    ax.legend(title="Time Window")

    for i, row in df.iterrows():
        ax.text(
            i,
            max(row["prior_31_60d"], row["last_30d"]) * 1.03,
            f"{row['pct_change']}% drop",
            ha="center",
            fontsize=10,
            fontweight="bold",
            color="#c44e52",
        )

    ax.set_ylim(0, df["prior_31_60d"].max() * 1.15)
    plt.tight_layout()

    out_path = CHARTS_DIR / "03_prechurn_usage_drop.png"
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path


def main() -> None:
    if not DB_PATH.exists():
        raise FileNotFoundError(f"Database not found at {DB_PATH}. Run scripts/generate_data.py first.")

    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)

    paths = [
        plot_cohort_heatmap(conn),
        plot_mrr_and_ltv(conn),
        plot_prechurn_usage_drop(conn),
    ]
    conn.close()

    for p in paths:
        print(f"Saved chart: {p}")


if __name__ == "__main__":
    main()
