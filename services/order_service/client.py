"""Downstream service clients with trace propagation.

Payment calls default to gRPC against the Go payment service; the original
HTTP path is kept behind PAYMENT_TRANSPORT=http for benchmarking and as a
fallback when only the Python payment service is running.
"""

import grpc
import httpx
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor

from obs_platform.config import get_settings
from obs_platform.telemetry.context import get_request_id, get_trace_id
from services.order_service.paymentpb import payment_pb2, payment_pb2_grpc

HTTPXClientInstrumentor().instrument()


class PaymentCallTimeout(Exception):
    """Payment call exceeded its deadline."""


class PaymentCallError(Exception):
    """Payment service was unreachable or returned a transport-level error."""


_grpc_channel: grpc.aio.Channel | None = None
_grpc_stub: payment_pb2_grpc.PaymentServiceStub | None = None

_PAYMENT_STATUS = {
    payment_pb2.PAYMENT_STATUS_SUCCEEDED: "succeeded",
    payment_pb2.PAYMENT_STATUS_FAILED: "failed",
}


def _trace_headers() -> dict[str, str]:
    trace_id = get_trace_id()
    headers = {}
    if trace_id:
        span_id = trace_id[:16]
        headers["traceparent"] = f"00-{trace_id}-{span_id}-01"
        headers["x-trace-id"] = trace_id
    return headers


def _payment_stub() -> payment_pb2_grpc.PaymentServiceStub:
    # A single shared channel: gRPC multiplexes calls over one HTTP/2
    # connection, which is a large part of the latency win over
    # per-request HTTP clients.
    global _grpc_channel, _grpc_stub
    if _grpc_stub is None:
        settings = get_settings()
        _grpc_channel = grpc.aio.insecure_channel(settings.payment_grpc_target)
        _grpc_stub = payment_pb2_grpc.PaymentServiceStub(_grpc_channel)
    return _grpc_stub


async def close_payment_channel() -> None:
    global _grpc_channel, _grpc_stub
    if _grpc_channel is not None:
        await _grpc_channel.close()
        _grpc_channel = None
        _grpc_stub = None


async def call_payment(order_id: str, user_id: str, amount: float, currency: str, timeout: float):
    settings = get_settings()
    if settings.payment_transport == "grpc":
        return await _call_payment_grpc(order_id, user_id, amount, currency, timeout)
    return await _call_payment_http(order_id, user_id, amount, currency, timeout)


async def _call_payment_grpc(
    order_id: str, user_id: str, amount: float, currency: str, timeout: float
):
    stub = _payment_stub()
    trace_id = get_trace_id()
    request_id = get_request_id()
    metadata = []
    if trace_id:
        metadata.append(("x-trace-id", trace_id))
    if request_id:
        metadata.append(("x-request-id", request_id))

    request = payment_pb2.ProcessPaymentRequest(
        order_id=order_id,
        user_id=user_id,
        amount=amount,
        currency=currency,
        trace_id=trace_id or "",
    )
    try:
        resp = await stub.ProcessPayment(request, timeout=timeout, metadata=metadata)
    except grpc.aio.AioRpcError as exc:
        if exc.code() == grpc.StatusCode.DEADLINE_EXCEEDED:
            raise PaymentCallTimeout(exc.details() or "payment deadline exceeded") from exc
        raise PaymentCallError(exc.details() or f"payment gRPC error: {exc.code()}") from exc

    return {
        "payment_id": resp.payment_id,
        "order_id": resp.order_id,
        "status": _PAYMENT_STATUS.get(resp.status, "failed"),
        "failure_reason": resp.failure_reason,
        "trace_id": resp.trace_id,
    }, 200


async def _call_payment_http(
    order_id: str, user_id: str, amount: float, currency: str, timeout: float
):
    settings = get_settings()
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(
                f"{settings.payment_service_url}/payments",
                json={
                    "order_id": order_id,
                    "user_id": user_id,
                    "amount": amount,
                    "currency": currency,
                },
                headers=_trace_headers(),
            )
            return resp.json(), resp.status_code
    except httpx.TimeoutException as exc:
        raise PaymentCallTimeout(str(exc)) from exc
    except httpx.HTTPError as exc:
        raise PaymentCallError(str(exc)) from exc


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
