"""Add indexed SHA-256 while retaining the legacy file_hash for old writers."""

from alembic import op
import sqlalchemy as sa

revision = "b24a71c303fe"
down_revision = "ac83c144f112"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("invoices", sa.Column("file_sha256", sa.String(64), nullable=True))
    valid = ("file_hash ~ '^[0-9A-Fa-f]{64}$'" if op.get_bind().dialect.name == "postgresql"
             else "length(file_hash) = 64 AND file_hash NOT GLOB '*[^0-9a-fA-F]*'")
    op.execute("UPDATE invoices SET file_sha256 = lower(file_hash) WHERE " + valid)
    op.create_index("ix_invoices_file_sha256", "invoices", ["file_sha256"])


def downgrade():
    op.drop_index("ix_invoices_file_sha256", table_name="invoices")
    op.drop_column("invoices", "file_sha256")
