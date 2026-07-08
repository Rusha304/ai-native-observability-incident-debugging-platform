"""Claude-backed root-cause suggestions with mandatory evidence citations.

The retrieved evidence (anomalies, Qdrant-matched error logs, slow requests,
runbook excerpts) is numbered [E1]..[En] and passed to the Claude API. The
model must ground every claim in those items; an answer that cites no
evidence — or cites ids that don't exist — is rejected and the caller falls
back to the deterministic reasoner. This keeps the assistant from producing
confident, unverifiable root causes.
"""

import json
import logging
import re
from typing import Any

from obs_platform.config import get_settings
from services.incident_assistant.models import EvidenceItem

logger = logging.getLogger(__name__)

CITATION_RE = re.compile(r"\[E(\d+)\]")

SYSTEM_PROMPT = """You are an SRE incident assistant for a microservices platform \
(order-service, payment-service, notification-service, telemetry pipeline on \
Redpanda + ClickHouse).

You will receive an operator question, a classifier-predicted failure type, and a \
numbered list of evidence items [E1]..[En] retrieved from telemetry and runbooks.

Rules:
- Base every claim on the evidence items and cite them inline like [E2]. A claim \
without a citation will cause your whole answer to be discarded.
- If the evidence does not support a confident root cause, say so and lower your \
confidence — do not invent details.
- Recommended actions should come from the runbook evidence where possible, cited.

Respond with a single JSON object, no markdown fences, with keys:
  "root_cause": string with inline [En] citations,
  "summary": string with inline [En] citations,
  "affected_services": list of service names,
  "severity": one of "low" | "medium" | "high",
  "confidence": number between 0 and 1,
  "recommended_actions": list of strings (cite [En] where applicable)."""


def format_evidence(evidence: list[EvidenceItem]) -> str:
    lines = []
    for idx, item in enumerate(evidence, start=1):
        desc = item.message or item.title
        line = f"[E{idx}] ({item.type}) service={item.service_name or 'n/a'} {desc}"
        if item.timestamp:
            line += f" at {item.timestamp}"
        if item.trace_id:
            line += f" trace={item.trace_id}"
        lines.append(line)
    return "\n".join(lines)


def extract_citations(text: str) -> set[int]:
    return {int(m) for m in CITATION_RE.findall(text)}


def validate_citations(payload: dict[str, Any], evidence_count: int) -> bool:
    """An answer must cite at least one evidence item, and only real ones."""
    cited: set[int] = set()
    for field in ("root_cause", "summary"):
        cited |= extract_citations(str(payload.get(field, "")))
    for action in payload.get("recommended_actions", []):
        cited |= extract_citations(str(action))
    if not cited:
        return False
    return all(1 <= idx <= evidence_count for idx in cited)


def _parse_response(text: str) -> dict[str, Any] | None:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        logger.warning("Claude response was not valid JSON")
        return None
    return payload if isinstance(payload, dict) else None


def suggest_root_cause(
    question: str,
    failure_type: str,
    failure_type_confidence: float,
    evidence: list[EvidenceItem],
) -> dict[str, Any] | None:
    """Ask Claude for a root-cause suggestion grounded in the evidence.

    Returns None when Claude is not configured, the call fails, or the answer
    is rejected by the citation guard — callers fall back to the deterministic
    reasoner in all three cases.
    """
    settings = get_settings()
    if settings.llm_provider != "claude" or not settings.anthropic_api_key:
        return None
    if not evidence:
        return None

    try:
        import anthropic

        client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
        response = client.messages.create(
            model=settings.claude_model,
            max_tokens=1024,
            system=SYSTEM_PROMPT,
            messages=[{
                "role": "user",
                "content": (
                    f"Question: {question}\n"
                    f"Predicted failure type: {failure_type} "
                    f"(classifier confidence {failure_type_confidence:.2f})\n\n"
                    f"Evidence:\n{format_evidence(evidence)}"
                ),
            }],
        )
    except Exception as exc:
        logger.warning("Claude call failed, falling back to deterministic reasoner: %s", exc)
        return None

    text = next((block.text for block in response.content if block.type == "text"), "")
    payload = _parse_response(text)
    if payload is None:
        return None

    if not validate_citations(payload, evidence_count=len(evidence)):
        logger.warning("rejected Claude answer: no valid evidence citations")
        return None

    return payload
