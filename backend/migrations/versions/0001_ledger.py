"""Create the transactional service ledger and versioned drafts."""

from alembic import op

revision = "0001_ledger"
down_revision = None


def upgrade():
    # Preserve the original SQLite DDL. PostgreSQL INTEGER columns enforce
    # the storage type themselves and do not provide SQLite's typeof().
    sqlite = op.get_bind().dialect.name == "sqlite"

    def integer_check(column):
        return f"typeof({column})='integer' AND " if sqlite else ""

    statements = [
        "CREATE TABLE auth_sessions (id VARCHAR PRIMARY KEY, business_id VARCHAR NOT NULL, csrf VARCHAR NOT NULL, expires_at INTEGER NOT NULL)",
        "CREATE TABLE customers (id VARCHAR PRIMARY KEY, business_id VARCHAR NOT NULL, name VARCHAR NOT NULL, normalized_name VARCHAR NOT NULL)",
        "CREATE INDEX ix_customers_business_id ON customers (business_id)",
        "CREATE INDEX ix_customers_normalized_name ON customers (normalized_name)",
        "CREATE TABLE jobs (id VARCHAR PRIMARY KEY, business_id VARCHAR NOT NULL, customer_id VARCHAR NOT NULL REFERENCES customers(id), service VARCHAR NOT NULL, completed_date VARCHAR NOT NULL)",
        f"CREATE TABLE invoices (id VARCHAR PRIMARY KEY, business_id VARCHAR NOT NULL, job_id VARCHAR NOT NULL UNIQUE REFERENCES jobs(id), billed_paise INTEGER NOT NULL CHECK({integer_check('billed_paise')}billed_paise>=0 AND billed_paise<=1000000000))",
        f"CREATE TABLE expenses (id VARCHAR PRIMARY KEY, business_id VARCHAR NOT NULL, job_id VARCHAR NOT NULL UNIQUE REFERENCES jobs(id), incurred_paise INTEGER NOT NULL CHECK({integer_check('incurred_paise')}incurred_paise>=0), paid_paise INTEGER CHECK(paid_paise IS NULL OR ({integer_check('paid_paise')}paid_paise>=0 AND paid_paise<=incurred_paise)))",
        f"CREATE TABLE payments (id VARCHAR PRIMARY KEY, business_id VARCHAR NOT NULL, invoice_id VARCHAR NOT NULL REFERENCES invoices(id), amount_paise INTEGER NOT NULL CHECK({integer_check('amount_paise')}amount_paise>0), method VARCHAR NOT NULL, recorded_at INTEGER NOT NULL)",
        "CREATE TABLE reminders (invoice_id VARCHAR PRIMARY KEY REFERENCES invoices(id), business_id VARCHAR NOT NULL, due_date VARCHAR NOT NULL, state VARCHAR NOT NULL CHECK(state IN ('pending','resolved')))",
        "CREATE TABLE drafts (id VARCHAR PRIMARY KEY, business_id VARCHAR NOT NULL, session_id VARCHAR NOT NULL, version INTEGER NOT NULL, state VARCHAR NOT NULL, data JSON NOT NULL, summary_token VARCHAR, summary_expires INTEGER, created_at INTEGER NOT NULL)",
        "CREATE TABLE operations (id VARCHAR PRIMARY KEY, business_id VARCHAR NOT NULL, draft_id VARCHAR NOT NULL UNIQUE REFERENCES drafts(id), key VARCHAR NOT NULL, digest VARCHAR NOT NULL, result JSON NOT NULL, UNIQUE(business_id,key))",
        "CREATE TABLE turns (id VARCHAR PRIMARY KEY, business_id VARCHAR NOT NULL, session_id VARCHAR NOT NULL, turn_id VARCHAR NOT NULL, digest VARCHAR NOT NULL, result JSON NOT NULL, created_at INTEGER NOT NULL, UNIQUE(session_id,turn_id))",
        "CREATE TABLE audit_events (id VARCHAR PRIMARY KEY, business_id VARCHAR NOT NULL, operation_id VARCHAR NOT NULL REFERENCES operations(id), event VARCHAR NOT NULL, recorded_at INTEGER NOT NULL)",
    ]
    for sql in statements:
        op.execute(sql)


def downgrade():
    for table in (
        "audit_events",
        "turns",
        "operations",
        "drafts",
        "reminders",
        "payments",
        "expenses",
        "invoices",
        "jobs",
        "customers",
        "auth_sessions",
    ):
        op.execute(f"DROP TABLE {table}")
