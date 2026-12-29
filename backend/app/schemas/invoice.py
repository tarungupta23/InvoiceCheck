from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from app.schemas.extraction import ExtractedItem


class InvoiceSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
    vendor_name: str | None
    invoice_number: str | None
    currency: str | None
    total_amount: Decimal | None
    status: str
    created_at: datetime


class ItemOut(ExtractedItem):
    model_config = ConfigDict(from_attributes=True)
    id: int


class CheckOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    check_name: str
    result: str
    details: str | None


class InvoiceDetail(InvoiceSummary):
    vendor_gstin: str | None
    invoice_date: date | None
    subtotal: Decimal | None
    discount: Decimal | None
    tax_rate: Decimal | None
    tax_amount: Decimal | None
    updated_at: datetime
    raw_extraction: dict | None
    items: list[ItemOut]
    verification_results: list[CheckOut]
