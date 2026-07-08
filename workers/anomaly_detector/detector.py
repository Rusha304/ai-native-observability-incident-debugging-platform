"""Anomaly detection logic."""

import json
from datetime import datetime
from typing import Any

from obs_platform.telemetry.event_models import AnomalyEvent
from obs_platform.utils.ids import new_id
from obs_platform.utils.time import utc_now
from workers.anomaly_detector.config import AnomalySettings
from workers.anomaly_detector.ml_detector import score_minute_metrics
from workers.anomaly_detector.repository import (
    get_error_rate,
    get_minute_metrics,
    get_p95_latency,
    get_payment_failure_rate,
    get_recent_event_count,
    get_slow_downstream_spans,
    insert_anomaly,
)

LATENCY_MULTIPLIER = 2.5
ERROR_RATE_MULTIPLIER = 2.0
FAILURE_RATE_THRESHOLD = 0.15
ML_SCORED_SERVICES = ("order-service", "payment-service", "notification-service")
ML_LOOKBACK_MINUTES = 90


def detect_anomalies(settings: AnomalySettings | None = None) -> list[dict[str, Any]]:
    settings = settings or AnomalySettings()
    min_count = settings.anomaly_min_event_count
    anomalies: list[dict[str, Any]] = []

    # 1. payment-service p95 latency spike
    current_p95, current_cnt = get_p95_latency("payment-service", 2)
    baseline_p95, baseline_cnt = get_p95_latency("payment-service", 10)
    if (
        current_cnt >= min_count
        and baseline_cnt >= min_count
        and baseline_p95 > 0
        and current_p95 > baseline_p95 * LATENCY_MULTIPLIER
    ):
        anomalies.append(_make_anomaly(
            "payment-service",
            "latency_spike",
            "high",
            current_p95,
            baseline_p95,
            f"payment-service p95 latency {current_p95:.0f}ms exceeds "
            f"{LATENCY_MULTIPLIER}x baseline {baseline_p95:.0f}ms",
            "SELECT * FROM request_events WHERE service_name='payment-service' ORDER BY latency_ms DESC LIMIT 20",
        ))

    # 2. order-service error-rate increase
    current_err, current_cnt = get_error_rate("order-service", 2)
    baseline_err, baseline_cnt = get_error_rate("order-service", 10)
    if (
        current_cnt >= min_count
        and baseline_cnt >= min_count
        and current_err > max(baseline_err * ERROR_RATE_MULTIPLIER, 0.1)
    ):
        anomalies.append(_make_anomaly(
            "order-service",
            "error_rate_increase",
            "high",
            current_err,
            baseline_err,
            f"order-service error rate {current_err:.2%} exceeds baseline {baseline_err:.2%}",
            "SELECT * FROM request_events WHERE service_name='order-service' AND success=0 LIMIT 20",
        ))

    # 3. payment-service failure-rate increase
    current_fail, fail_cnt = get_payment_failure_rate(2)
    baseline_fail, _ = get_payment_failure_rate(10)
    if fail_cnt >= min_count and current_fail > max(baseline_fail * ERROR_RATE_MULTIPLIER, FAILURE_RATE_THRESHOLD):
        anomalies.append(_make_anomaly(
            "payment-service",
            "failure_rate_increase",
            "high",
            current_fail,
            baseline_fail,
            f"payment-service failure rate {current_fail:.2%} exceeds baseline {baseline_fail:.2%}",
            "SELECT * FROM logs WHERE service_name='payment-service' AND level='error' LIMIT 20",
        ))

    # 4. missing telemetry
    recent_count = get_recent_event_count(5)
    if recent_count < min_count:
        anomalies.append(_make_anomaly(
            "platform",
            "missing_telemetry",
            "medium",
            float(recent_count),
            float(min_count),
            f"Only {recent_count} request events in last 5 minutes (min expected: {min_count})",
            "SELECT count() FROM request_events WHERE timestamp >= now() - INTERVAL 5 MINUTE",
        ))

    # 5. slow downstream dependency pattern
    slow_spans = get_slow_downstream_spans(5, threshold_ms=1500)
    if len(slow_spans) >= 3:
        avg_duration = sum(float(s.get("duration_ms", 0)) for s in slow_spans) / len(slow_spans)
        anomalies.append(_make_anomaly(
            slow_spans[0].get("service_name", "unknown"),
            "slow_downstream",
            "medium",
            avg_duration,
            1500.0,
            f"Detected {len(slow_spans)} slow downstream spans (avg {avg_duration:.0f}ms)",
            "SELECT * FROM span_events WHERE duration_ms >= 1500 ORDER BY duration_ms DESC LIMIT 20",
            evidence_json={"slow_spans": slow_spans[:5]},
        ))

    # 6. Isolation Forest outlier scoring per service. Complements the rules:
    # catches intermittent faults that individual thresholds miss, at the cost
    # of needing enough per-minute history to fit a baseline.
    flagged_services = {a["service_name"] for a in anomalies}
    for service in ML_SCORED_SERVICES:
        if service in flagged_services:
            continue
        try:
            outliers = score_minute_metrics(get_minute_metrics(service, ML_LOOKBACK_MINUTES))
        except Exception:
            # ML scoring is best-effort; the rule-based checks above already ran.
            continue
        if not outliers:
            continue
        worst = min(outliers, key=lambda r: r["ml_score"])
        anomalies.append(_make_anomaly(
            service,
            "ml_outlier",
            "medium",
            float(worst["ml_score"]),
            float(worst["ml_threshold"]),
            f"Isolation Forest flagged {len(outliers)} of the last 5 minutes for {service} "
            f"(worst score {worst['ml_score']:.4f}, threshold {worst['ml_threshold']:.4f})",
            f"SELECT * FROM request_events WHERE service_name='{service}' "
            "ORDER BY timestamp DESC LIMIT 50",
            evidence_json={"flagged_minutes": [str(r.get("minute", "")) for r in outliers]},
        ))

    for anom in anomalies:
        insert_anomaly(anom)

    return anomalies


def _make_anomaly(
    service: str,
    anomaly_type: str,
    severity: str,
    current: float,
    baseline: float,
    description: str,
    evidence_query: str,
    evidence_json: dict | None = None,
) -> dict[str, Any]:
    event = AnomalyEvent(
        event_id=new_id("anom_"),
        service_name=service,
        anomaly_type=anomaly_type,
        severity=severity,
        current_value=current,
        baseline_value=baseline,
        description=description,
        evidence_query=evidence_query,
        evidence_json=json.dumps(evidence_json or {}),
    )
    data = event.model_dump()
    for key, val in data.items():
        if isinstance(val, datetime):
            data[key] = val.replace(tzinfo=None) if val.tzinfo else val
    return data
