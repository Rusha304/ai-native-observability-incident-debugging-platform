"""Evidence retrieval from ClickHouse and Qdrant."""

from typing import Any

from obs_platform.storage.clickhouse import query
from obs_platform.utils.embeddings import embed_text
from services.incident_assistant.log_index import index_error_logs, search_error_logs
from services.incident_assistant.runbook_store import search_runbooks


def retrieve_context(question: str, time_window_minutes: int = 15) -> dict[str, list[dict[str, Any]]]:
    params = {"mins": time_window_minutes}

    anomalies = query(
        """
        SELECT event_id, timestamp, service_name, anomaly_type, severity,
               current_value, baseline_value, description
        FROM anomalies
        WHERE timestamp >= now() - INTERVAL {mins:UInt32} MINUTE
        ORDER BY timestamp DESC
        LIMIT 20
        """,
        params,
    )

    error_logs = query(
        """
        SELECT id, timestamp, service_name, event_name, message, trace_id, order_id, latency_ms
        FROM logs
        WHERE timestamp >= now() - INTERVAL {mins:UInt32} MINUTE
          AND (level = 'error' OR event_name LIKE '%failed%' OR event_name LIKE '%timeout%')
        ORDER BY timestamp DESC
        LIMIT 30
        """,
        params,
    )

    slow_requests = query(
        """
        SELECT id, timestamp, service_name, route, latency_ms, trace_id, status_code, success
        FROM request_events
        WHERE timestamp >= now() - INTERVAL {mins:UInt32} MINUTE
          AND latency_ms >= 500
        ORDER BY latency_ms DESC
        LIMIT 20
        """,
        params,
    )

    slow_spans = query(
        """
        SELECT id, timestamp, service_name, operation_name, duration_ms, trace_id
        FROM span_events
        WHERE timestamp >= now() - INTERVAL {mins:UInt32} MINUTE
          AND duration_ms >= 500
        ORDER BY duration_ms DESC
        LIMIT 20
        """,
        params,
    )

    runbooks = search_runbooks(embed_text(question), limit=3)

    # Keep the Qdrant error-log index fresh, then retrieve by relevance to the
    # question rather than recency — that's what gets passed to the LLM.
    index_error_logs(error_logs)
    relevant_logs = search_error_logs(question, limit=8)

    return {
        "anomalies": anomalies,
        "error_logs": error_logs,
        "relevant_logs": relevant_logs,
        "slow_requests": slow_requests,
        "slow_spans": slow_spans,
        "runbooks": runbooks,
    }


def get_recent_anomalies(limit: int = 20) -> list[dict[str, Any]]:
    return query(
        "SELECT * FROM anomalies ORDER BY timestamp DESC LIMIT {limit:UInt32}",
        {"limit": limit},
    )


def get_recent_logs(limit: int = 50) -> list[dict[str, Any]]:
    return query(
        "SELECT * FROM logs ORDER BY timestamp DESC LIMIT {limit:UInt32}",
        {"limit": limit},
    )


def get_trace(trace_id: str) -> dict[str, list[dict[str, Any]]]:
    spans = query(
        "SELECT * FROM span_events WHERE trace_id = {tid:String} ORDER BY timestamp",
        {"tid": trace_id},
    )
    logs = query(
        "SELECT * FROM logs WHERE trace_id = {tid:String} ORDER BY timestamp",
        {"tid": trace_id},
    )
    requests = query(
        "SELECT * FROM request_events WHERE trace_id = {tid:String} ORDER BY timestamp",
        {"tid": trace_id},
    )
    return {"spans": spans, "logs": logs, "requests": requests}
