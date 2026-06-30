# Learning Guide

## FastAPI

Modern Python web framework for building APIs. Each service is a FastAPI app with Pydantic models for request/response validation, automatic OpenAPI docs at `/docs`.

## Microservices

Independent services that communicate over HTTP. order-service calls payment-service and notification-service. Each has its own port, metrics, and logs.

## Request Propagation

`trace_id` and `request_id` flow across services via HTTP headers (`traceparent`, `x-trace-id`, `x-request-id`). This enables correlating logs and spans for a single checkout.

## Structured Logging

JSON logs with consistent fields: `service_name`, `event_name`, `trace_id`, `latency_ms`. Answered by: "What happened?"

## OpenTelemetry

Industry standard for distributed tracing. Instruments FastAPI and httpx automatically. Spans exported via OTLP to collector (full mode).

## Prometheus

Pull-based metrics collection. Each service exposes `/metrics`. Counters track successes/failures; histograms track latency.

## Grafana

Visualization layer. Provisioned Prometheus datasource and dashboard showing request rate, error rate, p95, failures.

## Redpanda / Kafka

Event streaming platform. Services publish telemetry events to topics. Ingestor consumes and writes to ClickHouse. Decouples producers from storage.

## ClickHouse

Column-oriented OLAP database. Fast aggregations for latency percentiles, error rates, and time-range queries.

## Qdrant

Vector database for semantic-ish search. Runbooks embedded with local hash vectors, retrieved by question similarity.

## RAG (Retrieval-Augmented Generation)

Assistant retrieves real evidence before answering. No fabricated trace IDs — only ClickHouse/Qdrant records cited.

## Anomaly Detection

Compare recent metrics (2 min) against baseline (10 min). Simple, explainable thresholds — not black-box ML.

## Docker Compose

Runs infrastructure containers. Python services run locally in `.venv` for easier debugging on Mac.
