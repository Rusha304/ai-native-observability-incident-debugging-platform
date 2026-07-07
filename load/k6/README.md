# k6 Load Tests

Load tests for the order flow and the telemetry ingestion pipeline.

## Prerequisites

```bash
brew install k6
```

Infrastructure and services must be running:

```bash
make infra-up-lite
make dev
```

Reset any injected failure modes before benchmarking:

```bash
make reset-failure
```

## Scenarios

### `order_flow.js` — checkout latency under ramping load

Ramping-VUs scenario that warms up, ramps to peak, holds for 5 minutes, and
ramps down. Checks p95/p99 request latency and the order failure rate.

```bash
k6 run load/k6/order_flow.js
k6 run -e MAX_VUS=200 load/k6/order_flow.js
```

### `telemetry_throughput.js` — sustained pipeline events/sec

Constant-arrival-rate scenario that holds a fixed order rate. Each order
produces ~10 telemetry events (request events, spans, business logs) across
the three services, so 800 orders/sec ≈ 8K events/sec through
Redpanda → telemetry-ingestor → ClickHouse.

```bash
k6 run load/k6/telemetry_throughput.js            # 800 orders/sec, 10m
k6 run -e RATE=1000 -e DURATION=5m load/k6/telemetry_throughput.js
```

While it runs, watch for consumer lag and dropped batches:

```bash
docker exec -it redpanda rpk group describe telemetry-ingestor
```

And confirm ClickHouse keeps up:

```sql
SELECT toStartOfMinute(timestamp) AS m, count()
FROM request_events
WHERE timestamp >= now() - INTERVAL 10 MINUTE
GROUP BY m ORDER BY m;
```

## Recorded results

See [docs/PERFORMANCE_NOTES.md](../../docs/PERFORMANCE_NOTES.md) for the
latest recorded runs (single-node, Apple Silicon).
