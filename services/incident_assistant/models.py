from typing import Any, Literal

from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str
    time_window_minutes: int = 15


class EvidenceItem(BaseModel):
    type: Literal["anomaly", "log", "request_event", "span_event", "runbook"]
    id: str
    service_name: str = ""
    message: str = ""
    timestamp: str = ""
    trace_id: str = ""
    latency_ms: float | None = None
    title: str = ""


class AskResponse(BaseModel):
    question: str
    time_window_minutes: int
    suspected_root_cause: str
    affected_services: list[str] = Field(default_factory=list)
    severity: str = "medium"
    confidence: float = 0.0
    summary: str = ""
    evidence: list[EvidenceItem] = Field(default_factory=list)
    recommended_actions: list[str] = Field(default_factory=list)
    # Failure type predicted by the DistilBERT classifier (or keyword fallback).
    failure_type: str = ""
    failure_type_confidence: float = 0.0
    # "claude" when the Claude API produced a citation-validated answer,
    # "deterministic" when the rule-based reasoner answered (default, fallback,
    # or the LLM answer was rejected for missing citations).
    answer_source: str = "deterministic"


class RetrievedContext(BaseModel):
    anomalies: list[dict[str, Any]] = Field(default_factory=list)
    error_logs: list[dict[str, Any]] = Field(default_factory=list)
    slow_requests: list[dict[str, Any]] = Field(default_factory=list)
    slow_spans: list[dict[str, Any]] = Field(default_factory=list)
    runbooks: list[dict[str, Any]] = Field(default_factory=list)
