"""State transitions share the request transaction already opened by authentication."""

from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import Approval, Budget, Invoice, InvoiceItem, User
from app.services.budget_service import lock_budget
from app.services.verification_service import verify_invoice


def locked_invoice(db: Session, invoice_id: int) -> Invoice:
    invoice = db.scalar(select(Invoice).where(Invoice.id == invoice_id)
                        .with_for_update().execution_options(populate_existing=True))
    if invoice is None:
        raise HTTPException(404, "Invoice not found")
    return invoice


def submit_invoice(db: Session, invoice_id: int, employee: User) -> Invoice:
    try:
        invoice = locked_invoice(db, invoice_id)
        if employee.role != "employee" or invoice.user_id != employee.id:
            raise HTTPException(404, "Invoice not found")
        if invoice.status != "extracted":
            raise HTTPException(409, "Only extracted invoices may be submitted")
        items = list(db.scalars(select(InvoiceItem).filter_by(invoice_id=invoice.id)))
        if verify_invoice(invoice, items).issues:
            raise HTTPException(409, "Resolve verification errors before submission")
        invoice.status = "pending"
        db.commit()
        return invoice
    except Exception:
        db.rollback()
        raise


def approve_invoice(db: Session, invoice_id: int, reviewer: User,
                    comments: str | None = None) -> Invoice:
    try:
        invoice = locked_invoice(db, invoice_id)
        owner = db.get(User, invoice.user_id)
        if reviewer.role not in ("admin", "manager") or reviewer.id == invoice.user_id:
            raise HTTPException(403, "Reviewer not permitted")
        if reviewer.role == "manager" and reviewer.department_id != owner.department_id:
            raise HTTPException(404, "Invoice not found")
        if invoice.status != "pending":
            raise HTTPException(409, "Only pending invoices may be approved")
        if invoice.currency != "INR" or not invoice.invoice_date or invoice.total_amount is None:
            raise HTTPException(409, "Missing invoice date, INR currency or total")
        amount = invoice.total_amount
        month = invoice.invoice_date.strftime("%Y-%m")
        budget = lock_budget(db, owner.department_id, month, amount)
        # Conditional SQL also guards stale writes if a database ignores FOR UPDATE.
        changed = db.execute(
            update(Invoice).where(Invoice.id == invoice.id, Invoice.status == "pending")
            .values(status="approved")
        )
        if changed.rowcount != 1:
            raise HTTPException(409, "Invoice no longer pending")
        charged = db.execute(
            update(Budget).where(Budget.id == budget.id,
                                 Budget.used_amount + amount <= Budget.allocated_amount)
            .values(used_amount=Budget.used_amount + amount)
        )
        if charged.rowcount != 1:
            raise HTTPException(409, "Insufficient department budget")
        db.add(Approval(invoice_id=invoice.id, reviewer_id=reviewer.id, decision="approved",
                        comments=comments, reviewed_at=datetime.now(timezone.utc)))
        db.commit()
        return invoice
    except Exception:
        db.rollback()
        raise
