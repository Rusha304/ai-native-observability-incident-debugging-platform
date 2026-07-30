"""Order service FastAPI application."""

from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, HTTPException
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from prometheus_fastapi_instrumentator import Instrumentator

from obs_platform.telemetry.context import get_trace_id
from obs_platform.telemetry.kafka_publisher import close_producer
from obs_platform.telemetry.logging import get_logger, setup_logging
from obs_platform.telemetry.metrics import ORDER_FAILURE, ORDER_SUCCESS, inc_counter
from obs_platform.telemetry.middleware import ObservabilityMiddleware, emit_business_log
from obs_platform.telemetry.tracing import setup_tracing
from obs_platform.utils.ids import new_id
from obs_platform.utils.time import utc_now
from services.order_service.client import (
    PaymentCallError,
    PaymentCallTimeout,
    call_notification,
    call_payment,
    close_payment_channel,
)
from services.order_service.config import OrderSettings
from services.order_service.models import CreateOrderRequest, OrderResponse

settings = OrderSettings()
_orders: dict[str, OrderResponse] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging(settings.service_name)
    setup_tracing(settings.service_name)
    yield
    await close_payment_channel()
    await close_producer()


app = FastAPI(title="Order Service", lifespan=lifespan)
app.add_middleware(ObservabilityMiddleware, service_name=settings.service_name)
Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)
FastAPIInstrumentor.instrument_app(app)

logger = get_logger(settings.service_name)


@app.get("/health")
async def health():
    return {"status": "healthy", "service": settings.service_name}


@app.post("/orders", response_model=OrderResponse)
async def create_order(req: CreateOrderRequest):
    order_id = new_id("ord_")
    trace_id = get_trace_id()
    timeout = settings.downstream_http_timeout_seconds

    await emit_business_log(
        settings.service_name,
        "order.created",
        "Order created",
        order_id=order_id,
        user_id=req.user_id,
        trace_id=trace_id,
    )

    await emit_business_log(
        settings.service_name,
        "order.payment_requested",
        "Payment requested",
        order_id=order_id,
        user_id=req.user_id,
        trace_id=trace_id,
    )

    try:
        payment_data, status_code = await call_payment(
            order_id, req.user_id, req.amount, req.currency, timeout
        )
    except PaymentCallTimeout:
        inc_counter(ORDER_FAILURE, settings.service_name, "order_failure_total")
        await emit_business_log(
            settings.service_name,
            "order.payment_failed",
            "Payment request timed out",
            level="error",
            order_id=order_id,
            user_id=req.user_id,
            trace_id=trace_id,
        )
        resp = OrderResponse(
            order_id=order_id,
            status="failed",
            trace_id=trace_id,
            failure_reason="payment_timeout",
            created_at=utc_now(),
        )
        _orders[order_id] = resp
        return resp
    except PaymentCallError as exc:
        inc_counter(ORDER_FAILURE, settings.service_name, "order_failure_total")
        await emit_business_log(
            settings.service_name,
            "order.payment_failed",
            f"Payment request failed: {exc}",
            level="error",
            order_id=order_id,
            user_id=req.user_id,
            trace_id=trace_id,
        )
        resp = OrderResponse(
            order_id=order_id,
            status="failed",
            trace_id=trace_id,
            failure_reason="payment_unreachable",
            created_at=utc_now(),
        )
        _orders[order_id] = resp
        return resp

    if payment_data.get("status") != "succeeded":
        inc_counter(ORDER_FAILURE, settings.service_name, "order_failure_total")
        await emit_business_log(
            settings.service_name,
            "order.payment_failed",
            f"Payment failed: {payment_data.get('failure_reason', 'unknown')}",
            level="error",
            order_id=order_id,
            user_id=req.user_id,
            payment_id=payment_data.get("payment_id", ""),
            trace_id=trace_id,
        )
        resp = OrderResponse(
            order_id=order_id,
            status="failed",
            payment_id=payment_data.get("payment_id"),
            trace_id=trace_id,
            failure_reason=payment_data.get("failure_reason", "payment_failed"),
            created_at=utc_now(),
        )
        _orders[order_id] = resp
        return resp

    payment_id = payment_data["payment_id"]
    inc_counter(ORDER_SUCCESS, settings.service_name, "order_success_total")
    await emit_business_log(
        settings.service_name,
        "order.payment_succeeded",
        "Payment succeeded",
        order_id=order_id,
        user_id=req.user_id,
        payment_id=payment_id,
        trace_id=trace_id,
    )

    await emit_business_log(
        settings.service_name,
        "order.notification_requested",
        "Notification requested",
        order_id=order_id,
        user_id=req.user_id,
        payment_id=payment_id,
        trace_id=trace_id,
    )

    try:
        notif_data, _ = await call_notification(order_id, req.user_id, timeout)
        if notif_data.get("status") == "sent":
            await emit_business_log(
                settings.service_name,
                "order.notification_succeeded",
                "Notification sent",
                order_id=order_id,
                user_id=req.user_id,
                payment_id=payment_id,
                trace_id=trace_id,
            )
        else:
            await emit_business_log(
                settings.service_name,
                "order.notification_failed",
                "Notification failed",
                level="warning",
                order_id=order_id,
                user_id=req.user_id,
                payment_id=payment_id,
                trace_id=trace_id,
            )
    except httpx.HTTPError:
        await emit_business_log(
            settings.service_name,
            "order.notification_failed",
            "Notification request failed",
            level="warning",
            order_id=order_id,
            user_id=req.user_id,
            payment_id=payment_id,
            trace_id=trace_id,
        )

    resp = OrderResponse(
        order_id=order_id,
        status="paid",
        payment_id=payment_id,
        trace_id=trace_id,
        created_at=utc_now(),
    )
    _orders[order_id] = resp
    return resp


@app.get("/orders/{order_id}", response_model=OrderResponse)
async def get_order(order_id: str):
    if order_id not in _orders:
        raise HTTPException(status_code=404, detail="Order not found")
    return _orders[order_id]


def run():
    import uvicorn

    uvicorn.run(
        "services.order_service.main:app",
        host="0.0.0.0",
        port=settings.order_service_port,
        reload=False,
    )


if __name__ == "__main__":
    run()
