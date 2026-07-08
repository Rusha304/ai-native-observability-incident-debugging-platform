"""Deterministic evidence-backed incident reasoning engine."""

from typing import Any

from services.incident_assistant.models import AskResponse, EvidenceItem, RetrievedContext


def _ts(val: Any) -> str:
    return str(val) if val is not None else ""


def _has_payment_latency_anomaly(anomalies: list[dict]) -> bool:
    return any(
        a.get("service_name") == "payment-service"
        and a.get("anomaly_type") in ("latency_spike", "slow_downstream")
        for a in anomalies
    )


def _has_payment_failure_anomaly(anomalies: list[dict]) -> bool:
    return any(
        a.get("service_name") == "payment-service"
        and a.get("anomaly_type") == "failure_rate_increase"
        for a in anomalies
    )


def _has_order_error_anomaly(anomalies: list[dict]) -> bool:
    return any(
        a.get("service_name") == "order-service"
        and a.get("anomaly_type") == "error_rate_increase"
        for a in anomalies
    )


def _payment_timeout_logs(logs: list[dict]) -> list[dict]:
    return [
        l for l in logs
        if l.get("service_name") == "payment-service"
        and ("timeout" in str(l.get("event_name", "")).lower()
             or "timeout" in str(l.get("message", "")).lower()
             or l.get("event_name") in ("payment.failed", "payment.provider_timeout"))
    ]


def _order_failure_logs(logs: list[dict]) -> list[dict]:
    return [l for l in logs if l.get("service_name") == "order-service" and "failed" in str(l.get("event_name", ""))]


def _notification_failures(logs: list[dict]) -> list[dict]:
    return [l for l in logs if l.get("service_name") == "notification-service" and "failed" in str(l.get("event_name", ""))]


def _slow_payment_requests(requests: list[dict]) -> list[dict]:
    return [r for r in requests if r.get("service_name") == "payment-service"]


def _build_evidence(ctx: dict[str, list[dict]]) -> list[EvidenceItem]:
    evidence: list[EvidenceItem] = []

    for a in ctx.get("anomalies", [])[:5]:
        evidence.append(EvidenceItem(
            type="anomaly",
            id=str(a.get("event_id", "")),
            service_name=str(a.get("service_name", "")),
            message=str(a.get("description", "")),
            timestamp=_ts(a.get("timestamp")),
        ))

    # Prefer the Qdrant-matched logs (relevant to the question) over the raw
    # recency-ordered ones; fall back when the index is unavailable.
    log_pool = ctx.get("relevant_logs") or ctx.get("error_logs", [])
    for log in log_pool[:5]:
        evidence.append(EvidenceItem(
            type="log",
            id=str(log.get("log_id") or log.get("id", "")),
            service_name=str(log.get("service_name", "")),
            message=str(log.get("message") or log.get("event_name", "")),
            timestamp=_ts(log.get("timestamp")),
            trace_id=str(log.get("trace_id", "")),
        ))

    for req in ctx.get("slow_requests", [])[:5]:
        evidence.append(EvidenceItem(
            type="request_event",
            id=str(req.get("id", "")),
            service_name=str(req.get("service_name", "")),
            message=f"{req.get('route', '')} latency {req.get('latency_ms', 0):.0f}ms",
            timestamp=_ts(req.get("timestamp")),
            trace_id=str(req.get("trace_id", "")),
            latency_ms=float(req.get("latency_ms", 0)),
        ))

    for rb in ctx.get("runbooks", [])[:2]:
        evidence.append(EvidenceItem(
            type="runbook",
            id=str(rb.get("id", "")),
            title=str(rb.get("title", rb.get("filename", ""))),
            message=str(rb.get("snippet", ""))[:200],
        ))

    return evidence


def _confidence(evidence_types: set[str], strength: int) -> float:
    count = len(evidence_types)
    if count >= 3 and strength >= 3:
        return min(0.95, 0.80 + 0.05 * strength)
    if count >= 2:
        return min(0.79, 0.60 + 0.05 * strength)
    if count >= 1:
        return min(0.59, 0.40 + 0.05 * strength)
    return 0.25


def reason(question: str, time_window_minutes: int, ctx: dict[str, list[dict]]) -> AskResponse:
    anomalies = ctx.get("anomalies", [])
    logs = ctx.get("error_logs", [])
    requests = ctx.get("slow_requests", [])
    runbooks = ctx.get("runbooks", [])

    payment_latency_anom = _has_payment_latency_anomaly(anomalies)
    payment_failure_anom = _has_payment_failure_anomaly(anomalies)
    order_error_anom = _has_order_error_anomaly(anomalies)
    payment_timeout_logs = _payment_timeout_logs(logs)
    order_fail_logs = _order_failure_logs(logs)
    notif_fails = _notification_failures(logs)
    slow_payment = _slow_payment_requests(requests)

    evidence = _build_evidence(ctx)
    q_lower = question.lower()

    # Rule 1: payment latency + order impact
    if payment_latency_anom or (slow_payment and ("slow" in q_lower or "checkout" in q_lower or "latency" in q_lower)):
        strength = sum([
            payment_latency_anom,
            len(slow_payment) > 0,
            len(order_fail_logs) > 0 or order_error_anom,
            len(payment_timeout_logs) > 0,
        ])
        types = {e.type for e in evidence}
        return AskResponse(
            question=question,
            time_window_minutes=time_window_minutes,
            suspected_root_cause=(
                "Payment-service is experiencing elevated latency and provider timeouts, "
                "causing checkout slowdowns and order failures."
            ),
            affected_services=["payment-service", "order-service"],
            severity="high",
            confidence=_confidence(types, strength),
            summary=(
                f"Found {len(slow_payment)} slow payment requests and "
                f"{len(payment_timeout_logs)} payment timeout/error logs in the last "
                f"{time_window_minutes} minutes."
            ),
            evidence=evidence,
            recommended_actions=[
                "Inspect payment-service provider timeout logs.",
                "Check whether payment latency started before order failures.",
                "Reduce retry pressure or enable fallback behavior.",
                "Review the Payment Provider Timeout runbook.",
            ],
        )

    # Rule 2: payment failures
    if payment_failure_anom or (len(payment_timeout_logs) >= 2 and ("fail" in q_lower or "order" in q_lower)):
        strength = sum([payment_failure_anom, len(payment_timeout_logs) >= 2, len(order_fail_logs) > 0])
        types = {e.type for e in evidence}
        return AskResponse(
            question=question,
            time_window_minutes=time_window_minutes,
            suspected_root_cause="Payment provider failures are causing order checkout failures.",
            affected_services=["payment-service", "order-service"],
            severity="high",
            confidence=_confidence(types, strength),
            summary=f"Detected {len(payment_timeout_logs)} payment failure logs and related anomalies.",
            evidence=evidence,
            recommended_actions=[
                "Check payment provider status and error rates.",
                "Review payment.failed and payment.provider_timeout events.",
                "Consider circuit breaker activation.",
            ],
        )

    # Rule 3: notification issues but orders paid
    if notif_fails and not order_fail_logs and "notification" in q_lower:
        return AskResponse(
            question=question,
            time_window_minutes=time_window_minutes,
            suspected_root_cause="Notification degradation detected; checkout path appears healthy.",
            affected_services=["notification-service"],
            severity="medium",
            confidence=_confidence({"log"}, 1),
            summary=f"Found {len(notif_fails)} notification failures without order failures.",
            evidence=evidence,
            recommended_actions=[
                "Check notification provider rate limits.",
                "Verify orders are completing payment successfully.",
                "Review notification service backlog runbook.",
            ],
        )

    # Rule 4: order errors but payment healthy
    if order_fail_logs and not payment_latency_anom and not payment_failure_anom:
        return AskResponse(
            question=question,
            time_window_minutes=time_window_minutes,
            suspected_root_cause="Order-service internal errors detected while payment-service appears healthy.",
            affected_services=["order-service"],
            severity="medium",
            confidence=_confidence({e.type for e in evidence}, 2),
            summary=f"Found {len(order_fail_logs)} order failure events without payment anomalies.",
            evidence=evidence,
            recommended_actions=[
                "Inspect order-service error logs and stack traces.",
                "Verify downstream client configuration.",
            ],
        )

    # Rule 5: errors but no anomalies
    if logs and not anomalies:
        return AskResponse(
            question=question,
            time_window_minutes=time_window_minutes,
            suspected_root_cause="Error logs present but anomaly evidence is insufficient for a confident root cause.",
            affected_services=list({str(l.get("service_name", "")) for l in logs[:5] if l.get("service_name")}),
            severity="medium",
            confidence=0.45,
            summary=f"Found {len(logs)} error-related logs but no matching anomaly records.",
            evidence=evidence,
            recommended_actions=[
                "Wait for anomaly detector cycle to complete.",
                "Review error logs manually for patterns.",
                "Generate more traffic to establish baselines.",
            ],
        )

    # Rule 6: insufficient evidence
    if not evidence:
        return AskResponse(
            question=question,
            time_window_minutes=time_window_minutes,
            suspected_root_cause="Insufficient evidence to determine root cause.",
            affected_services=[],
            severity="low",
            confidence=0.20,
            summary="No relevant logs, anomalies, or request events found in the time window.",
            evidence=[],
            recommended_actions=[
                "Ensure services are running and generating traffic.",
                "Verify telemetry-ingestor is writing to ClickHouse.",
                "Expand the time window or inject a known failure for demo.",
            ],
        )

    # Default: summarize available evidence
    services = list({str(a.get("service_name", "")) for a in anomalies if a.get("service_name")})
    return AskResponse(
        question=question,
        time_window_minutes=time_window_minutes,
        suspected_root_cause="Multiple signals detected; review evidence for correlated failures.",
        affected_services=services or ["unknown"],
        severity="medium",
        confidence=_confidence({e.type for e in evidence}, len(evidence)),
        summary=f"Retrieved {len(anomalies)} anomalies, {len(logs)} error logs, {len(requests)} slow requests.",
        evidence=evidence,
        recommended_actions=[
            "Review correlated trace IDs across evidence items.",
            "Check Grafana dashboards for service health.",
            f"Consult runbook: {runbooks[0].get('title', 'general_latency_debugging')}" if runbooks else "Consult general latency debugging runbook.",
        ],
    )
