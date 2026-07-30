# Anomaly Detector Comparison

Three detectors were compared for the anomaly-detection worker before
replacing the original hand-tuned threshold rules: rolling **z-score**,
**Isolation Forest**, and **Prophet** (forecast-interval). Experiments live in
[`ml/anomaly/`](../ml/anomaly/) and every run is tracked in MLflow under the
`anomaly-detector-comparison` experiment.

## Setup

Synthetic per-minute service metrics (p95 latency, error rate) are generated
to mimic the shapes stored in ClickHouse, then the same failure types the
payment service can simulate are injected with ground-truth labels:

- **latency_spike** — sustained 3–8x latency windows (5–15 min)
- **error_burst** — error rate jumps to 35–85% (4–12 min)
- **intermittent_fault** — short 1–3 min blips of either kind, the hard case

Detectors fit on a training series and are scored point-wise on a held-out
series with different injection windows (different RNG seed). Reproduce with:

```bash
python ml/anomaly/evaluate.py            # logs to MLflow
python ml/anomaly/evaluate.py --no-mlflow
mlflow ui                                # browse runs
```

## Results

Evaluation artifact: [`benchmarks/ml/anomaly_detector_comparison.json`](../benchmarks/ml/anomaly_detector_comparison.json)

| Detector | Scenario | Precision | Recall | F1 |
|----------|----------|-----------|--------|-----|
| z-score | latency_spike | 0.482 | 0.245 | 0.325 |
| z-score | error_burst | 0.705 | 1.000 | 0.827 |
| z-score | intermittent_fault | 0.676 | 0.893 | 0.769 |
| z-score | **macro avg** | | | **0.640** |
| Isolation Forest | latency_spike | 0.780 | 0.868 | 0.821 |
| Isolation Forest | error_burst | 0.705 | 1.000 | 0.827 |
| Isolation Forest | intermittent_fault | 0.667 | 1.000 | 0.800 |
| Isolation Forest | **macro avg** | | | **0.816** |
| Prophet | latency_spike | 1.000 | 1.000 | 1.000 |
| Prophet | error_burst | 0.219 | 1.000 | 0.360 |
| Prophet | intermittent_fault | 0.903 | 1.000 | 0.949 |
| Prophet | **macro avg** | | | **0.770** |

> Full per-scenario metrics (including fit/predict timing) are in the JSON artifact above.

## What the failures taught us

- **z-score masks sustained anomalies.** Once a latency spike persists past a
  few minutes it inflates its own rolling baseline, so recall on
  latency_spike collapses to 0.245. This is exactly how the original
  production rules behaved during long incidents.
- **Prophet is excellent on the series it models and blind to the rest.** It
  forecasts latency, so latency spikes and blips are near-perfect — but error
  bursts barely move latency, and the bolt-on error threshold produced 0.205
  precision. Running one Prophet model per service *per metric* would fix
  that at the cost of a fit per series per cycle.
- **Isolation Forest feature design mattered more than the model.** Rolling
  z-score features inherited the masking problem; raw multivariate features
  let noisy dimensions dominate the healthy score tail and the calibrated
  threshold swallowed real anomalies. The shipped configuration uses
  `log1p(p95 / trailing-60-min-median)` (median resists contamination) plus
  raw error rate, fit on healthy windows only, with the threshold set at the
  2nd percentile of healthy scores.

## Decision: ship Isolation Forest

Isolation Forest has the best macro F1 (0.816) and, more importantly, is the
only detector that is *consistent across all three failure types* — worst-case
scenario F1 of 0.800 vs 0.340 (Prophet) and 0.325 (z-score). It fits in well
under a second, needs no per-metric modeling, and handles multivariate input
in one model.

The production integration is in
[`workers/anomaly_detector/ml_detector.py`](../workers/anomaly_detector/ml_detector.py):
each cycle it fits on the older portion of the lookback window per service and
scores the most recent five minutes, emitting `ml_outlier` anomalies alongside
the existing rule-based checks (which remain as guardrails and for
cold-start when there is not enough history to fit).
