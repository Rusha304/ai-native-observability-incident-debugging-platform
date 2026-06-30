"""Tests for incident assistant reasoning engine."""

from services.incident_assistant.reasoning import reason


def _anomaly(service, atype, desc="test anomaly"):
    return {
        "event_id": f"anom_{service}_{atype}",
        "service_name": service,
        "anomaly_type": atype,
        "severity": "high",
        "description": desc,
        "timestamp": "2024-01-01T00:00:00",
    }


def _log(service, event_name, message="", log_id="log_1"):
    return {
        "id": log_id,
        "service_name": service,
        "event_name": event_name,
        "message": message or event_name,
        "trace_id": "trace_abc",
        "timestamp": "2024-01-01T00:00:00",
    }


def _request(service, latency_ms=2000, req_id="req_1"):
    return {
        "id": req_id,
        "service_name": service,
        "route": "/payments",
        "latency_ms": latency_ms,
        "trace_id": "trace_abc",
        "timestamp": "2024-01-01T00:00:00",
    }


def test_payment_latency_produces_latency_root_cause():
    ctx = {
        "anomalies": [_anomaly("payment-service", "latency_spike")],
        "error_logs": [_log("payment-service", "payment.provider_timeout")],
        "slow_requests": [_request("payment-service", 2031)],
        "slow_spans": [],
        "runbooks": [{"id": "rb1", "title": "Payment Provider Timeout", "snippet": "timeout"}],
    }
    result = reason("Why is checkout slow?", 15, ctx)
    assert "payment" in result.suspected_root_cause.lower()
    assert "payment-service" in result.affected_services
    assert result.confidence >= 0.60
    assert len(result.evidence) > 0


def test_payment_error_evidence():
    ctx = {
        "anomalies": [_anomaly("payment-service", "failure_rate_increase")],
        "error_logs": [
            _log("payment-service", "payment.failed", log_id="l1"),
            _log("payment-service", "payment.provider_timeout", log_id="l2"),
        ],
        "slow_requests": [],
        "slow_spans": [],
        "runbooks": [],
    }
    result = reason("Why are orders failing?", 15, ctx)
    assert "payment" in result.suspected_root_cause.lower()
    assert result.confidence >= 0.60


def test_insufficient_evidence():
    ctx = {"anomalies": [], "error_logs": [], "slow_requests": [], "slow_spans": [], "runbooks": []}
    result = reason("What happened?", 15, ctx)
    assert "insufficient" in result.suspected_root_cause.lower()
    assert result.confidence < 0.40


def test_confidence_increases_with_evidence():
    weak_ctx = {
        "anomalies": [],
        "error_logs": [_log("order-service", "order.payment_failed")],
        "slow_requests": [],
        "slow_spans": [],
        "runbooks": [],
    }
    strong_ctx = {
        "anomalies": [_anomaly("payment-service", "latency_spike")],
        "error_logs": [_log("payment-service", "payment.provider_timeout")],
        "slow_requests": [_request("payment-service")],
        "slow_spans": [],
        "runbooks": [{"id": "rb1", "title": "Payment Provider Timeout"}],
    }
    weak = reason("Why is checkout slow?", 15, weak_ctx)
    strong = reason("Why is checkout slow?", 15, strong_ctx)
    assert strong.confidence > weak.confidence
