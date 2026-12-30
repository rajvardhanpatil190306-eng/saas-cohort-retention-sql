"""Generate realistic SaaS billing, subscription, and usage data in SQLite."""

import calendar
from datetime import date, timedelta
from pathlib import Path
import random
import sqlite3

ROOT_DIR = Path(__file__).resolve().parent.parent
SCHEMA_PATH = ROOT_DIR / "sql" / "01_schema.sql"
DB_PATH = ROOT_DIR / "data" / "saas_analytics.db"

RANDOM_SEED = 42
ANALYSIS_END_DATE = date(2026, 6, 30)
COHORT_START_DATE = date(2025, 1, 1)

CHANNELS = ["Organic", "Paid Search", "Referral", "Partner"]
CHANNEL_WEIGHTS = [0.40, 0.30, 0.20, 0.10]

COMPANY_SIZES = ["Startup", "SMB", "Mid-Market", "Enterprise"]
SIZE_WEIGHTS = [0.45, 0.30, 0.17, 0.08]

COUNTRIES = ["US", "UK", "Germany", "Canada", "India", "Australia"]
COUNTRY_WEIGHTS = [0.45, 0.15, 0.12, 0.10, 0.10, 0.08]

PLAN_CONFIG = {
    "Starter": {"price": 29.0, "monthly_churn_prob": 0.11, "base_calls": 220, "base_users": 3},
    "Pro": {"price": 99.0, "monthly_churn_prob": 0.06, "base_calls": 950, "base_users": 10},
    "Enterprise": {"price": 299.0, "monthly_churn_prob": 0.025, "base_calls": 3800, "base_users": 35},
}


def add_months(d: date, months: int) -> date:
    """Return date shifted forward by `months`, clamping day to month end."""
    year = d.year + (d.month - 1 + months) // 12
    month = (d.month - 1 + months) % 12 + 1
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(d.day, last_day))


def pick_plan(company_size: str, rng: random.Random) -> str:
    if company_size == "Startup":
        return rng.choices(["Starter", "Pro", "Enterprise"], weights=[0.70, 0.28, 0.02])[0]
    if company_size == "SMB":
        return rng.choices(["Starter", "Pro", "Enterprise"], weights=[0.35, 0.55, 0.10])[0]
    if company_size == "Mid-Market":
        return rng.choices(["Starter", "Pro", "Enterprise"], weights=[0.10, 0.55, 0.35])[0]
    return rng.choices(["Starter", "Pro", "Enterprise"], weights=[0.02, 0.28, 0.70])[0]


def generate_dataset(num_customers: int = 1200) -> None:
    rng = random.Random(RANDOM_SEED)
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))

    customers_rows = []
    subs_rows = []
    invoices_rows = []
    usage_rows = []

    sub_id = 1
    inv_id = 1
    event_id = 1

    total_days = (ANALYSIS_END_DATE - COHORT_START_DATE).days

    for cust_id in range(1, num_customers + 1):
        signup_offset = rng.randint(0, total_days - 15)
        signup_date = COHORT_START_DATE + timedelta(days=signup_offset)
        channel = rng.choices(CHANNELS, weights=CHANNEL_WEIGHTS)[0]
        company_size = rng.choices(COMPANY_SIZES, weights=SIZE_WEIGHTS)[0]
        country = rng.choices(COUNTRIES, weights=COUNTRY_WEIGHTS)[0]

        customers_rows.append(
            (cust_id, signup_date.isoformat(), channel, company_size, country)
        )

        plan = pick_plan(company_size, rng)
        cfg = PLAN_CONFIG[plan]
        price = cfg["price"]
        churn_prob = cfg["monthly_churn_prob"]
        if channel == "Paid Search":
            churn_prob *= 1.25  # Paid search cohorts tend to churn slightly higher
        elif channel == "Referral":
            churn_prob *= 0.75  # Referrals retain better

        # Simulate month-by-month billing until ANALYSIS_END_DATE or churn
        current_bill_date = signup_date
        end_date = None
        status = "active"
        month_idx = 0

        while current_bill_date <= ANALYSIS_END_DATE:
            # Month 0 is always paid on signup
            paid = 1
            if month_idx > 0 and rng.random() < 0.03:
                paid = 0  # Occasional failed payment

            invoices_rows.append(
                (inv_id, sub_id, cust_id, current_bill_date.isoformat(), price, paid)
            )
            inv_id += 1

            # Check if customer churns during this billing cycle
            if month_idx >= 1 and rng.random() < churn_prob:
                churn_day_offset = rng.randint(3, 27)
                candidate_end = current_bill_date + timedelta(days=churn_day_offset)
                if candidate_end <= ANALYSIS_END_DATE:
                    end_date = candidate_end
                    status = "churned"
                    break

            month_idx += 1
            current_bill_date = add_months(signup_date, month_idx)

        subs_rows.append(
            (
                sub_id,
                cust_id,
                plan,
                price,
                signup_date.isoformat(),
                end_date.isoformat() if end_date else None,
                status,
            )
        )

        # Generate weekly usage snapshots; churned accounts show a usage drop 30 days prior
        # Also simulate ~8% of active customers experiencing a recent usage drop (at-risk)
        is_at_risk_active = status == "active" and rng.random() < 0.08
        usage_stop = end_date if end_date else ANALYSIS_END_DATE
        usage_date = signup_date

        while usage_date <= usage_stop:
            decay_factor = 1.0
            if end_date is not None:
                days_before_churn = (end_date - usage_date).days
                if days_before_churn <= 30:
                    decay_factor = rng.uniform(0.20, 0.55)
            elif is_at_risk_active and (ANALYSIS_END_DATE - usage_date).days <= 30:
                decay_factor = rng.uniform(0.25, 0.50)

            active_users = max(
                1, int(cfg["base_users"] * decay_factor * rng.uniform(0.75, 1.25))
            )
            api_calls = max(
                5, int(cfg["base_calls"] * decay_factor * rng.uniform(0.70, 1.30))
            )

            usage_rows.append(
                (event_id, cust_id, usage_date.isoformat(), active_users, api_calls)
            )
            event_id += 1
            usage_date += timedelta(days=7)

        sub_id += 1

    conn.executemany(
        "INSERT INTO customers VALUES (?, ?, ?, ?, ?)", customers_rows
    )
    conn.executemany(
        "INSERT INTO subscriptions VALUES (?, ?, ?, ?, ?, ?, ?)", subs_rows
    )
    conn.executemany(
        "INSERT INTO invoices VALUES (?, ?, ?, ?, ?, ?)", invoices_rows
    )
    conn.executemany(
        "INSERT INTO usage_events VALUES (?, ?, ?, ?, ?)", usage_rows
    )
    conn.commit()
    conn.close()

    print(
        f"Generated {len(customers_rows)} customers, {len(subs_rows)} subscriptions, "
        f"{len(invoices_rows)} invoices, {len(usage_rows)} usage events -> {DB_PATH}"
    )


if __name__ == "__main__":
    generate_dataset()
