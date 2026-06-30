# Performance Notes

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
