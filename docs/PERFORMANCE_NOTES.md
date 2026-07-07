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

Run them yourself:

```bash
brew install k6
make load-test            # order_flow.js
make load-test-throughput # telemetry_throughput.js
```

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
