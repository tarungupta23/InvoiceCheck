"""Preserve unreadable invoice item fields as NULL."""

from alembic import op

revision = "ac83c144f112"
down_revision = "281d265d661d"
branch_labels = None
depends_on = None


def change_nullable(nullable: bool) -> None:
    with op.batch_alter_table("invoice_items") as batch:
        for name in ("description", "quantity", "unit_price", "amount"):
            batch.alter_column(name, nullable=nullable)


def upgrade() -> None:
    change_nullable(True)


def downgrade() -> None:
    # Requires correcting incomplete items first. Never fabricate values.
    change_nullable(False)
