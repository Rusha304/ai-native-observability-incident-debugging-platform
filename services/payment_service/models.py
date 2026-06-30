from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from obs_platform.utils.time import utc_now


class PaymentRequest(BaseModel):
    order_id: str
    user_id: str
    amount: float
    currency: str = "USD"


class PaymentResponse(BaseModel):
    payment_id: str
    order_id: str
    status: Literal["succeeded", "failed"]
    trace_id: str = ""
    processed_at: datetime | None = None
    failure_reason: str | None = None


class FailureModeRequest(BaseModel):
    mode: Literal["normal", "latency", "errors", "intermittent"]
    latency_ms: int = 0
    error_rate: float = 0.0


class FailureModeResponse(BaseModel):
    mode: str
    latency_ms: int = 0
    error_rate: float = 0.0
