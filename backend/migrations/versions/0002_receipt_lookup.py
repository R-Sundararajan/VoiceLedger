"""Index receipt totals and invoice histories."""
from alembic import op

revision = "0002_receipt_lookup"
down_revision = "0001_ledger"


def upgrade():
    op.create_index("ix_payments_invoice", "payments", ["business_id", "invoice_id"])


def downgrade():
    op.drop_index("ix_payments_invoice", table_name="payments")
