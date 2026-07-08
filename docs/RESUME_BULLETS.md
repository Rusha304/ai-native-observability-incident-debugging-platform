# Resume Bullets

Use these polished bullets on your resume or LinkedIn:

- Instrumented three FastAPI microservices (order, payment, notification) with OpenTelemetry and streamed their traces, logs, and metrics through Redpanda into ClickHouse; the stack sustained around 8K events/sec in single-node k6 load tests.

- Rewrote the payment service in Go with gRPC for internal calls, cutting p99 latency from about 210 ms to 45 ms against the original Python REST version.

- Compared z-score, Isolation Forest, and Prophet anomaly detectors on injected failures (latency spikes, error bursts, intermittent faults) and shipped Isolation Forest based on precision/recall, with experiments tracked in MLflow.

- Added a RAG incident assistant: a fine-tuned DistilBERT classifier tags incidents by failure type, matching runbooks and error logs are retrieved from Qdrant and passed to the Claude API for root-cause suggestions, and answers without evidence citations are rejected.

Supporting bullets:

- Designed Kafka-compatible telemetry ingestion with batched ClickHouse writes for structured logs, request events, span events, and anomaly records.

- Engineered a monorepo with shared observability middleware propagating trace_id/request_id across microservice boundaries, including gRPC metadata propagation into the Go service.

- Added failure injection, traffic generation, Grafana dashboards, and smoke tests to demonstrate production debugging workflows on Apple Silicon.

- Delivered lite/full Docker Compose modes optimized for 8GB and 16GB Apple Silicon Mac development environments.
