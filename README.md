# AI-Native Observability + Incident Debugging Platform

A local-first observability and incident debugging platform for distributed FastAPI microservices.

The project simulates an order-processing system, captures telemetry from multiple services, stores logs and request events in ClickHouse, exposes metrics through Prometheus and Grafana, detects anomalies, and provides an evidence-backed incident assistant for debugging service failures.

Designed for Apple Silicon Mac development with local Python services and Docker Compose infrastructure.

---

## Overview

This project demonstrates a complete local observability pipeline:

```mermaid
flowchart LR
    Traffic[Traffic Generator] --> Order[order-service]
    Order --> Payment[payment-service]
    Order --> Notify[notification-service]

    Order --> Kafka[Redpanda]
    Payment --> Kafka
    Notify --> Kafka

    Kafka --> Ingestor[telemetry-ingestor]
    Ingestor --> CH[ClickHouse]

    Detector[anomaly-detector] --> CH
    Assistant[incident-assistant] --> CH
    Assistant --> Qdrant[Qdrant Runbooks]

    Order --> Prom[Prometheus]
    Payment --> Prom
    Notify --> Prom
    Prom --> Grafana[Grafana]

    Streamlit[Streamlit Dashboard] --> Assistant
    Streamlit --> CH
```

The platform includes:

* Distributed FastAPI services
* Structured JSON telemetry
* Kafka-compatible event streaming with Redpanda
* ClickHouse-backed log, request, span, and anomaly storage
* Prometheus metrics
* Grafana dashboards
* Qdrant-backed runbook retrieval
* Deterministic incident reasoning without required external API keys
* Failure injection for local incident simulation

---

## Services

| Service                  |   Port | Description                                                                        |
| ------------------------ | -----: | ---------------------------------------------------------------------------------- |
| `order-service`          | `8001` | Accepts order requests and coordinates payment and notification calls              |
| `payment-service`        | `8002` | Simulates payment processing and configurable failure modes                        |
| `notification-service`   | `8003` | Simulates downstream notification delivery                                         |
| `incident-assistant-api` | `8004` | Answers debugging questions using logs, anomalies, traces, and runbooks            |
| `streamlit-dashboard`    | `8501` | Local dashboard for demo controls, recent logs, anomalies, and assistant responses |

---

## Infrastructure

| Component        | Default Port | Purpose                                                           |
| ---------------- | -----------: | ----------------------------------------------------------------- |
| Redpanda         |       `9092` | Kafka-compatible telemetry broker                                 |
| ClickHouse       |       `8123` | Analytical storage for logs, request events, spans, and anomalies |
| Prometheus       |       `9090` | Metrics collection                                                |
| Grafana          |       `3000` | Metrics dashboard                                                 |
| Qdrant           |       `6333` | Vector store for runbooks                                         |
| Jaeger           |      `16686` | Optional trace visualization in full mode                         |
| Redpanda Console |       `8080` | Optional topic inspection in full mode                            |

---

## Tech Stack

| Layer               | Technology                                           |
| ------------------- | ---------------------------------------------------- |
| API services        | FastAPI, Uvicorn                                     |
| HTTP client         | httpx                                                |
| Configuration       | Pydantic Settings, python-dotenv                     |
| Logging             | structlog, JSON logs                                 |
| Metrics             | prometheus-client, prometheus-fastapi-instrumentator |
| Telemetry           | OpenTelemetry                                        |
| Streaming           | Redpanda, aiokafka                                   |
| Storage             | ClickHouse                                           |
| Dashboards          | Prometheus, Grafana                                  |
| Vector search       | Qdrant                                               |
| UI                  | Streamlit                                            |
| Testing             | pytest, pytest-asyncio                               |
| Local orchestration | Makefile, Docker Compose                             |

---

## Local Setup

### Requirements

* macOS with Apple Silicon recommended
* Python 3.12
* Docker Desktop
* Make
* Git

### Clone and install

```bash
git clone https://github.com/Rusha304/ai-native-observability-incident-debugging-platform.git
cd ai-native-observability-incident-debugging-platform

make setup
source .venv/bin/activate
```

Or manually:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -e ".[dev]"
cp -n .env.example .env
```

---

## Running the Project

### Start infrastructure

For most local development:

```bash
make infra-up-lite
```

For the full stack with optional tools:

```bash
make infra-up
```

### Load runbooks

```bash
make load-runbooks
```

### Start application services

In a new terminal:

```bash
source .venv/bin/activate
make dev
```

This starts:

* `order-service`
* `payment-service`
* `notification-service`
* `telemetry-ingestor`
* `anomaly-detector`
* `incident-assistant-api`
* `streamlit-dashboard`

---

## Demo Workflow

Generate normal traffic:

```bash
make traffic
```

Inject latency into the payment service:

```bash
make inject-latency
```

Generate more traffic:

```bash
make traffic
```

Ask the incident assistant what happened:

```bash
make ask QUESTION="Why is checkout slow?"
```

Reset the system:

```bash
make reset-failure
```

Run a smoke test:

```bash
make smoke-test
```

---

## Failure Injection

The `payment-service` supports configurable local failure modes.

| Mode           | Description                               |
| -------------- | ----------------------------------------- |
| `normal`       | Low latency, mostly successful payments   |
| `latency`      | Adds artificial delay to payment requests |
| `errors`       | Introduces a high payment failure rate    |
| `intermittent` | Mixes latency and errors                  |

Example commands:

```bash
make inject-latency
make inject-errors
make inject-intermittent
make reset-failure
```

The failure injection endpoints are intended for local development and demo use only.

---

## Incident Assistant

The incident assistant uses a retrieval-first workflow:

1. Read recent anomalies from ClickHouse
2. Retrieve relevant error logs
3. Retrieve slow request/span events
4. Retrieve matching runbooks from Qdrant
5. Produce a structured root-cause hypothesis with supporting evidence

Example:

```bash
make ask QUESTION="Why are orders failing?"
```

The assistant returns:

* suspected root cause
* affected services
* severity
* confidence score
* evidence records
* recommended debugging actions

The default assistant does not require an external LLM API key. Optional LLM providers can be configured through environment variables.

---

## Dashboards

### Streamlit

```text
http://localhost:8501
```

Use Streamlit to view:

* recent logs
* recent anomalies
* assistant responses
* demo controls

### Grafana

```text
http://localhost:3000
```

Default local credentials:

```text
admin / admin
```

The provisioned dashboard shows:

* request rate by service
* error rate by service
* p95 latency
* payment failures
* order failures
* service availability

### Prometheus

```text
http://localhost:9090
```

### ClickHouse

```text
http://localhost:8123
```

---

## Example ClickHouse Queries

Recent errors:

```sql
SELECT timestamp, service_name, event_name, message, trace_id
FROM logs
WHERE level = 'error'
ORDER BY timestamp DESC
LIMIT 20;
```

P95 latency by service:

```sql
SELECT
    service_name,
    quantile(0.95)(latency_ms) AS p95_latency_ms
FROM request_events
WHERE timestamp >= now() - INTERVAL 15 MINUTE
GROUP BY service_name
ORDER BY p95_latency_ms DESC;
```

Recent anomalies:

```sql
SELECT *
FROM anomalies
ORDER BY timestamp DESC
LIMIT 10;
```

---

## Testing

Run unit tests:

```bash
make test
```

Run linting:

```bash
make lint
```

Run end-to-end smoke test:

```bash
make smoke-test
```

---

## Project Structure

```text
.
├── configs/
│   ├── clickhouse/
│   ├── grafana/
│   └── prometheus.yml
├── docs/
├── obs_platform/
├── runbooks/
├── scripts/
├── services/
│   ├── incident_assistant/
│   ├── notification_service/
│   ├── order_service/
│   └── payment_service/
├── streamlit_app/
├── tests/
├── workers/
│   ├── anomaly_detector/
│   └── telemetry_ingestor/
├── docker-compose.yml
├── docker-compose.lite.yml
├── Makefile
├── pyproject.toml
└── README.md
```

---

## Documentation

Additional documentation is available in the `docs/` directory:

* [`MAC_SETUP.md`](docs/MAC_SETUP.md)
* [`ARCHITECTURE.md`](docs/ARCHITECTURE.md)
* [`LEARNING_GUIDE.md`](docs/LEARNING_GUIDE.md)
* [`SYSTEM_DESIGN.md`](docs/SYSTEM_DESIGN.md)
* [`OPERATIONS_DEMO.md`](docs/OPERATIONS_DEMO.md)
* [`PERFORMANCE_NOTES.md`](docs/PERFORMANCE_NOTES.md)
* [`COLAB_EXPERIMENTS.md`](docs/COLAB_EXPERIMENTS.md)

---

## Apple Silicon Notes

The default setup is optimized for Apple Silicon Macs.

* Python services run locally in a virtual environment.
* Infrastructure services run through Docker Compose.
* Lite mode is available for lower-memory machines.
* No GPU or cloud services are required.
* Docker images should use ARM64-compatible or multi-architecture builds.

Use lite mode on lower-memory machines:

```bash
make infra-up-lite
```

---

## Optional Colab Experiments

Google Colab is not required to run the platform.

It can optionally be used for:

* anomaly detection experiments
* latency distribution analysis
* exported telemetry analysis
* benchmark visualization

Export telemetry locally:

```bash
make export-telemetry
```

Then upload the exported files to Colab for analysis.

---

## Troubleshooting

| Issue                       | Possible Fix                                                        |
| --------------------------- | ------------------------------------------------------------------- |
| Redpanda connection refused | Wait for Redpanda to become healthy and rerun the command           |
| ClickHouse has no data      | Confirm `telemetry-ingestor` is running                             |
| Prometheus has no metrics   | Confirm local services are running and `/metrics` endpoints respond |
| Grafana dashboard is empty  | Generate traffic first with `make traffic`                          |
| Assistant confidence is low | Generate traffic, inject a failure, and wait for anomaly detection  |
| Docker uses too much memory | Use `make infra-up-lite`                                            |

---

## License

MIT
