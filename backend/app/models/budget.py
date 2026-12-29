from decimal import Decimal

from sqlalchemy import ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..core.database import Base


class Budget(Base):
    __tablename__ = "budgets"
    __table_args__ = (
        UniqueConstraint("department_id", "month", name="uq_budget_department_month"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.id"))
    month: Mapped[str] = mapped_column(String(7))  # YYYY-MM
    allocated_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    used_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), server_default="0")
