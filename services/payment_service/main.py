"""Payment service FastAPI application."""

from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from prometheus_fastapi_instrumentator import Instrumentator

from obs_platform.telemetry.context import get_trace_id
from obs_platform.telemetry.kafka_publisher import close_producer
from obs_platform.telemetry.logging import get_logger, setup_logging
from obs_platform.telemetry.metrics import PAYMENT_FAILURE, PAYMENT_SUCCESS, inc_counter
from obs_platform.telemetry.middleware import ObservabilityMiddleware, emit_business_log
from obs_platform.telemetry.tracing import setup_tracing
from obs_platform.utils.ids import new_id
from obs_platform.utils.time import utc_now
from services.payment_service.config import PaymentSettings
from services.payment_service.failure_modes import failure_state
from services.payment_service.models import (
    FailureModeRequest,
    FailureModeResponse,
    PaymentRequest,
    PaymentResponse,
)

settings = PaymentSettings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging(settings.service_name)
    setup_tracing(settings.service_name)
    yield
    await close_producer()


app = FastAPI(title="Payment Service", lifespan=lifespan)
app.add_middleware(ObservabilityMiddleware, service_name=settings.service_name)
Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)
FastAPIInstrumentor.instrument_app(app)

logger = get_logger(settings.service_name)


@app.get("/health")
async def health():
    return {"status": "healthy", "service": settings.service_name}


@app.post("/payments", response_model=PaymentResponse)
async def create_payment(req: PaymentRequest):
    payment_id = new_id("pay_")
    trace_id = get_trace_id()

    await emit_business_log(
        settings.service_name,
        "payment.started",
        "Payment processing started",
        order_id=req.order_id,
        user_id=req.user_id,
        payment_id=payment_id,
        trace_id=trace_id,
    )

    success, failure_reason, sleep_ms = failure_state.process()

    if success:
        inc_counter(PAYMENT_SUCCESS, settings.service_name, "payment_success_total")
        await emit_business_log(
            settings.service_name,
            "payment.succeeded",
            "Payment succeeded",
            order_id=req.order_id,
            user_id=req.user_id,
            payment_id=payment_id,
            latency_ms=sleep_ms,
            trace_id=trace_id,
        )
        return PaymentResponse(
            payment_id=payment_id,
            order_id=req.order_id,
            status="succeeded",
            trace_id=trace_id,
            processed_at=utc_now(),
        )

    inc_counter(PAYMENT_FAILURE, settings.service_name, "payment_failure_total")
    event_name = "payment.provider_timeout" if failure_reason == "provider_timeout" else "payment.failed"
    await emit_business_log(
        settings.service_name,
        event_name,
        f"Payment failed: {failure_reason}",
        level="error",
        order_id=req.order_id,
        user_id=req.user_id,
        payment_id=payment_id,
        latency_ms=sleep_ms,
        trace_id=trace_id,
    )
    return PaymentResponse(
        payment_id=payment_id,
        order_id=req.order_id,
        status="failed",
        trace_id=trace_id,
        failure_reason=failure_reason,
    )


@app.post("/admin/failure-mode", response_model=FailureModeResponse)
async def set_failure_mode(req: FailureModeRequest):
    failure_state.set_mode(req.mode, req.latency_ms, req.error_rate)
    await emit_business_log(
        settings.service_name,
        "payment.failure_mode_changed",
        f"Failure mode set to {req.mode}",
        mode=req.mode,
        latency_ms=req.latency_ms,
        error_rate=req.error_rate,
    )
    state = failure_state.get_state()
    return FailureModeResponse(**state)


@app.get("/admin/failure-mode", response_model=FailureModeResponse)
async def get_failure_mode():
    return FailureModeResponse(**failure_state.get_state())


def run():
    import uvicorn

    uvicorn.run(
        "services.payment_service.main:app",
        host="0.0.0.0",
        port=settings.listen_port,
        reload=False,
    )


if __name__ == "__main__":
    run()
