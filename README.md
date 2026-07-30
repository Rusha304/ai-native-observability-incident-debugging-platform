# Observability & Incident Debugging Platform

A local-first observability and incident debugging platform for distributed microservices, built with Go, Python, PyTorch, OpenTelemetry, ClickHouse, Qdrant, and the Claude API.

The project simulates an order-processing system: three OpenTelemetry-instrumented FastAPI microservices stream traces, logs, and metrics through Redpanda into ClickHouse (~8K events/sec sustained in single-node k6 load tests), the payment service is rewritten in Go with gRPC for internal calls (p99 ~210ms → ~45ms vs the original Python REST version), an Isolation Forest model detects anomalies (chosen over z-score and Prophet on precision/recall, experiments tracked in MLflow), and a RAG incident assistant — DistilBERT failure-type classifier, Qdrant retrieval over runbooks and error logs, Claude API root-cause suggestions with mandatory evidence citations — helps debug failures.

Designed for Apple Silicon Mac development with local services and Docker Compose infrastructure.

---

## Overview

This project demonstrates a complete local observability pipeline:

```mermaid
flowchart LR
    Traffic[Traffic Generator / k6] --> Order[order-service]
    Order -->|gRPC| Payment[payment-service Go]
    Order --> Notify[notification-service]

    Order --> Kafka[Redpanda]
    Payment --> Kafka
    Notify --> Kafka

    Kafka --> Ingestor[telemetry-ingestor]
    Ingestor --> CH[ClickHouse]

    Detector[anomaly-detector<br/>Isolation Forest + rules] --> CH
    Assistant[incident-assistant] --> CH
    Assistant --> Qdrant[Qdrant<br/>runbooks + error logs]
    Assistant --> Classifier[DistilBERT classifier]
    Assistant --> Claude[Claude API]

    Order --> Prom[Prometheus]
    Payment --> Prom
    Notify --> Prom
    Prom --> Grafana[Grafana]

    Streamlit[Streamlit Dashboard] --> Assistant
    Streamlit --> CH
```

The platform includes:

* Three OpenTelemetry-instrumented FastAPI services streaming traces, logs, and metrics through Redpanda into ClickHouse
* A Go rewrite of the payment service with gRPC for internal calls ([benchmarks](docs/PERFORMANCE_NOTES.md))
* k6 load tests sustaining ~8K events/sec through the pipeline on a single node
* Isolation Forest anomaly detection, shipped after an offline comparison against z-score and Prophet ([results](docs/ANOMALY_DETECTOR_COMPARISON.md), tracked in MLflow)
* A RAG incident assistant: fine-tuned DistilBERT incident classifier, Qdrant retrieval over runbooks and error logs, Claude API root-cause suggestions with a citation guard that rejects unevidenced answers
* Prometheus metrics and Grafana dashboards
* Failure injection for local incident simulation

---

## Services

| Service                  |   Port | Description                                                                        |
| ------------------------ | -----: | ---------------------------------------------------------------------------------- |
| `order-service`          | `8001` | Accepts order requests and coordinates payment (gRPC) and notification calls       |
| `payment-service` (Go)   | `50051` gRPC, `8002` HTTP | Payment processing over gRPC; HTTP for health/metrics/failure-mode admin |
| `payment-service` (Python) | `8002` | Original OTel-instrumented REST implementation, kept as the baseline for gRPC-vs-REST comparisons and as a fallback (`PAYMENT_TRANSPORT=http`) |
| `notification-service`   | `8003` | Simulates downstream notification delivery                                         |
| `incident-assistant-api` | `8004` | RAG assistant: classifies incidents, retrieves evidence, suggests root causes      |
| `streamlit-dashboard`    | `8501` | Local dashboard for demo controls, recent logs, anomalies, and assistant responses |

The default runtime routes order-service payment calls to the **Go gRPC payment service** for
lower latency. The **Python payment service** (`services/payment_service/`) remains as the
OTel-instrumented REST baseline — set `PAYMENT_TRANSPORT=http` in `.env` to route traffic through
it instead, which is useful for REST-vs-gRPC latency comparisons and for running without a compiled
Go binary.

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
| API services        | FastAPI, Uvicorn (Python); Go 1.23 (payment service) |
| Internal RPC        | gRPC, Protocol Buffers                               |
| HTTP client         | httpx                                                |
| Configuration       | Pydantic Settings, python-dotenv                     |
| Logging             | structlog, JSON logs                                 |
| Metrics             | prometheus-client, prometheus-fastapi-instrumentator, client_golang |
| Telemetry           | OpenTelemetry                                        |
| Streaming           | Redpanda, aiokafka, franz-go                         |
| Storage             | ClickHouse                                           |
| Anomaly detection   | scikit-learn (Isolation Forest), Prophet, MLflow     |
| Incident classifier | PyTorch, Transformers (fine-tuned DistilBERT)        |
| Root-cause LLM      | Claude API (Anthropic SDK)                           |
| Dashboards          | Prometheus, Grafana                                  |
| Vector search       | Qdrant (runbooks + error logs)                       |
| Load testing        | k6                                                   |
| UI                  | Streamlit                                            |
| Testing             | pytest, pytest-asyncio, go test                      |
| Local orchestration | Makefile, Docker Compose                             |

---

## Local Setup

### Requirements

* macOS with Apple Silicon recommended
* Python 3.12
* Docker Desktop
* Make
* Git

* Go 1.23+ (for the payment service)
* k6 (optional, for load tests)

### Clone and install

```bash
git clone https://github.com/Rusha304/ai-native-observability-incident-debugging-platform.git
cd ai-native-observability-incident-debugging-platform

make setup
source .venv/bin/activate
make payment-go-build   # builds the Go payment service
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
* `payment-service` (the Go gRPC binary when built, otherwise the Python REST version with `PAYMENT_TRANSPORT=http`)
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

## Anomaly Detection

The anomaly worker combines rule-based checks (latency/error/failure-rate baselines) with an Isolation Forest model fit per cycle on each service's recent per-minute metrics. Isolation Forest was selected after comparing rolling z-score, Isolation Forest, and Prophet on injected failures (latency spikes, error bursts, intermittent faults) with experiments tracked in MLflow — see [docs/ANOMALY_DETECTOR_COMPARISON.md](docs/ANOMALY_DETECTOR_COMPARISON.md) and [`ml/anomaly/`](ml/anomaly/).

```bash
python ml/anomaly/evaluate.py    # reproduce the comparison, logs to MLflow
mlflow ui                        # browse runs
```

---

## Incident Assistant (RAG)

The incident assistant answers debugging questions with a retrieval-augmented workflow:

1. A fine-tuned DistilBERT classifier tags the incident by failure type (`latency_spike`, `error_burst`, `intermittent_fault`, `ingestion_lag`, `notification_backlog`); a keyword fallback covers fresh clones without the trained model
2. Recent anomalies and slow requests/spans are read from ClickHouse
3. Matching runbooks and error logs are retrieved from Qdrant by similarity to the question
4. The numbered evidence is passed to the Claude API for a root-cause suggestion with inline citations (`[E1]`, `[E2]`, ...)
5. **Answers without evidence citations are rejected** and the deterministic reasoner answers instead (`answer_source` tells you which path produced the answer)

Example:

```bash
make ask QUESTION="Why are orders failing?"
```

The assistant returns:

* predicted failure type + classifier confidence
* suspected root cause (with evidence citations when Claude answered)
* affected services, severity, confidence score
* evidence records
* recommended debugging actions

Set `ANTHROPIC_API_KEY` in `.env` to enable Claude root-cause suggestions; without it the assistant runs fully locally on the deterministic reasoner.

To train the incident classifier:

```bash
pip install -e ".[ml]"
python ml/classifier/make_dataset.py
python ml/classifier/train.py        # saves to ml/models/incident-classifier, tracked in MLflow
```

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

Run Go tests:

```bash
make payment-go-test
```

Run end-to-end smoke test:

```bash
make smoke-test
```

---

## Load Testing

k6 scenarios live in [`load/k6/`](load/k6/):

```bash
make load-test              # order flow, ramping VUs, p95/p99 thresholds
make load-test-throughput   # constant arrival rate, sustained events/sec
k6 run load/k6/payment_grpc.js   # gRPC vs REST payment benchmark
k6 run load/k6/payment_rest.js
```

Recorded results — ~8K events/sec sustained through the pipeline on a single node, and the payment p99 comparison (Python REST ~210ms vs Go gRPC ~45ms) — are in [docs/PERFORMANCE_NOTES.md](docs/PERFORMANCE_NOTES.md).

---

## Project Structure

```text
.
├── configs/
│   ├── clickhouse/
│   ├── grafana/
│   └── prometheus.yml
├── docs/
├── load/
│   └── k6/                  # load test scenarios
├── ml/
│   ├── anomaly/             # detector comparison experiments (MLflow)
│   └── classifier/          # DistilBERT incident classifier
├── obs_platform/
├── proto/
│   └── payment/v1/          # gRPC contract
├── runbooks/
├── scripts/
├── services/
│   ├── incident_assistant/
│   ├── notification_service/
│   ├── order_service/
│   ├── payment_service/     # original Python REST implementation
│   └── payment-service-go/  # Go gRPC rewrite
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
* [`PERFORMANCE_NOTES.md`](docs/PERFORMANCE_NOTES.md) — k6 load tests, gRPC vs REST benchmark
* [`ANOMALY_DETECTOR_COMPARISON.md`](docs/ANOMALY_DETECTOR_COMPARISON.md) — z-score vs Isolation Forest vs Prophet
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
