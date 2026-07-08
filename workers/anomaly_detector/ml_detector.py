"""Isolation Forest scoring over recent per-minute service metrics.

Shipped after comparing rolling z-score, Isolation Forest, and Prophet on
injected failures (see ml/anomaly/ and docs/ANOMALY_DETECTOR_COMPARISON.md).
Uses the same feature design as the winning offline configuration: latency
expressed as log(p95 / trailing-median) so sustained spikes are not absorbed
into the baseline, plus raw error rate.

The model is fit per cycle on the older portion of the lookback window
(treated as baseline) and scores the most recent minutes against a threshold
calibrated on the baseline score distribution.

Degrades gracefully: if scikit-learn is missing or there is not enough
history yet, no ML anomalies are produced and the rule-based checks in
detector.py still run.
"""

from typing import Any

MIN_BASELINE_MINUTES = 30
RECENT_MINUTES = 5
MIN_EVENTS_PER_MINUTE = 3
BASELINE_WINDOW = 60
# Deviation floor on top of the IF score: with a short, tight baseline the
# forest can score healthy edge points below the decision boundary, so a
# minute must also deviate materially from the baseline feature range.
RATIO_MARGIN = 0.2
ERROR_MARGIN = 0.05


def score_minute_metrics(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return the recent-minute rows flagged as outliers.

    `rows` are per-minute aggregates (oldest first) with keys:
    minute, p95, error_rate, cnt. The last RECENT_MINUTES rows are scored
    against a model fit on everything before them.
    """
    try:
        import numpy as np
        from sklearn.ensemble import IsolationForest
    except ImportError:
        return []

    usable = [r for r in rows if int(r.get("cnt", 0)) >= MIN_EVENTS_PER_MINUTE]
    if len(usable) < MIN_BASELINE_MINUTES + RECENT_MINUTES:
        return []

    p95 = np.array([float(r.get("p95") or 0) for r in usable])
    err = np.array([float(r.get("error_rate") or 0) for r in usable])

    n = len(p95)
    features = np.zeros((n, 2))
    for i in range(n):
        lo = max(0, i - BASELINE_WINDOW)
        ref = p95[lo:i] if i > lo else p95[: i + 1]
        features[i, 0] = np.log1p(p95[i] / (np.median(ref) + 1e-6))
        features[i, 1] = err[i]

    baseline = features[:-RECENT_MINUTES]
    recent = features[-RECENT_MINUTES:]

    model = IsolationForest(n_estimators=100, random_state=42).fit(baseline)
    scores = model.decision_function(recent)

    ratio_ceiling = float(np.quantile(baseline[:, 0], 0.99)) + RATIO_MARGIN
    error_ceiling = float(np.quantile(baseline[:, 1], 0.99)) + ERROR_MARGIN

    flagged = []
    for row, score, feat in zip(usable[-RECENT_MINUTES:], scores, recent):
        is_outlier = score < 0.0
        deviates = feat[0] > ratio_ceiling or feat[1] > error_ceiling
        if is_outlier and deviates:
            row = dict(row)
            row["ml_score"] = float(score)
            row["ml_threshold"] = 0.0
            flagged.append(row)
    return flagged
