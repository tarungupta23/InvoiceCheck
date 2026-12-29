from fastapi import APIRouter, Depends, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import department_scope, get_current_user, require_roles
from app.models import Invoice, InvoiceItem, User, VerificationResult
from app.services.approval_service import submit_invoice
from app.schemas.invoice import InvoiceDetail, InvoiceSummary
from app.services.extraction_service import extract_invoice
from app.utils.file_handler import read_upload

router = APIRouter(prefix="/api/invoices", tags=["invoices"])


def accessible(user: User):
    query = select(Invoice)
    if user.role == "employee":
        return query.where(Invoice.user_id == user.id)
    department_id = department_scope(user)
    if department_id is not None:
        query = query.join(User).where(User.department_id == department_id)
    return query


def detail(db: Session, invoice: Invoice) -> InvoiceDetail:
    items = db.scalars(select(InvoiceItem).where(
        InvoiceItem.invoice_id == invoice.id
    ).order_by(InvoiceItem.id)).all()
    checks = db.scalars(select(VerificationResult).filter_by(invoice_id=invoice.id)
                        .order_by(VerificationResult.id)).all()
    return InvoiceDetail.model_validate({
        **vars(invoice), "items": items, "verification_results": checks,
    })


@router.post("/{id}/submit", response_model=InvoiceSummary)
def submit(id: int, user: User = Depends(require_roles("employee")),
           db: Session = Depends(get_db)):
    return submit_invoice(db, id, user)


@router.post("/upload", status_code=201)
def upload(
    file: UploadFile, user: User = Depends(require_roles("employee")),
    db: Session = Depends(get_db),
) -> InvoiceDetail:
    content, mime = read_upload(file)
    user_id = user.id
    db.rollback()  # Release the authentication read transaction during the AI call.
    invoice = extract_invoice(db, user_id, content, mime)
    return detail(db, invoice)


@router.get("", response_model=list[InvoiceSummary])
def list_invoices(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.scalars(accessible(user).order_by(Invoice.id.desc())).all()


@router.get("/{id}")
def get_invoice(
    id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db),
) -> InvoiceDetail:
    invoice = db.scalar(accessible(user).where(Invoice.id == id))
    if invoice is None:
        raise HTTPException(404, "Invoice not found")
    return detail(db, invoice)
