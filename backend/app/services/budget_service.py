"""Budget operations use the caller's session and never commit independently."""

from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Budget


def lock_budget(db: Session, department_id: int, month: str, amount: Decimal) -> Budget:
    if amount <= 0:
        raise HTTPException(422, "Amount must be positive")
    budget = db.scalar(
        select(Budget).filter_by(department_id=department_id, month=month)
        .with_for_update().execution_options(populate_existing=True)
    )
    if budget is None:
        raise HTTPException(409, "No department budget for this invoice month")
    if budget.used_amount + amount > budget.allocated_amount:
        raise HTTPException(409, "Insufficient department budget")
    return budget
