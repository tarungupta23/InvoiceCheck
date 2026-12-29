"""Candidate warnings only. Do not expose another employee's invoice data."""

from difflib import SequenceMatcher
from unicodedata import normalize

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Invoice
from app.services.verification_service import Issue
from app.utils.hashing import sha256_file


def file_sha256(content: bytes) -> str:
    return sha256_file(content)


def normalized(value: str | None) -> str:
    return "".join(c for c in normalize("NFKC", value or "").casefold() if c.isalnum())


def similar(a: str, b: str) -> bool:
    if a == b:
        return True
    if min(len(a), len(b)) < 4:
        return False
    # At least 80% sequence similarity, using an integer comparison.
    matches = sum(m.size for m in SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks())
    return 10 * matches >= 4 * (len(a) + len(b))


def duplicate_checks(db: Session, invoice: Invoice) -> list[Issue]:
    flags = {}
    digest = invoice.file_sha256 or invoice.file_hash
    query = select(Invoice.id).where(Invoice.id != invoice.id)
    if digest and db.scalar(query.where(
        (Invoice.file_sha256 == digest) | (Invoice.file_hash == digest)
    ).limit(1)) is not None:
        flags["file"] = "Identical file content"

    vendor = normalized(invoice.vendor_name)
    number = normalized(invoice.invoice_number)
    if vendor:
        candidates = select(
            Invoice.vendor_name, Invoice.invoice_number, Invoice.invoice_date, Invoice.total_amount
        ).where(Invoice.id != invoice.id, Invoice.vendor_name.is_not(None))
        for row in db.execute(candidates.execution_options(yield_per=500)):
            other = normalized(row.vendor_name)
            ref = normalized(row.invoice_number)
            if number and ref:
                if vendor == other and number == ref:
                    flags["identity"] = "Matching vendor and invoice number"
                elif similar(vendor, other) and similar(number, ref):
                    flags["near"] = "Similar vendor and invoice number"
            if (vendor == other and invoice.invoice_date and invoice.total_amount is not None
                    and invoice.invoice_date == row.invoice_date
                    and invoice.total_amount == row.total_amount):
                flags["soft"] = "Matching vendor, date and total"
    return [Issue(f"duplicate.{key}", message, "warning") for key, message in flags.items()]
