from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from ..core.database import Base


class VerificationResult(Base):
    __tablename__ = "verification_results"

    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoices.id"), index=True)
    check_name: Mapped[str]
    result: Mapped[str]
    details: Mapped[str | None]
