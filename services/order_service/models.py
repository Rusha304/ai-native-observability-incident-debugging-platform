from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class OrderItem(BaseModel):
    sku: str
    quantity: int = 1


class CreateOrderRequest(BaseModel):
    user_id: str
    amount: float
    currency: str = "USD"
    items: list[OrderItem] = Field(default_factory=list)


class OrderResponse(BaseModel):
    order_id: str
    status: Literal["paid", "failed"]
    payment_id: str | None = None
    trace_id: str = ""
    failure_reason: str | None = None
    created_at: datetime | None = None
