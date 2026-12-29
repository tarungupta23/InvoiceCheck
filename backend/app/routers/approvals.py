from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_roles
from app.models import Invoice, User
from app.routers.invoices import accessible
from app.schemas.approval import Review
from app.schemas.invoice import InvoiceSummary
from app.services.approval_service import approve_invoice

router = APIRouter(prefix="/api/approvals", tags=["approvals"])
reviewer = require_roles("manager", "admin")


@router.get("/pending", response_model=list[InvoiceSummary])
def pending(user: User = Depends(reviewer), db: Session = Depends(get_db)):
    return db.scalars(accessible(user).where(Invoice.status == "pending")
                      .order_by(Invoice.id)).all()


@router.post("/{id}/approve", response_model=InvoiceSummary)
def approve(id: int, review: Review | None = None, user: User = Depends(reviewer),
            db: Session = Depends(get_db)):
    return approve_invoice(db, id, user, review.comments if review else None)
