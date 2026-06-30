# Google Colab Experiments (Optional)

## Important

**The main project runs on your Mac, not Colab.** Colab Pro is an optional add-on for analysis and experiments — never required for the demo workflow.

## What Colab Is Useful For

- Anomaly detection threshold tuning on exported data
- Latency distribution analysis (p50/p95/p99 charts)
- Log message clustering experiments
- Benchmark comparison tables for documentation
- ML experiments that don't fit local Mac resources

## What Colab Should NOT Be Used For

- Running the full microservices stack
- Hosting Redpanda, ClickHouse, or Qdrant
- Primary development or debugging
- Required project setup step

## Export Telemetry from ClickHouse

On your Mac:

```bash
make export-telemetry
```

This creates CSV (and Parquet if pyarrow available) in `data/`:

- `data/logs.csv`
- `data/request_events.csv`
- `data/spans.csv`
- `data/anomalies.csv`

## Upload to Colab

1. Open Google Colab
2. Upload files from `data/` via Files panel, or mount Google Drive
3. Load with pandas:
   ```python
   import pandas as pd
   logs = pd.read_csv("logs.csv")
   requests = pd.read_csv("request_events.csv")
   ```

## Suggested Notebooks

Create these in Colab (starters optional in `notebooks/`):

### anomaly_detection_experiments.ipynb
- Plot latency timeseries
- Test different multiplier thresholds (2.0x, 2.5x, 3.0x)
- Measure false positive rate on exported data

### latency_benchmark_analysis.ipynb
- Compute p50/p95/p99 per service
- Compare normal vs latency-injection scenarios
- Generate charts for PERFORMANCE_NOTES.md

### log_clustering_experiments.ipynb
- Extract error messages from logs.csv
- Simple TF-IDF or hash clustering
- Identify common failure patterns

## Workflow

```
Mac (full stack) → make export-telemetry → data/*.csv → Upload to Colab → Analysis
```

Never run `make dev` or Docker Compose in Colab — infrastructure stays on Mac.
