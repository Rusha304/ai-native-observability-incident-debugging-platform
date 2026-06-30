"""FastAPI observability middleware."""

import time
from collections.abc import Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from obs_platform.telemetry.context import (
    get_request_id,
    get_span_id,
    get_trace_id,
    set_request_id,
    set_span_id,
    set_trace_id,
)
from obs_platform.telemetry.event_models import LogEvent, RequestEvent, SpanEvent
from obs_platform.telemetry.kafka_publisher import publish_log, publish_request, publish_span
from obs_platform.telemetry.logging import get_logger
from obs_platform.telemetry.metrics import record_request
from obs_platform.telemetry.tracing import get_current_trace_ids
from obs_platform.utils.ids import new_id
from obs_platform.utils.json import to_json


class ObservabilityMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, service_name: str):
        super().__init__(app)
        self.service_name = service_name
        self.logger = get_logger(service_name)

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        req_id = request.headers.get("x-request-id") or new_id("req_")
        set_request_id(req_id)

        trace_id, span_id = get_current_trace_ids()
        if not trace_id:
            if "traceparent" in request.headers:
                trace_id = request.headers.get("traceparent", "").split("-")[1]
            else:
                trace_id = new_id()
        if not span_id:
            span_id = new_id()[:16]
        set_trace_id(trace_id)
        set_span_id(span_id)

        start = time.perf_counter()
        status_code = 500
        response: Response | None = None
        try:
            response = await call_next(request)
            status_code = response.status_code
            return response
        except Exception as exc:
            self.logger.error("request_failed", error=str(exc), route=request.url.path)
            raise
        finally:
            latency_ms = (time.perf_counter() - start) * 1000
            route = request.url.path
            method = request.method
            record_request(self.service_name, method, route, status_code, latency_ms / 1000)

            log_event = LogEvent(
                service_name=self.service_name,
                level="error" if status_code >= 500 else "info",
                event_name="http.request",
                message=f"{method} {route} {status_code}",
                trace_id=get_trace_id(),
                span_id=get_span_id(),
                request_id=get_request_id(),
                route=route,
                method=method,
                status_code=status_code,
                latency_ms=latency_ms,
            )
            req_event = RequestEvent(
                service_name=self.service_name,
                route=route,
                method=method,
                status_code=status_code,
                latency_ms=latency_ms,
                trace_id=get_trace_id(),
                span_id=get_span_id(),
                request_id=get_request_id(),
                success=1 if status_code < 500 else 0,
                error_type="" if status_code < 500 else "http_error",
            )
            span_event = SpanEvent(
                trace_id=get_trace_id(),
                span_id=get_span_id(),
                service_name=self.service_name,
                operation_name=f"{method} {route}",
                duration_ms=latency_ms,
                status_code="ERROR" if status_code >= 500 else "OK",
            )
            self.logger.info(
                "http_request",
                route=route,
                method=method,
                status_code=status_code,
                latency_ms=round(latency_ms, 2),
            )
            await publish_log(log_event)
            await publish_request(req_event)
            await publish_span(span_event)

            if response is not None:
                response.headers["x-request-id"] = get_request_id()
                response.headers["x-trace-id"] = get_trace_id()


async def emit_business_log(
    service_name: str,
    event_name: str,
    message: str,
    level: str = "info",
    **kwargs,
) -> None:
    attrs = {k: v for k, v in kwargs.items() if k not in (
        "order_id", "payment_id", "user_id", "trace_id", "span_id", "request_id",
        "route", "method", "status_code", "latency_ms",
    )}
    event = LogEvent(
        service_name=service_name,
        level=level,
        event_name=event_name,
        message=message,
        trace_id=kwargs.get("trace_id", get_trace_id()),
        span_id=kwargs.get("span_id", get_span_id()),
        request_id=kwargs.get("request_id", get_request_id()),
        route=kwargs.get("route", ""),
        method=kwargs.get("method", ""),
        status_code=kwargs.get("status_code", 0),
        latency_ms=kwargs.get("latency_ms", 0.0),
        order_id=kwargs.get("order_id", ""),
        payment_id=kwargs.get("payment_id", ""),
        user_id=kwargs.get("user_id", ""),
        attributes_json=to_json(attrs) if attrs else "{}",
    )
    get_logger(service_name).info(event_name, message=message, **kwargs)
    await publish_log(event)
