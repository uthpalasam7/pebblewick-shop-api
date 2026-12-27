from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100)]
Email = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")]
Status = Literal["new", "packed", "shipped", "cancelled"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ProductIn(Strict):
    sku: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Z0-9-]{3,30}$")] = Field(examples=["MUG-BLUE"])
    name: Text = Field(examples=["Blue stoneware mug"])
    category: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=40)] = Field(examples=["kitchen"])
    price_cents: int = Field(gt=0, le=10_000_000, examples=[1800])
    stock: int = Field(0, ge=0, le=1_000_000, examples=[24])
    low_stock_at: int = Field(5, ge=0, le=1_000_000)


class ProductPatch(Strict):
    name: Text | None = None
    category: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=40)] | None = None
    price_cents: int | None = Field(None, gt=0, le=10_000_000)
    low_stock_at: int | None = Field(None, ge=0, le=1_000_000)
    active: bool | None = None

    @model_validator(mode="after")
    def no_empty_values(self):
        if not self.model_fields_set or any(getattr(self, f) is None for f in self.model_fields_set):
            raise ValueError("Send at least one field, and no empty values.")
        return self


class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    sku: str
    name: str
    category: str
    price_cents: int
    stock: int


class ProductPage(BaseModel):
    items: list[ProductOut]
    total: int
    page: int
    pages: int


class StockChange(Strict):
    change: int = Field(ge=-1_000_000, le=1_000_000, examples=[12], description="Positive to add, negative to remove")
    reason: Text = Field(examples=["New delivery"])


class StockMoveOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    change: int
    stock_after: int
    reason: str
    created_at: datetime


class OrderLineIn(Strict):
    product_id: int = Field(gt=0, examples=[1])
    quantity: int = Field(gt=0, le=100, examples=[2])


class OrderIn(Strict):
    customer_name: Text = Field(examples=["Olivia Brown"])
    customer_email: Email = Field(examples=["olivia@example.com"])
    items: list[OrderLineIn] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def each_product_once(self):
        ids = [i.product_id for i in self.items]
        if len(ids) != len(set(ids)):
            raise ValueError("List each product once and set its quantity.")
        return self


class OrderLineOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    product_id: int
    name: str
    quantity: int
    price_cents: int


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    code: str
    status: Status
    total_cents: int
    items: list[OrderLineOut]
    created_at: datetime


class StaffOrderOut(OrderOut):
    id: int
    customer_name: str
    customer_email: str


class StatusChange(Strict):
    status: Literal["packed", "shipped", "cancelled"]


class BestSeller(BaseModel):
    name: str
    sold: int


class Sales(BaseModel):
    days: int
    orders: int
    revenue_cents: int
    best_sellers: list[BestSeller]


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class Problem(BaseModel):
    detail: str
