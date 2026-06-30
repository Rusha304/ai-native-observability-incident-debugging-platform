"""Downstream service HTTP clients with trace propagation."""

import httpx
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor

from obs_platform.telemetry.context import get_trace_id
from obs_platform.config import get_settings

HTTPXClientInstrumentor().instrument()


def _trace_headers() -> dict[str, str]:
    trace_id = get_trace_id()
    headers = {}
    if trace_id:
        span_id = trace_id[:16]
        headers["traceparent"] = f"00-{trace_id}-{span_id}-01"
        headers["x-trace-id"] = trace_id
    return headers


async def call_payment(order_id: str, user_id: str, amount: float, currency: str, timeout: float):
    settings = get_settings()
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(
            f"{settings.payment_service_url}/payments",
            json={"order_id": order_id, "user_id": user_id, "amount": amount, "currency": currency},
            headers=_trace_headers(),
        )
        return resp.json(), resp.status_code


async def call_notification(order_id: str, user_id: str, timeout: float):
    settings = get_settings()
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(
            f"{settings.notification_service_url}/notifications",
            json={
                "order_id": order_id,
                "user_id": user_id,
                "channel": "email",
                "message": f"Order {order_id} confirmed",
            },
            headers=_trace_headers(),
        )
        return resp.json(), resp.status_code
