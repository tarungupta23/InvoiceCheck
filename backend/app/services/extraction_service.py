import json
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import Invoice, InvoiceItem
from app.schemas.extraction import Extraction
from app.services import gemini_service
from app.utils.hashing import sha256_file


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
    invoice = Invoice(
        **fields, user_id=user_id, file_hash=sha256_file(content),
        file_path="", status="extracted", raw_extraction=raw,
        created_at=now, updated_at=now,
    )
    try:
        db.add(invoice)
        db.flush()
        db.add_all(InvoiceItem(invoice_id=invoice.id, **item.model_dump())
                   for item in data.items or [])
        db.commit()
    except Exception:
        db.rollback()
        raise
    return invoice
