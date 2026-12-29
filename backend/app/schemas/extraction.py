from datetime import date
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

Money = Annotated[Decimal, Field(max_digits=18, decimal_places=2)]
Unit = Annotated[Decimal, Field(max_digits=18, decimal_places=4)]
Rate = Annotated[Decimal, Field(max_digits=9, decimal_places=4)]


class ExtractedItem(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    description: str | None
    quantity: Unit | None
    unit_price: Unit | None
    tax_rate: Rate | None
    amount: Money | None


class Extraction(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    vendor_name: str | None
    vendor_gstin: str | None
    invoice_number: str | None
    invoice_date: date | None
    currency: str | None = Field(max_length=3)
    subtotal: Money | None
    discount: Money | None
    tax_rate: Rate | None
    tax_amount: Money | None
    total_amount: Money | None
    items: list[ExtractedItem] | None
