"""Candidate anomaly detectors compared for the platform.

Three approaches over per-minute service metrics:

- ZScoreDetector: rolling z-score on latency and error rate, the same idea
  as the original hand-tuned production rules.
- IsolationForestDetector: unsupervised outlier scoring on rolling-window
  feature vectors.
- ProphetDetector: forecast-based — fit Prophet on a training slice, flag
  points that leave the prediction interval.

All detectors share the interface: fit(series) then predict(series) -> 0/1
array aligned to series.timestamps.
"""

from __future__ import annotations

import numpy as np

from ml.anomaly.data import LabeledSeries, feature_matrix


class ZScoreDetector:
    """Rolling z-score threshold, mirroring the production rule baseline."""

    name = "zscore"

    def __init__(self, threshold: float = 3.0, window: int = 15, error_delta: float = 0.10):
        self.threshold = threshold
        self.window = window
        self.error_delta = error_delta

    def fit(self, series: LabeledSeries) -> "ZScoreDetector":
        return self

    def predict(self, series: LabeledSeries) -> np.ndarray:
        features = feature_matrix(series, window=self.window)
        lat_z = features[:, 2]
        err_delta = features[:, 3]
        return ((np.abs(lat_z) >= self.threshold) | (err_delta >= self.error_delta)).astype(int)

    def params(self) -> dict:
        return {"threshold": self.threshold, "window": self.window, "error_delta": self.error_delta}


class IsolationForestDetector:
    """Isolation Forest over robust baseline-deviation features.

    Fit on healthy training windows only (labels == 0), then the anomaly
    threshold is calibrated as a low quantile of the healthy score
    distribution. This avoids the contamination parameter entirely, which
    otherwise has to match the (unknown) anomaly density of each scenario.

    Feature design matters more than the model here: earlier iterations on
    rolling z-score features failed on sustained spikes (the rolling
    baseline absorbs the anomaly) and raw multivariate features let noisy
    dimensions dominate the healthy score tail. See baseline_ratio_features.
    """

    name = "isolation_forest"

    def __init__(self, n_estimators: int = 200, window: int = 60, healthy_quantile: float = 0.02):
        self.n_estimators = n_estimators
        self.window = window
        self.healthy_quantile = healthy_quantile
        self._model = None
        self._threshold = 0.0

    def fit(self, series: LabeledSeries) -> "IsolationForestDetector":
        from sklearn.ensemble import IsolationForest

        from ml.anomaly.data import baseline_ratio_features

        features = baseline_ratio_features(series, window=self.window)
        healthy_mask = series.labels == 0
        healthy_mask[:15] = False  # skip warm-up rows with degenerate baselines
        healthy = features[healthy_mask]
        self._model = IsolationForest(
            n_estimators=self.n_estimators,
            random_state=42,
        ).fit(healthy)
        healthy_scores = self._model.decision_function(healthy)
        self._threshold = float(np.quantile(healthy_scores, self.healthy_quantile))
        return self

    def predict(self, series: LabeledSeries) -> np.ndarray:
        if self._model is None:
            raise RuntimeError("call fit() first")
        from ml.anomaly.data import baseline_ratio_features

        features = baseline_ratio_features(series, window=self.window)
        scores = self._model.decision_function(features)
        return (scores < self._threshold).astype(int)

    def params(self) -> dict:
        return {
            "n_estimators": self.n_estimators,
            "window": self.window,
            "healthy_quantile": self.healthy_quantile,
        }


class ProphetDetector:
    """Prophet forecast interval detector on p95 latency.

    Trains on the first `train_fraction` of the series (assumed mostly
    healthy) and flags observations outside the prediction interval.
    Error-rate deviations are handled with a simple threshold on top, since
    Prophet models one series at a time.
    """

    name = "prophet"

    def __init__(self, interval_width: float = 0.99, train_fraction: float = 0.5,
                 error_threshold: float = 0.12):
        self.interval_width = interval_width
        self.train_fraction = train_fraction
        self.error_threshold = error_threshold
        self._model = None

    def fit(self, series: LabeledSeries) -> "ProphetDetector":
        import pandas as pd
        from prophet import Prophet

        cut = int(len(series.timestamps) * self.train_fraction)
        train = pd.DataFrame({
            "ds": pd.date_range("2026-01-01", periods=cut, freq="min"),
            "y": series.latency_p95[:cut],
        })
        self._model = Prophet(
            interval_width=self.interval_width,
            daily_seasonality=False,
            weekly_seasonality=False,
            yearly_seasonality=False,
        )
        self._model.fit(train)
        return self

    def predict(self, series: LabeledSeries) -> np.ndarray:
        import pandas as pd

        if self._model is None:
            raise RuntimeError("call fit() first")
        n = len(series.timestamps)
        future = pd.DataFrame({"ds": pd.date_range("2026-01-01", periods=n, freq="min")})
        forecast = self._model.predict(future)
        outside = (
            (series.latency_p95 > forecast["yhat_upper"].to_numpy())
            | (series.latency_p95 < forecast["yhat_lower"].to_numpy())
        )
        error_flag = series.error_rate >= self.error_threshold
        return (outside | error_flag).astype(int)

    def params(self) -> dict:
        return {
            "interval_width": self.interval_width,
            "train_fraction": self.train_fraction,
            "error_threshold": self.error_threshold,
        }


def all_detectors() -> list:
    return [ZScoreDetector(), IsolationForestDetector(), ProphetDetector()]
