"""Tests for telemetry event shape."""

from obs_platform.telemetry.event_models import LogEvent, RequestEvent, SpanEvent


def test_log_event_required_fields():
    event = LogEvent(
        service_name="order-service",
        event_name="order.created",
        message="Order created",
        trace_id="trace123",
        request_id="req456",
        span_id="span789",
    )
    data = event.model_dump()
    assert data["service_name"] == "order-service"
    assert data["trace_id"] == "trace123"
    assert data["request_id"] == "req456"
    assert data["span_id"] == "span789"
    assert data["id"].startswith("log_")


def test_request_event_required_fields():
    event = RequestEvent(
        service_name="payment-service",
        route="/payments",
        method="POST",
        status_code=200,
        latency_ms=45.2,
        trace_id="trace123",
        request_id="req456",
    )
    data = event.model_dump()
    assert data["route"] == "/payments"
    assert data["latency_ms"] == 45.2
    assert data["trace_id"] == "trace123"


def test_span_event_has_trace_and_span_ids():
    event = SpanEvent(
        trace_id="trace123",
        span_id="span789",
        service_name="order-service",
        operation_name="POST /orders",
        duration_ms=120.5,
    )
    data = event.model_dump()
    assert data["trace_id"] == "trace123"
    assert data["span_id"] == "span789"
