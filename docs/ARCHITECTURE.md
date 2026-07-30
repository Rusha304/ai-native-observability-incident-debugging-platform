# Architecture

## Service Architecture

Three microservices simulate order processing:

1. **order-service** (FastAPI) — orchestrates checkout, calls payment over gRPC + notification over HTTP
2. **payment-service** (Go, gRPC) — processes payments, supports failure injection; the original Python REST implementation is kept in `services/payment_service/` for benchmarking (`PAYMENT_TRANSPORT=http`)
3. **notification-service** (FastAPI) — sends order confirmations

Two Python workers:

4. **telemetry-ingestor** — Kafka → ClickHouse batch writer
5. **anomaly-detector** — ClickHouse queries → anomaly records

One API + UI:

6. **incident-assistant-api** — evidence retrieval + reasoning
7. **Streamlit dashboard** — demo UI

## Telemetry Flow

```
FastAPI Request
  → ObservabilityMiddleware (log + metrics + Kafka publish)
  → Business logic events (order.created, payment.succeeded, etc.)
  → Redpanda topics: telemetry.logs, telemetry.requests, telemetry.spans, telemetry.metrics
  → telemetry-ingestor batches → ClickHouse tables
  → anomaly-detector reads ClickHouse → anomalies table
  → incident-assistant queries ClickHouse + Qdrant → structured answer
```

### Metrics Dual-Write

`record_request()` in `obs_platform/telemetry/metrics.py` updates Prometheus counters/histograms
**and** publishes `MetricEvent` records to the `telemetry.metrics` Redpanda topic. The
telemetry-ingestor consumes this topic and batch-writes rows into the `metric_events` ClickHouse
table, enabling historical metric queries alongside logs and spans.

### OTel Traces → ClickHouse

The OTel Collector (contrib image) is configured with a `clickhouse` exporter that writes trace
spans directly into ClickHouse (`observability.otel_traces`, auto-created by the exporter). This
provides a second trace storage path alongside the custom span events written by the
telemetry-ingestor. Configuration lives in `configs/otel-collector-config.yml`; the collector
depends on both Redpanda and ClickHouse in `docker-compose.yml`.

## Kafka Topics

| Topic | Content |
|-------|---------|
| telemetry.logs | Structured log events |
| telemetry.requests | HTTP request events with latency |
| telemetry.spans | Distributed span events |
| telemetry.metrics | Counter and histogram metric snapshots |
| telemetry.deadletter | Malformed messages |
| anomaly.events | Detected anomalies (optional publish) |

## ClickHouse Schema

Database: `observability`

Tables: `logs`, `request_events`, `span_events`, `metric_events`, `anomalies`, `assistant_questions`, `otel_traces` (auto-created by the OTel Collector clickhouse exporter)

See `configs/clickhouse/init.sql`.

## Anomaly Detection

Detectors run every 20 seconds:

1. payment-service p95 latency spike (2min vs 10min baseline, 2.5x)
2. order-service error rate increase
3. payment-service failure rate increase
4. missing telemetry
5. slow downstream spans
6. Isolation Forest outlier scoring per service over per-minute p95/error-rate features, fit on the older portion of the lookback window each cycle (see `ANOMALY_DETECTOR_COMPARISON.md` for why Isolation Forest was chosen over z-score and Prophet)

## Assistant Pipeline (RAG)

1. Accept question + time window
2. Classify the incident by failure type — fine-tuned DistilBERT (`ml/classifier/`), keyword fallback when no trained model is present
3. Query ClickHouse: anomalies, error logs, slow requests/spans
4. Index recent error logs into Qdrant; retrieve runbooks + error logs by similarity to the question
5. Run the deterministic reasoner (6 rules) to build the evidence list and baseline answer
6. Pass the numbered evidence [E1]..[En] to the Claude API for a root-cause suggestion with inline citations
7. Citation guard: answers citing no evidence (or nonexistent ids) are rejected and the deterministic answer stands (`answer_source` records which path won)
8. Return structured JSON with evidence IDs; store Q&A in assistant_questions

## Failure Injection

Admin endpoint on payment-service (`POST /admin/failure-mode`) modifies in-memory state. Used for demo only — document as non-production.
