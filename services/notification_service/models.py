from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class NotificationRequest(BaseModel):
    order_id: str
    user_id: str
    channel: str = "email"
    message: str = ""


class NotificationResponse(BaseModel):
    notification_id: str
    order_id: str
    status: Literal["sent", "failed"]
    trace_id: str = ""
    sent_at: datetime | None = None
    failure_reason: str | None = None
