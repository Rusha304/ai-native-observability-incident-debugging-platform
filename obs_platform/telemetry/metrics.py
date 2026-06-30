"""Prometheus metrics helpers."""

from prometheus_client import Counter, Histogram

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


def record_request(service: str, method: str, route: str, status: int, duration_s: float) -> None:
    status_label = str(status)
    HTTP_REQUESTS.labels(service=service, method=method, route=route, status=status_label).inc()
    HTTP_DURATION.labels(service=service, method=method, route=route).observe(duration_s)
