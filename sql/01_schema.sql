-- ============================================================================
-- SaaS Cohort Retention & Churn Analysis - Database Schema (SQLite)
-- ============================================================================

DROP TABLE IF EXISTS usage_events;
DROP TABLE IF EXISTS invoices;
DROP TABLE IF EXISTS subscriptions;
DROP TABLE IF EXISTS customers;

CREATE TABLE customers (
    customer_id         INTEGER PRIMARY KEY,
    signup_date         DATE NOT NULL,
    acquisition_channel TEXT NOT NULL,  -- 'Organic', 'Paid Search', 'Referral', 'Partner'
    company_size        TEXT NOT NULL,  -- 'Startup', 'SMB', 'Mid-Market', 'Enterprise'
    country             TEXT NOT NULL
);

CREATE TABLE subscriptions (
    subscription_id     INTEGER PRIMARY KEY,
    customer_id         INTEGER NOT NULL REFERENCES customers(customer_id),
    plan_tier           TEXT NOT NULL,  -- 'Starter', 'Pro', 'Enterprise'
    monthly_price       REAL NOT NULL,
    start_date          DATE NOT NULL,
    end_date            DATE,           -- NULL if still active
    status              TEXT NOT NULL   -- 'active', 'churned'
);

CREATE TABLE invoices (
    invoice_id          INTEGER PRIMARY KEY,
    subscription_id     INTEGER NOT NULL REFERENCES subscriptions(subscription_id),
    customer_id         INTEGER NOT NULL REFERENCES customers(customer_id),
    invoice_date        DATE NOT NULL,
    amount              REAL NOT NULL,
    paid                INTEGER NOT NULL -- 1 = paid, 0 = failed/unpaid
);

CREATE TABLE usage_events (
    event_id            INTEGER PRIMARY KEY,
    customer_id         INTEGER NOT NULL REFERENCES customers(customer_id),
    event_date          DATE NOT NULL,
    active_users        INTEGER NOT NULL,
    api_calls           INTEGER NOT NULL
);

-- Indexes for analytical query performance
CREATE INDEX idx_customers_signup ON customers(signup_date);
CREATE INDEX idx_subs_customer ON subscriptions(customer_id, start_date);
CREATE INDEX idx_invoices_cust_date ON invoices(customer_id, invoice_date);
CREATE INDEX idx_usage_cust_date ON usage_events(customer_id, event_date);
