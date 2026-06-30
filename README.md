# AI-Native Observability + Incident Debugging Platform

A production-style observability platform for distributed FastAPI microservices. Simulates an e-commerce order-processing backend with full telemetry pipeline, anomaly detection, Grafana dashboards, and an evidence-backed AI incident assistant.

**Optimized for Apple Silicon Mac (M-series)** — local Python services + Docker Compose infrastructure.

## Why This Project Is Resume-Worthy

- End-to-end distributed systems: 3 FastAPI microservices with trace propagation
- Event streaming: Redpanda (Kafka-compatible) telemetry pipeline
- Analytical storage: ClickHouse for logs, requests, spans, anomalies
- Observability stack: OpenTelemetry, Prometheus, Grafana
- Vector search: Qdrant runbooks with local embeddings (no API keys)
- Anomaly detection: rolling baseline detectors with explainable thresholds
- AI incident assistant: retrieval-first reasoning with evidence citations
- Failure injection + traffic generation for realistic incident demos

## Architecture

```mermaid
flowchart LR
    Traffic[Traffic Generator] --> Order[order-service]
    Order --> Payment[payment-service]
    Order --> Notify[notification-service]
    Order & Payment & Notify --> Kafka[Redpanda]
    Kafka --> Ingestor[telemetry-ingestor]
    Ingestor --> CH[ClickHouse]
    Detector[anomaly-detector] --> CH
    Assistant[incident-assistant] --> CH
    Assistant --> Qdrant[Qdrant]
    Services --> Prom[Prometheus] --> Grafana[Grafana]
```

## Tech Stack

| Component | Technology | Why |
|-----------|-----------|-----|
| Services | FastAPI + Uvicorn | Async HTTP, OpenAPI, production patterns |
| Telemetry | OpenTelemetry + structlog | Traces, structured JSON logs |
| Metrics | Prometheus + Grafana | Industry-standard monitoring |
| Streaming | Redpanda | ARM64-native Kafka-compatible broker |
| Analytics | ClickHouse | Fast OLAP for telemetry at scale |
| Vector DB | Qdrant | Local runbook retrieval |
| Assistant | Deterministic rules + optional LLM | Evidence-backed, no hallucination |
| UI | Streamlit | Interactive demo dashboard |

## Apple Silicon / Mac Setup

See [docs/MAC_SETUP.md](docs/MAC_SETUP.md) for detailed instructions.

- **No global `platform: linux/amd64`** — all images are multi-arch ARM64
- **Lite mode** (`make infra-up-lite`) for 8GB RAM Macs
- **Full mode** (`make infra-up`) for 16GB+ with Jaeger + Redpanda Console
- Prometheus scrapes local services via `host.docker.internal`

## Quick Start

```bash
# 1. Setup
make setup
source .venv/bin/activate

# 2. Infrastructure (lite for 8GB Mac)
make infra-up-lite   # or: make infra-up

# 3. Load runbooks
make load-runbooks

# 4. Start services (new terminal)
make dev

# 5. Demo workflow
make traffic
make inject-latency
make traffic
make ask QUESTION="Why is checkout slow?"
make reset-failure
make smoke-test
make test
```

### Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
copy .env.example .env
docker compose -f docker-compose.lite.yml up -d
python scripts/load_runbooks.py
python scripts/run_dev.py
```

## Commands

| Command | Description |
|---------|-------------|
| `make setup` | Create venv, install deps, copy .env |
| `make infra-up` | Full Docker infrastructure |
| `make infra-up-lite` | Essential infrastructure only |
| `make infra-down` | Stop infrastructure |
| `make load-runbooks` | Load runbooks into Qdrant |
| `make dev` | Start all Python services |
| `make traffic` | Generate order traffic |
| `make inject-latency` | Inject payment latency |
| `make inject-errors` | Inject payment errors |
| `make reset-failure` | Reset to normal mode |
| `make ask QUESTION="..."` | Ask incident assistant |
| `make test` | Run pytest |
| `make smoke-test` | End-to-end smoke test |
| `make export-telemetry` | Export ClickHouse data for Colab |

## Demo Walkthrough

1. Start infrastructure and services (see Quick Start)
2. Open Streamlit: http://localhost:8501
3. Run `make traffic` — observe healthy checkout
4. Open Grafana: http://localhost:3000 (admin/admin) — check request rates
5. Run `make inject-latency` then `make traffic` again
6. Watch Grafana p95 latency spike on payment-service
7. Run `make ask QUESTION="Why is checkout slow?"`
8. Assistant returns payment-service latency root cause with evidence
9. Run `make reset-failure`

## API Endpoints

### order-service (:8001)
- `GET /health`, `POST /orders`, `GET /orders/{id}`, `GET /metrics`

### payment-service (:8002)
- `GET /health`, `POST /payments`, `POST /admin/failure-mode`, `GET /admin/failure-mode`, `GET /metrics`

### notification-service (:8003)
- `GET /health`, `POST /notifications`, `GET /metrics`

### incident-assistant-api (:8004)
- `GET /health`, `POST /ask`, `GET /incidents/recent`, `GET /logs/recent`, `GET /traces/{id}`, `GET /metrics`

## Failure Injection

Payment service supports demo failure modes via admin endpoint (local only):

- `normal` — low latency, high success
- `latency` — 2000ms delay, triggers timeouts
- `errors` — 75% failure rate
- `intermittent` — mixed latency + errors

## Observability

- **Logs** — structured JSON with trace_id, request_id, event_name
- **Metrics** — Prometheus counters/histograms per service
- **Traces** — OpenTelemetry + span events in ClickHouse
- **Anomalies** — rolling baseline detectors every 20s
- **Assistant** — retrieves evidence, never fabricates IDs

## Grafana

1. Open http://localhost:3000 (admin/admin)
2. Dashboard: **Observability Overview**
3. During demo, watch: request rate, error rate, p95 latency, payment/order failures

## ClickHouse Queries

```sql
-- Recent errors
SELECT timestamp, service_name, event_name, message, trace_id
FROM logs WHERE level = 'error' ORDER BY timestamp DESC LIMIT 20;

-- P95 by service
SELECT service_name, quantile(0.95)(latency_ms) AS p95
FROM request_events
WHERE timestamp >= now() - INTERVAL 15 MINUTE
GROUP BY service_name;

-- Recent anomalies
SELECT * FROM anomalies ORDER BY timestamp DESC LIMIT 10;
```

## Google Colab (Optional)

Colab is **not required**. See [docs/COLAB_EXPERIMENTS.md](docs/COLAB_EXPERIMENTS.md).

## Troubleshooting

| Issue | Fix |
|-------|-----|
| Kafka connection refused | Wait for Redpanda healthy: `docker ps` |
| ClickHouse empty | Ensure telemetry-ingestor is running in `make dev` |
| Prometheus no data | Services must be running; check `host.docker.internal` |
| Assistant low confidence | Generate traffic + inject failure, wait 20s for anomalies |
| OOM on 8GB Mac | Use `make infra-up-lite`, reduce traffic count |

## Screenshots

Capture during demo:
1. Grafana p95 latency spike after `make inject-latency`
2. Streamlit assistant response with evidence
3. ClickHouse anomaly records
4. Redpanda Console topic messages (full mode)

## Documentation

- [MAC_SETUP.md](docs/MAC_SETUP.md) — Apple Silicon setup
- [ARCHITECTURE.md](docs/ARCHITECTURE.md) — System design details
- [LEARNING_GUIDE.md](docs/LEARNING_GUIDE.md) — Concepts explained
- [OPERATIONS_DEMO.md](docs/OPERATIONS_DEMO.md) — Interviewer demo script
- [RESUME_BULLETS.md](docs/RESUME_BULLETS.md) — Resume bullets

## License

MIT — for portfolio and learning use.
