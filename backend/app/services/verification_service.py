"""Deterministic invoice checks, independent of extraction and persistence."""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, ROUND_HALF_UP, localcontext

from app.models import Invoice, InvoiceItem

CENT = Decimal("0.01")


@dataclass(frozen=True)
class Issue:
    check: str
    message: str
    severity: str = "error"


@dataclass
class Report:
    issues: list[Issue] = field(default_factory=list)
    computed: dict[str, Decimal] = field(default_factory=dict)

    def compare(self, name: str, expected: Decimal, actual: Decimal | None):
        rounded = expected.quantize(CENT, rounding=ROUND_HALF_UP)
        self.computed[name] = rounded
        if actual is not None and abs(rounded - actual) > CENT:
            self.issues.append(Issue(name, f"Expected {rounded}, found {actual}"))


def verify_invoice(invoice: Invoice, items: list[InvoiceItem]) -> Report:
    report = Report()
    issues = report.issues
    for key in ("vendor_name", "invoice_number", "invoice_date", "currency",
                "subtotal", "tax_amount", "total_amount"):
        value = getattr(invoice, key)
        if value is None or (isinstance(value, str) and not value.strip()):
            issues.append(Issue(key, "Required field missing"))
    if invoice.currency and invoice.currency != "INR":
        issues.append(Issue("currency", "Department budgets require INR"))
    if invoice.invoice_date and invoice.invoice_date > date.today():
        issues.append(Issue("invoice_date", "Future invoice date"))
    for key in ("subtotal", "discount", "tax_amount", "total_amount"):
        value = getattr(invoice, key)
        if value is not None and value < 0:
            issues.append(Issue(key, "Negative amount"))
    if invoice.total_amount == 0:
        issues.append(Issue("total_amount", "Amount must be positive"))
    if not items:
        issues.append(Issue("items", "No line items"))

    with localcontext() as ctx:
        ctx.prec = 48
        subtotal = Decimal("0")
        complete = bool(items)
        for index, item in enumerate(items, 1):
            key = f"items.{index}.amount"
            if not (item.description or "").strip():
                issues.append(Issue(f"items.{index}.description", "Missing description"))
            if None in (item.quantity, item.unit_price, item.amount):
                issues.append(Issue(key, "Missing quantity, unit price or amount"))
                complete = False
                continue
            if item.quantity <= 0 or item.unit_price < 0 or item.amount < 0:
                issues.append(Issue(key, "Invalid quantity or price"))
            report.compare(key, item.quantity * item.unit_price, item.amount)
            subtotal += item.amount
        if complete:
            report.compare("subtotal", subtotal, invoice.subtotal)
        # Missing discount means no discount for comparison only; never alter extraction.
        discount = invoice.discount or Decimal("0")
        if invoice.subtotal is not None:
            if discount > invoice.subtotal:
                issues.append(Issue("discount", "Discount exceeds subtotal"))
            if invoice.tax_amount is not None:
                report.compare("total_amount", invoice.subtotal - discount + invoice.tax_amount,
                               invoice.total_amount)
    return report
