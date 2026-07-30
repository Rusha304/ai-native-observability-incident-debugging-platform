# Benchmarks

Performance benchmarks and ML evaluation artifacts for the observability platform.

## Structure

```
benchmarks/
├── ml/                            # ML model evaluation outputs
│   └── anomaly_detector_comparison.json   # Precision/recall/F1 per detector
├── results/                       # k6 load test result summaries (JSON)
└── README.md
```

## ML Evaluation

The anomaly detector comparison (`benchmarks/ml/anomaly_detector_comparison.json`)
is produced by:

```bash
python ml/anomaly/evaluate.py --no-mlflow
```

To regenerate the JSON artifact:

```bash
python -c "
import json, sys, time; sys.path.insert(0,'.')
# ... (see scripts/export_mlflow_summary.py for MLflow-backed export)
"
```

Or run the evaluate script which logs to MLflow, then export:

```bash
python ml/anomaly/evaluate.py
python scripts/export_mlflow_summary.py
```

## k6 Load Tests

Load test scripts live in [`load/k6/`](../load/k6/). To run them and store
results in `benchmarks/results/`:

```bash
bash scripts/run_benchmarks.sh
```

### Prerequisites

1. Install k6: `brew install k6`
2. Start the local stack: `make infra-up-lite && make dev`
3. Reset failure modes: `make reset-failure`

### Scenarios

| Script | What it measures |
|--------|-----------------|
| `telemetry_throughput.js` | Sustained events/sec through OTel → Redpanda → ClickHouse |
| `payment_rest.js` | Python payment service latency (REST/JSON) |
| `payment_grpc.js` | Go payment service latency (gRPC/protobuf) |

Results are written as JSON summaries to `benchmarks/results/` with timestamps.

See [docs/PERFORMANCE_NOTES.md](../docs/PERFORMANCE_NOTES.md) for analysis.
