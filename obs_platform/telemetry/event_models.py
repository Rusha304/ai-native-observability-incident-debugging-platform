"""Telemetry event Pydantic models."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from obs_platform.utils.ids import new_id
from obs_platform.utils.time import utc_now


class LogEvent(BaseModel):
    id: str = Field(default_factory=lambda: new_id("log_"))
    timestamp: datetime = Field(default_factory=utc_now)
    service_name: str
    level: str = "info"
    event_name: str = ""
    message: str = ""
    trace_id: str = ""
    span_id: str = ""
    request_id: str = ""
    route: str = ""
    method: str = ""
    status_code: int = 0
    latency_ms: float = 0.0
    order_id: str = ""
    payment_id: str = ""
    user_id: str = ""
    attributes_json: str = "{}"


class RequestEvent(BaseModel):
    id: str = Field(default_factory=lambda: new_id("req_"))
    timestamp: datetime = Field(default_factory=utc_now)
    service_name: str
    route: str = ""
    method: str = ""
    status_code: int = 0
    latency_ms: float = 0.0
    trace_id: str = ""
    span_id: str = ""
    request_id: str = ""
    success: int = 1
    error_type: str = ""
    attributes_json: str = "{}"


class SpanEvent(BaseModel):
    id: str = Field(default_factory=lambda: new_id("span_"))
    timestamp: datetime = Field(default_factory=utc_now)
    trace_id: str = ""
    span_id: str = ""
    parent_span_id: str = ""
    service_name: str = ""
    operation_name: str = ""
    duration_ms: float = 0.0
    status_code: str = "OK"
    status_message: str = ""
    attributes_json: str = "{}"


class MetricEvent(BaseModel):
    id: str = Field(default_factory=lambda: new_id("met_"))
    timestamp: datetime = Field(default_factory=utc_now)
    service_name: str
    metric_name: str
    metric_type: str = "counter"
    value: float = 0.0
    labels_json: str = "{}"
    trace_id: str = ""
    span_id: str = ""


class AnomalyEvent(BaseModel):
    event_id: str = Field(default_factory=lambda: new_id("anom_"))
    timestamp: datetime = Field(default_factory=utc_now)
    service_name: str
    anomaly_type: str
    severity: str
    current_value: float
    baseline_value: float
    description: str
    evidence_query: str = ""
    evidence_json: str = "{}"
    created_at: datetime = Field(default_factory=utc_now)


def event_to_dict(event: BaseModel) -> dict[str, Any]:
    data = event.model_dump()
    for key, val in data.items():
        if isinstance(val, datetime):
            data[key] = val.isoformat()
    return data
