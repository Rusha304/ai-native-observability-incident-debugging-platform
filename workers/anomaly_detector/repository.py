"""ClickHouse queries for anomaly detection."""

from typing import Any

from obs_platform.storage.clickhouse import query


def get_p95_latency(service: str, minutes: int) -> tuple[float, int]:
    rows = query(
        """
        SELECT quantile(0.95)(latency_ms) AS p95, count() AS cnt
        FROM request_events
        WHERE service_name = {service:String}
          AND timestamp >= now() - INTERVAL {mins:UInt32} MINUTE
        """,
        {"service": service, "mins": minutes},
    )
    if not rows:
        return 0.0, 0
    return float(rows[0].get("p95") or 0), int(rows[0].get("cnt") or 0)


def get_error_rate(service: str, minutes: int) -> tuple[float, int]:
    rows = query(
        """
        SELECT
            countIf(success = 0) / greatest(count(), 1) AS error_rate,
            count() AS cnt
        FROM request_events
        WHERE service_name = {service:String}
          AND timestamp >= now() - INTERVAL {mins:UInt32} MINUTE
        """,
        {"service": service, "mins": minutes},
    )
    if not rows:
        return 0.0, 0
    return float(rows[0].get("error_rate") or 0), int(rows[0].get("cnt") or 0)


def get_payment_failure_rate(minutes: int) -> tuple[float, int]:
    rows = query(
        """
        SELECT
            countIf(event_name IN ('payment.failed', 'payment.provider_timeout')) / greatest(count(), 1) AS fail_rate,
            count() AS cnt
        FROM logs
        WHERE service_name = 'payment-service'
          AND timestamp >= now() - INTERVAL {mins:UInt32} MINUTE
        """,
        {"mins": minutes},
    )
    if not rows:
        return 0.0, 0
    return float(rows[0].get("fail_rate") or 0), int(rows[0].get("cnt") or 0)


def get_recent_event_count(minutes: int) -> int:
    rows = query(
        """
        SELECT count() AS cnt FROM request_events
        WHERE timestamp >= now() - INTERVAL {mins:UInt32} MINUTE
        """,
        {"mins": minutes},
    )
    return int(rows[0]["cnt"]) if rows else 0


def get_slow_downstream_spans(minutes: int, threshold_ms: float = 1000) -> list[dict[str, Any]]:
    return query(
        """
        SELECT service_name, operation_name, duration_ms, trace_id, id
        FROM span_events
        WHERE timestamp >= now() - INTERVAL {mins:UInt32} MINUTE
          AND duration_ms >= {threshold:Float64}
        ORDER BY duration_ms DESC
        LIMIT 10
        """,
        {"mins": minutes, "threshold": threshold_ms},
    )


def get_minute_metrics(service: str, minutes: int) -> list[dict[str, Any]]:
    """Per-minute p95 latency and error rate, oldest first, for ML scoring."""
    return query(
        """
        SELECT
            toStartOfMinute(timestamp) AS minute,
            quantile(0.95)(latency_ms) AS p95,
            countIf(success = 0) / greatest(count(), 1) AS error_rate,
            count() AS cnt
        FROM request_events
        WHERE service_name = {service:String}
          AND timestamp >= now() - INTERVAL {mins:UInt32} MINUTE
        GROUP BY minute
        ORDER BY minute
        """,
        {"service": service, "mins": minutes},
    )


def insert_anomaly(record: dict[str, Any]) -> None:
    from obs_platform.storage.clickhouse import insert_rows

    insert_rows("anomalies", [record])
