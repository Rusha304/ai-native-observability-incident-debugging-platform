# System Design

## Requirements

### Functional
- Simulate distributed e-commerce checkout (order → payment → notification)
- Emit logs, metrics, traces, and Kafka telemetry events
- Ingest telemetry into ClickHouse with batching
- Detect anomalies with explainable rules
- Answer incident questions with evidence citations
- Provide Grafana dashboards and Streamlit demo UI
- Support failure injection for demos

### Non-Functional
- Run locally on Apple Silicon Mac without cloud services
- No paid API keys required for default demo
- Lite mode for 8GB RAM; full mode for 16GB+
- Graceful degradation when Kafka/ClickHouse temporarily unavailable

## Architecture

Monorepo with shared `obs_platform/` library. Local Python processes + Docker Compose infrastructure.

## Data Model

See `configs/clickhouse/init.sql`. Key entities: LogEvent, RequestEvent, SpanEvent, Anomaly, AssistantQuestion.

## Bottlenecks

1. **ClickHouse insert rate** — mitigated by ingestor batching
2. **Single Redpanda broker** — sufficient for local demo
3. **Mac resource limits** — lite mode, modest traffic defaults

## Scaling Strategy (Future)

- Partition Kafka topics, scale ingestor consumers
- ClickHouse cluster with distributed tables
- Kubernetes deployment with Helm charts
- Multiple anomaly detector instances with leader election

## Reliability

- Ingestor retries ClickHouse writes
- Malformed Kafka messages → dead-letter topic
- Services don't crash if Kafka unavailable (publish fails silently with log)
- Anomaly detector min event count prevents false positives

## Tradeoffs

| Choice | Tradeoff |
|--------|----------|
| Local Python vs containerized services | Easier Mac debugging vs production parity |
| Deterministic assistant vs LLM | Reliable evidence vs richer prose |
| Hash embeddings vs API embeddings | Free/local vs better retrieval quality |
| Redpanda vs Kafka | Simpler ops vs ecosystem maturity |

## Failure Modes

- Payment latency → order timeouts → elevated error rate
- Ingestor down → stale ClickHouse data → missing_telemetry anomaly
- Qdrant empty → assistant still works from ClickHouse evidence

## Future Improvements

- Optional Ollama/OpenAI for answer wording
- Jaeger trace UI integration
- Alertmanager rules
- SLO burn rate alerts
- Production Dockerfiles for all services
