# Notebooks (Optional)

This folder is for optional Google Colab experiment notebooks. The main platform runs on your Mac — Colab is not required.

Suggested notebooks (create in Colab or locally):
- `anomaly_detection_experiments.ipynb` — tune detection thresholds on exported data
- `latency_benchmark_analysis.ipynb` — analyze p50/p95 from exported request_events
- `log_clustering_experiments.ipynb` — cluster error messages from exported logs

Export data first: `make export-telemetry`

See [docs/COLAB_EXPERIMENTS.md](docs/COLAB_EXPERIMENTS.md) for details.
