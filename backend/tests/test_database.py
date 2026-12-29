"""Schema checks using an isolated in-memory database."""

from decimal import Decimal

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import Base
from app.models import Approval, Budget, Department, Invoice, InvoiceItem, User, VerificationResult


def test_schema_and_budget_uniqueness():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    models = (Approval, Budget, Department, Invoice, InvoiceItem, User, VerificationResult)
    assert set(Base.metadata.tables) == {model.__tablename__ for model in models}

    with Session(engine) as db:
        db.add(Department(id=1, name="Finance"))
        db.flush()
        fields = dict(department_id=1, month="2026-01", allocated_amount=Decimal("123.45"))
        db.add(Budget(**fields))
        db.commit()
        budget = db.scalar(select(Budget))
        assert budget.allocated_amount == Decimal("123.45")
        assert budget.used_amount == 0
        db.add(Budget(**fields))
        with pytest.raises(IntegrityError):
            db.flush()
