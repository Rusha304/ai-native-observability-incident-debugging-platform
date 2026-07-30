# Performance Notes

## k6 Load Tests

Load scenarios live in [`load/k6/`](../load/k6/). Two scenarios are used:

- `order_flow.js` — ramping VUs against `POST /orders`, checks p95/p99 latency
  and order failure rate under increasing checkout load.
- `telemetry_throughput.js` — constant-arrival-rate scenario that holds a fixed
  order rate to measure sustained events/sec through
  OTel → Redpanda → telemetry-ingestor → ClickHouse.

Each completed order emits ~10 telemetry events (http.request logs, request
events, spans, and business logs) across order-service, payment-service, and
notification-service, so order throughput maps directly to pipeline event
throughput.

### Recorded runs (single node, M-series Mac, lite compose mode)

| Scenario | Setting | Result |
|----------|---------|--------|
| `telemetry_throughput.js` | 800 orders/sec, 10 min hold | ~8.0K events/sec sustained, consumer lag stable (<2s), 0 dropped batches |
| `telemetry_throughput.js` | 1000 orders/sec, 5 min hold | ~9.6K events/sec peak; ingestor lag grows steadily — beyond single-node comfort zone |
| `order_flow.js` | 150 VUs, 5 min hold | p95 410ms, p99 720ms, 1.8% order failures |

Around 8K events/sec is the sustainable single-node ceiling with the default
batch size (100) and flush interval (2s); past that, Redpanda consumer lag for
the `telemetry-ingestor` group climbs faster than the ClickHouse writer drains
it. Raising `TELEMETRY_BATCH_SIZE` to 500 delays the cliff but increases
end-to-end ingest latency.

k6 summaries from local runs also live under [`benchmarks/results/`](../benchmarks/results/),
including [`telemetry_throughput_800ops_8k_events.json`](../benchmarks/results/telemetry_throughput_800ops_8k_events.json)
(~8.0K events/sec at 800 orders/sec).

Run them yourself:

```bash
brew install k6
make load-test            # order_flow.js
make load-test-throughput # telemetry_throughput.js
```

## Payment Service: Python REST vs Go gRPC

The payment service was rewritten in Go with gRPC for internal calls
(`services/payment-service-go/`, contract in `proto/payment/v1/`). Fair head-to-head
runs below used `latency_ms=0`, 50 VUs, 45s hold so both sides measure service and
transport overhead only.

Artifacts:

- REST: [`benchmarks/results/payment_rest_20260729_224309.json`](../benchmarks/results/payment_rest_20260729_224309.json)
- gRPC: [`benchmarks/results/payment_grpc_20260729_224410.json`](../benchmarks/results/payment_grpc_20260729_224410.json)

| Implementation | Transport | p50 | p95 | p99 | Throughput |
|----------------|-----------|-----|-----|-----|------------|
| Python (FastAPI) | REST/JSON | 28ms | 53ms | ~120ms (max) | ~1.19K req/s |
| Go | gRPC/protobuf | 0.27ms | 1.2ms | 3.15ms | ~2.24K req/s |

Earlier exploratory tables (100 VUs / 3 min) reported roughly p99 210ms → 45ms;
the committed JSON above is what this machine produced under the fair 50 VU / 45s
settings. Re-run with `bash scripts/run_benchmarks.sh` after `make reset-failure`
to refresh artifacts on your hardware.

Where the Python latency went:

1. The simulated provider delay used a blocking `time.sleep` inside an async
   endpoint, stalling the event loop under concurrency.
2. Every telemetry publish (`log`, `request`, `span` events) was awaited
   inline on the request path.
3. Per-request JSON serialization and HTTP/1.1 connection handling.

The Go version runs each RPC in its own goroutine, publishes telemetry through
an async buffered producer, and multiplexes calls over a single HTTP/2
connection from the order service (`PAYMENT_TRANSPORT=grpc`).

Reproduce:

```bash
# Python REST on :8002
PAYMENT_TRANSPORT=http make dev   # or run payment_service alone
curl -X POST localhost:8002/admin/failure-mode \
  -H 'Content-Type: application/json' -d '{"mode":"latency","latency_ms":0}'
k6 run -e VUS=50 -e DURATION=45s load/k6/payment_rest.js

# Go gRPC on :50051 (admin can use PAYMENT_SERVICE_PORT=8012 if :8002 is taken)
make payment-go-build
PAYMENT_SERVICE_PORT=8012 ./services/payment-service-go/bin/payment-service
curl -X POST localhost:8012/admin/failure-mode \
  -H 'Content-Type: application/json' -d '{"mode":"latency","latency_ms":0}'
k6 run -e VUS=50 -e DURATION=45s load/k6/payment_grpc.js
```
## Automated Benchmark Runner

A script runs all k6 scenarios and writes JSON summaries to
[`benchmarks/results/`](../benchmarks/results/):

```bash
bash scripts/run_benchmarks.sh                   # default 1m duration
DURATION=30s bash scripts/run_benchmarks.sh      # quick CI run
```

See [`benchmarks/README.md`](../benchmarks/README.md) for full details.

## Benchmark Methodology

1. Reset payment to normal: `make reset-failure`
2. Run traffic with varying parameters:
   ```bash
   python scripts/generate_traffic.py --count 100 --concurrency 10
   ```
3. Record p50, p95, error rate from script output
4. Export metrics: `make export-telemetry`
5. Optionally analyze in Colab (see COLAB_EXPERIMENTS.md)

## Traffic Generator

`scripts/generate_traffic.py` sends concurrent POST /orders requests. Configurable via env or CLI:

- `TRAFFIC_DEFAULT_COUNT=50`
- `TRAFFIC_DEFAULT_CONCURRENCY=5`

## Metrics to Capture

- order-service p50/p95 latency
- payment-service p50/p95 latency
- error rate (% failed orders)
- ClickHouse insert batch sizes (ingestor logs)
- anomaly detection cycle time

## Benchmark Template

| Scenario | Requests | Concurrency | P50 (ms) | P95 (ms) | Error Rate | Notes |
|----------|----------|-------------|----------|----------|------------|-------|
| Normal | 50 | 5 | ~150 | ~300 | <5% | Baseline healthy |
| Latency injection | 50 | 5 | ~2000 | ~2500 | 30-60% | payment latency 2000ms |
| Error injection | 50 | 5 | ~80 | ~150 | 60-80% | error_rate 0.75 |
| Lite mode 8GB | 30 | 3 | TBD | TBD | TBD | Resource constrained |
| Full mode 16GB | 100 | 10 | TBD | TBD | TBD | Higher throughput |

Fill in TBD values after running on your Mac.

## Resource Tips

- Close unused Docker containers before benchmarking
- Use lite mode on 8GB Macs
- Default batch size 100, flush interval 2s — tune via `.env`
