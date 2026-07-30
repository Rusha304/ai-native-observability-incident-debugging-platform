"""Prometheus metrics helpers with dual-write to Redpanda."""

import asyncio
import json
import logging

from prometheus_client import Counter, Histogram

logger = logging.getLogger(__name__)

HTTP_REQUESTS = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["service", "method", "route", "status"],
)

HTTP_DURATION = Histogram(
    "http_request_duration_seconds",
    "HTTP request duration",
    ["service", "method", "route"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)

ORDER_SUCCESS = Counter("order_success_total", "Successful orders", ["service"])
ORDER_FAILURE = Counter("order_failure_total", "Failed orders", ["service"])
PAYMENT_SUCCESS = Counter("payment_success_total", "Successful payments", ["service"])
PAYMENT_FAILURE = Counter("payment_failure_total", "Failed payments", ["service"])
NOTIFICATION_SUCCESS = Counter(
    "notification_success_total", "Successful notifications", ["service"]
)
NOTIFICATION_FAILURE = Counter(
    "notification_failure_total", "Failed notifications", ["service"]
)


async def _publish_metric_event(
    service: str,
    metric_name: str,
    value: float,
    metric_type: str = "counter",
    labels: dict | None = None,
    trace_id: str = "",
    span_id: str = "",
) -> None:
    from obs_platform.telemetry.event_models import MetricEvent
    from obs_platform.telemetry.kafka_publisher import publish_metric

    event = MetricEvent(
        service_name=service,
        metric_name=metric_name,
        metric_type=metric_type,
        value=value,
        labels_json=json.dumps(labels) if labels else "{}",
        trace_id=trace_id,
        span_id=span_id,
    )
    await publish_metric(event)


def _schedule_metric_publish(
    service: str,
    metric_name: str,
    value: float,
    metric_type: str = "counter",
    labels: dict | None = None,
) -> None:
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return
    loop.create_task(_publish_metric_event(service, metric_name, value, metric_type, labels))


def inc_counter(counter: Counter, service: str, metric_name: str, **labels: str) -> None:
    """Increment a Prometheus counter and dual-write a snapshot to Redpanda."""
    counter.labels(service=service, **labels).inc()
    publish_labels = {"service": service, **labels}
    _schedule_metric_publish(service, metric_name, 1.0, "counter", publish_labels)


def record_request(service: str, method: str, route: str, status: int, duration_s: float) -> None:
    status_label = str(status)
    HTTP_REQUESTS.labels(service=service, method=method, route=route, status=status_label).inc()
    HTTP_DURATION.labels(service=service, method=method, route=route).observe(duration_s)

    labels = {"method": method, "route": route, "status": status_label}
    _schedule_metric_publish(service, "http_requests_total", 1.0, "counter", labels)
    _schedule_metric_publish(
        service, "http_request_duration_seconds", duration_s, "histogram", labels,
    )
