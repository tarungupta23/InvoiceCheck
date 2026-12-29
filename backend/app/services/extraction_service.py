import json
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import Invoice, InvoiceItem, VerificationResult
from app.schemas.extraction import Extraction
from app.services import gemini_service
from app.services.duplicate_service import duplicate_checks, file_sha256
from app.services.verification_service import verify_invoice


def extract_invoice(db: Session, user_id: int, content: bytes, mime: str) -> Invoice:
    try:
        text = gemini_service.extract_json(content, mime)
        data = Extraction.model_validate_json(text)
        raw = json.loads(text)
    except Exception:
        raise HTTPException(502, "Invoice extraction failed") from None

    fields = data.model_dump(exclude={"items"})
    for key in ("currency", "vendor_gstin"):
        if fields[key]:
            fields[key] = fields[key].upper()
    now = datetime.now(timezone.utc)
    digest = file_sha256(content)
    invoice = Invoice(
        **fields, user_id=user_id, file_hash=digest, file_sha256=digest,
        file_path="", status="extracted", raw_extraction=raw,
        created_at=now, updated_at=now,
    )
    try:
        db.add(invoice)
        db.flush()
        items = [InvoiceItem(invoice_id=invoice.id, **item.model_dump())
                 for item in data.items or []]
        db.add_all(items)
        report = verify_invoice(invoice, items)
        db.add(VerificationResult(
            invoice_id=invoice.id, check_name="arithmetic",
            result="error" if report.issues else "pass",
            details=json.dumps(report.computed, default=str),
        ))
        for issue in report.issues + duplicate_checks(db, invoice):
            db.add(VerificationResult(
                invoice_id=invoice.id, check_name=issue.check,
                result=issue.severity, details=issue.message,
            ))
        db.commit()
    except Exception:
        db.rollback()
        raise
    return invoice
