from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, PositiveInt

from app.schemas.extraction import Money


class BudgetCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    department_id: PositiveInt
    month: str = Field(pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$")
    allocated_amount: Money = Field(ge=0)


class BudgetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    department_id: int
    month: str
    allocated_amount: Decimal
    used_amount: Decimal
