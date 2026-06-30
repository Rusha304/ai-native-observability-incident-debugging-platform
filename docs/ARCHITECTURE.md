# Architecture

## Service Architecture

Three FastAPI microservices simulate order processing:

1. **order-service** — orchestrates checkout, calls payment + notification
2. **payment-service** — processes payments, supports failure injection
3. **notification-service** — sends order confirmations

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
  → Redpanda topics: telemetry.logs, telemetry.requests, telemetry.spans
  → telemetry-ingestor batches → ClickHouse tables
  → anomaly-detector reads ClickHouse → anomalies table
  → incident-assistant queries ClickHouse + Qdrant → structured answer
```

## Kafka Topics

| Topic | Content |
|-------|---------|
| telemetry.logs | Structured log events |
| telemetry.requests | HTTP request events with latency |
| telemetry.spans | Distributed span events |
| telemetry.deadletter | Malformed messages |
| anomaly.events | Detected anomalies (optional publish) |

## ClickHouse Schema

Database: `observability`

Tables: `logs`, `request_events`, `span_events`, `anomalies`, `assistant_questions`

See `configs/clickhouse/init.sql`.

## Anomaly Detection

Detectors run every 20 seconds:

1. payment-service p95 latency spike (2min vs 10min baseline, 2.5x)
2. order-service error rate increase
3. payment-service failure rate increase
4. missing telemetry
5. slow downstream spans

## Assistant Pipeline

1. Accept question + time window
2. Query ClickHouse: anomalies, error logs, slow requests/spans
3. Search Qdrant: relevant runbooks
4. Apply deterministic rules (6 rules)
5. Score confidence by evidence agreement
6. Return structured JSON with evidence IDs
7. Store Q&A in assistant_questions

## Failure Injection

Admin endpoint on payment-service (`POST /admin/failure-mode`) modifies in-memory state. Used for demo only — document as non-production.
