"""Notification service FastAPI application."""

import asyncio
import random
from contextlib import asynccontextmanager

from fastapi import FastAPI
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from prometheus_fastapi_instrumentator import Instrumentator

from obs_platform.telemetry.context import get_trace_id
from obs_platform.telemetry.kafka_publisher import close_producer
from obs_platform.telemetry.logging import get_logger, setup_logging
from obs_platform.telemetry.metrics import NOTIFICATION_FAILURE, NOTIFICATION_SUCCESS, inc_counter
from obs_platform.telemetry.middleware import ObservabilityMiddleware, emit_business_log
from obs_platform.telemetry.tracing import setup_tracing
from obs_platform.utils.ids import new_id
from obs_platform.utils.time import utc_now
from services.notification_service.config import NotificationSettings
from services.notification_service.models import NotificationRequest, NotificationResponse

settings = NotificationSettings()
_rng = random.Random(7)


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging(settings.service_name)
    setup_tracing(settings.service_name)
    yield
    await close_producer()


app = FastAPI(title="Notification Service", lifespan=lifespan)
app.add_middleware(ObservabilityMiddleware, service_name=settings.service_name)
Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)
FastAPIInstrumentor.instrument_app(app)

logger = get_logger(settings.service_name)


@app.get("/health")
async def health():
    return {"status": "healthy", "service": settings.service_name}


@app.post("/notifications", response_model=NotificationResponse)
async def send_notification(req: NotificationRequest):
    notification_id = new_id("notif_")
    trace_id = get_trace_id()

    await emit_business_log(
        settings.service_name,
        "notification.started",
        "Notification send started",
        order_id=req.order_id,
        user_id=req.user_id,
        trace_id=trace_id,
    )

    delay_ms = _rng.uniform(30, 100)
    await asyncio.sleep(delay_ms / 1000)

    if _rng.random() < 0.02:
        inc_counter(NOTIFICATION_FAILURE, settings.service_name, "notification_failure_total")
        await emit_business_log(
            settings.service_name,
            "notification.failed",
            "Notification delivery failed",
            level="error",
            order_id=req.order_id,
            user_id=req.user_id,
            trace_id=trace_id,
        )
        return NotificationResponse(
            notification_id=notification_id,
            order_id=req.order_id,
            status="failed",
            trace_id=trace_id,
            failure_reason="delivery_failed",
        )

    inc_counter(NOTIFICATION_SUCCESS, settings.service_name, "notification_success_total")
    await emit_business_log(
        settings.service_name,
        "notification.sent",
        "Notification sent",
        order_id=req.order_id,
        user_id=req.user_id,
        latency_ms=delay_ms,
        trace_id=trace_id,
    )
    return NotificationResponse(
        notification_id=notification_id,
        order_id=req.order_id,
        status="sent",
        trace_id=trace_id,
        sent_at=utc_now(),
    )


def run():
    import uvicorn

    uvicorn.run(
        "services.notification_service.main:app",
        host="0.0.0.0",
        port=settings.notification_service_port,
        reload=False,
    )


if __name__ == "__main__":
    run()
