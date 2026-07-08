"""Tests for the Claude answer citation guard and evidence formatting."""

from services.incident_assistant.llm import extract_citations, format_evidence, validate_citations
from services.incident_assistant.models import EvidenceItem


def _payload(root_cause: str, actions: list[str] | None = None) -> dict:
    return {
        "root_cause": root_cause,
        "summary": "",
        "affected_services": ["payment-service"],
        "severity": "high",
        "confidence": 0.8,
        "recommended_actions": actions or [],
    }


def test_extract_citations():
    assert extract_citations("latency spike [E1] confirmed by logs [E3].") == {1, 3}
    assert extract_citations("no citations here") == set()


def test_uncited_answer_is_rejected():
    payload = _payload("Payment provider is timing out, causing checkout failures.")
    assert validate_citations(payload, evidence_count=5) is False


def test_cited_answer_is_accepted():
    payload = _payload(
        "Payment provider timeouts [E1] are causing order failures [E2].",
        actions=["Review the payment provider timeout runbook [E4]."],
    )
    assert validate_citations(payload, evidence_count=5) is True


def test_citation_out_of_range_is_rejected():
    payload = _payload("Root cause per [E9].")
    assert validate_citations(payload, evidence_count=3) is False


def test_citations_in_actions_count():
    payload = _payload("Provider degraded.", actions=["Check provider status [E2]."])
    assert validate_citations(payload, evidence_count=3) is True


def test_format_evidence_numbers_items():
    evidence = [
        EvidenceItem(type="anomaly", id="a1", service_name="payment-service", message="p95 spike"),
        EvidenceItem(type="runbook", id="r1", title="Payment Provider Timeout", message="steps"),
    ]
    formatted = format_evidence(evidence)
    assert "[E1]" in formatted and "[E2]" in formatted
    assert "payment-service" in formatted
