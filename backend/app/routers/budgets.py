from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import department_scope, require_roles
from app.models import Budget, Department, User
from app.schemas.budget import BudgetCreate, BudgetOut

router = APIRouter(prefix="/api/budgets", tags=["budgets"])


@router.post("", response_model=BudgetOut, status_code=201)
def allocate(data: BudgetCreate, db: Session = Depends(get_db),
             admin: User = Depends(require_roles("admin"))):
    if db.get(Department, data.department_id) is None:
        raise HTTPException(404, "Department not found")
    budget = Budget(**data.model_dump(), used_amount=Decimal("0.00"))
    db.add(budget)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Department budget already exists for month") from None
    return budget


@router.get("/{department_id}", response_model=BudgetOut)
def read_budget(department_id: int, month: str | None = None,
                db: Session = Depends(get_db),
                user: User = Depends(require_roles("manager", "admin"))):
    if department_scope(user) not in (None, department_id):
        raise HTTPException(403, "Department access denied")
    budget = db.scalar(select(Budget).filter_by(
        department_id=department_id, month=month or date.today().strftime("%Y-%m")))
    if not budget:
        raise HTTPException(404, "Budget not found")
    return budget
