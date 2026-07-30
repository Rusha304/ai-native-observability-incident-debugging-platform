"""ClickHouse batch writer for telemetry events."""

from datetime import datetime
from typing import Any

from obs_platform.storage.clickhouse import insert_rows
from obs_platform.utils.retry import retry_sync


def _parse_ts(val: Any) -> datetime:
    if isinstance(val, datetime):
        return val
    if isinstance(val, str):
        return datetime.fromisoformat(val.replace("Z", "+00:00")).replace(tzinfo=None)
    return datetime.utcnow()


def write_logs(rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    prepared = []
    for r in rows:
        prepared.append({
            "id": r.get("id", ""),
            "timestamp": _parse_ts(r.get("timestamp")),
            "service_name": r.get("service_name", ""),
            "level": r.get("level", "info"),
            "event_name": r.get("event_name", ""),
            "message": r.get("message", ""),
            "trace_id": r.get("trace_id", ""),
            "span_id": r.get("span_id", ""),
            "request_id": r.get("request_id", ""),
            "route": r.get("route", ""),
            "method": r.get("method", ""),
            "status_code": int(r.get("status_code", 0)),
            "latency_ms": float(r.get("latency_ms", 0)),
            "order_id": r.get("order_id", ""),
            "payment_id": r.get("payment_id", ""),
            "user_id": r.get("user_id", ""),
            "attributes_json": r.get("attributes_json", "{}"),
        })
    retry_sync(lambda: insert_rows("logs", prepared))


def write_requests(rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    prepared = []
    for r in rows:
        prepared.append({
            "id": r.get("id", ""),
            "timestamp": _parse_ts(r.get("timestamp")),
            "service_name": r.get("service_name", ""),
            "route": r.get("route", ""),
            "method": r.get("method", ""),
            "status_code": int(r.get("status_code", 0)),
            "latency_ms": float(r.get("latency_ms", 0)),
            "trace_id": r.get("trace_id", ""),
            "span_id": r.get("span_id", ""),
            "request_id": r.get("request_id", ""),
            "success": int(r.get("success", 1)),
            "error_type": r.get("error_type", ""),
            "attributes_json": r.get("attributes_json", "{}"),
        })
    retry_sync(lambda: insert_rows("request_events", prepared))


def write_spans(rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    prepared = []
    for r in rows:
        prepared.append({
            "id": r.get("id", ""),
            "timestamp": _parse_ts(r.get("timestamp")),
            "trace_id": r.get("trace_id", ""),
            "span_id": r.get("span_id", ""),
            "parent_span_id": r.get("parent_span_id", ""),
            "service_name": r.get("service_name", ""),
            "operation_name": r.get("operation_name", ""),
            "duration_ms": float(r.get("duration_ms", 0)),
            "status_code": r.get("status_code", "OK"),
            "status_message": r.get("status_message", ""),
            "attributes_json": r.get("attributes_json", "{}"),
        })
    retry_sync(lambda: insert_rows("span_events", prepared))


def write_metrics(rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    prepared = []
    for r in rows:
        prepared.append({
            "id": r.get("id", ""),
            "timestamp": _parse_ts(r.get("timestamp")),
            "service_name": r.get("service_name", ""),
            "metric_name": r.get("metric_name", ""),
            "metric_type": r.get("metric_type", "counter"),
            "value": float(r.get("value", 0)),
            "labels_json": r.get("labels_json", "{}"),
            "trace_id": r.get("trace_id", ""),
            "span_id": r.get("span_id", ""),
        })
    retry_sync(lambda: insert_rows("metric_events", prepared))
