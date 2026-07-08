"""Incident assistant FastAPI application."""

import json
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from prometheus_fastapi_instrumentator import Instrumentator

from obs_platform.storage.clickhouse import insert_rows
from obs_platform.telemetry.kafka_publisher import close_producer
from obs_platform.telemetry.logging import setup_logging
from obs_platform.telemetry.middleware import ObservabilityMiddleware
from obs_platform.telemetry.tracing import setup_tracing
from obs_platform.utils.ids import new_id
from services.incident_assistant.classifier import classify_incident, get_classifier
from services.incident_assistant.config import AssistantSettings
from services.incident_assistant.llm import suggest_root_cause
from services.incident_assistant.models import AskRequest, AskResponse
from services.incident_assistant.reasoning import reason
from services.incident_assistant.retriever import (
    get_recent_anomalies,
    get_recent_logs,
    get_trace,
    retrieve_context,
)

settings = AssistantSettings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging(settings.service_name)
    setup_tracing(settings.service_name)
    yield
    await close_producer()


app = FastAPI(title="Incident Assistant API", lifespan=lifespan)
app.add_middleware(ObservabilityMiddleware, service_name=settings.service_name)
Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)
FastAPIInstrumentor.instrument_app(app)


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "service": settings.service_name,
        "llm_provider": settings.llm_provider,
        "classifier_backend": get_classifier().backend,
    }


@app.get("/incidents/recent")
async def recent_incidents():
    return {"anomalies": get_recent_anomalies(20)}


@app.get("/logs/recent")
async def recent_logs():
    return {"logs": get_recent_logs(50)}


@app.get("/traces/{trace_id}")
async def trace_detail(trace_id: str):
    return get_trace(trace_id)


@app.post("/ask", response_model=AskResponse)
async def ask(req: AskRequest):
    ctx = retrieve_context(req.question, req.time_window_minutes)

    # 1. Tag the incident with a failure type (DistilBERT, keyword fallback).
    signal_text = " ".join(
        [req.question]
        + [str(a.get("description", "")) for a in ctx.get("anomalies", [])[:5]]
        + [
            f"{log.get('event_name', '')} {log.get('message', '')}"
            for log in (ctx.get("relevant_logs") or ctx.get("error_logs", []))[:5]
        ]
    )
    failure_type, ft_confidence = classify_incident(signal_text)

    # 2. Deterministic reasoner always runs — it builds the evidence list and
    #    is the answer of record if the LLM path is off or rejected.
    response = reason(req.question, req.time_window_minutes, ctx)
    response.failure_type = failure_type
    response.failure_type_confidence = ft_confidence

    # 3. Claude root-cause suggestion over the retrieved evidence. Answers
    #    that fail the citation guard come back as None and we keep the
    #    deterministic result.
    suggestion = suggest_root_cause(req.question, failure_type, ft_confidence, response.evidence)
    if suggestion is not None:
        response.suspected_root_cause = str(
            suggestion.get("root_cause", response.suspected_root_cause)
        )
        response.summary = str(suggestion.get("summary", response.summary))
        if suggestion.get("affected_services"):
            response.affected_services = [str(s) for s in suggestion["affected_services"]]
        if suggestion.get("severity") in ("low", "medium", "high"):
            response.severity = suggestion["severity"]
        try:
            raw_conf = float(suggestion.get("confidence", response.confidence))
            response.confidence = min(1.0, max(0.0, raw_conf))
        except (TypeError, ValueError):
            pass
        if suggestion.get("recommended_actions"):
            response.recommended_actions = [str(a) for a in suggestion["recommended_actions"]]
        response.answer_source = "claude"

    try:
        insert_rows("assistant_questions", [{
            "id": new_id("aq_"),
            "timestamp": datetime.utcnow(),
            "question": req.question,
            "answer_json": json.dumps(response.model_dump(), default=str),
        }])
    except Exception:
        pass

    return response


def run():
    import uvicorn

    uvicorn.run(
        "services.incident_assistant.main:app",
        host="0.0.0.0",
        port=settings.incident_assistant_port,
        reload=False,
    )


if __name__ == "__main__":
    run()
