# Operations Demo Script

Use this script when presenting to interviewers (15-20 minutes).

## Setup (before meeting)

```bash
make setup && make infra-up-lite && make load-runbooks
make dev   # separate terminal
make traffic
```

## Demo Flow

### 1. Architecture Overview (2 min)

Explain: 3 microservices, Redpanda telemetry pipeline, ClickHouse analytics, anomaly detector, evidence-backed assistant.

### 2. Healthy State (3 min)

- Open Streamlit http://localhost:8501 — show service health
- Open Grafana http://localhost:3000 — show request rate, low error rate
- Run `make traffic` — point out successes in terminal output

### 3. Inject Incident (3 min)

```bash
make inject-latency
make traffic
```

- Grafana: p95 latency spike on payment-service
- Streamlit → Recent Logs: payment timeout events
- Wait ~20s for anomaly detector cycle

### 4. AI Assistant (5 min)

```bash
make ask QUESTION="Why is checkout slow?"
```

Highlight:
- Suspected root cause: payment-service latency
- Confidence score
- Evidence list with real IDs (anomaly, log, request_event, runbook)
- Recommended actions

Or use Streamlit "Ask Assistant" tab for visual display.

### 5. Recovery (2 min)

```bash
make reset-failure
make traffic
```

Show metrics returning to normal in Grafana.

### 6. Code Walkthrough (5 min, if time)

- `obs_platform/telemetry/middleware.py` — observability middleware
- `workers/anomaly_detector/detector.py` — detection rules
- `services/incident_assistant/reasoning.py` — evidence-backed reasoning

## Key Talking Points

- "The assistant never fabricates evidence — it cites ClickHouse record IDs"
- "Anomaly detection uses rolling baselines, not black-box ML"
- "Designed for Apple Silicon with lite/full infrastructure modes"
- "Failure injection demonstrates production debugging workflow"

## Questions to Expect

**Q: How do traces propagate?**
A: OpenTelemetry + traceparent headers on httpx calls; middleware publishes span events to Kafka.

**Q: Why ClickHouse?**
A: Fast time-range aggregations for p95 latency, error rates, and log search at scale.

**Q: How would you deploy this?**
A: Containerize services, Kubernetes, external managed Kafka/ClickHouse, Alertmanager for paging.
