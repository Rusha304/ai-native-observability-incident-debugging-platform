"""Tests for the anomaly detector experiments and the shipped IF scorer."""

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("sklearn")

from ml.anomaly.data import SCENARIOS, baseline_ratio_features, make_series
from ml.anomaly.detectors import IsolationForestDetector, ZScoreDetector
from workers.anomaly_detector.ml_detector import score_minute_metrics


def test_make_series_shapes_and_labels():
    for scenario in SCENARIOS:
        series = make_series(scenario, minutes=240, seed=3)
        assert len(series.latency_p95) == 240
        assert len(series.labels) == 240
        assert series.labels.sum() > 0, f"{scenario} injected no anomalies"
        assert series.labels.sum() < 240 * 0.3, f"{scenario} injected too many anomalies"


def test_make_series_rejects_unknown_scenario():
    with pytest.raises(ValueError):
        make_series("disk_full")


def test_baseline_ratio_features_stay_near_zero_on_healthy_data():
    series = make_series("latency_spike", minutes=240, seed=3)
    features = baseline_ratio_features(series)
    healthy = features[series.labels == 0][30:]
    # log1p(ratio ~1) ~= 0.69, spikes push it past 1.3
    assert np.all(healthy[:, 0] < 1.2)


def test_isolation_forest_beats_zscore_on_latency_spikes():
    train = make_series("latency_spike", seed=7)
    test = make_series("latency_spike", seed=21)

    def f1(detector):
        pred = detector.fit(train).predict(test)
        tp = np.sum((pred == 1) & (test.labels == 1))
        fp = np.sum((pred == 1) & (test.labels == 0))
        fn = np.sum((pred == 0) & (test.labels == 1))
        p = tp / (tp + fp) if tp + fp else 0
        r = tp / (tp + fn) if tp + fn else 0
        return 2 * p * r / (p + r) if p + r else 0

    assert f1(IsolationForestDetector()) > f1(ZScoreDetector())


def _minute_rows(p95_values, error_rates):
    return [
        {"minute": f"2026-01-01 00:{i:02d}:00", "p95": p, "error_rate": e, "cnt": 20}
        for i, (p, e) in enumerate(zip(p95_values, error_rates))
    ]


def test_score_minute_metrics_flags_recent_spike():
    rng = np.random.default_rng(5)
    p95 = list(120 + rng.normal(0, 8, 55)) + [650.0] * 5
    err = list(np.clip(rng.normal(0.02, 0.005, 55), 0, 1)) + [0.02] * 5
    flagged = score_minute_metrics(_minute_rows(p95, err))
    assert len(flagged) >= 3
    assert all(r["ml_score"] < r["ml_threshold"] for r in flagged)


def test_score_minute_metrics_quiet_on_healthy_data():
    rng = np.random.default_rng(5)
    p95 = 120 + rng.normal(0, 8, 60)
    err = np.clip(rng.normal(0.02, 0.005, 60), 0, 1)
    flagged = score_minute_metrics(_minute_rows(p95, err))
    assert len(flagged) <= 1  # threshold quantile allows rare borderline flags


def test_score_minute_metrics_needs_history():
    assert score_minute_metrics(_minute_rows([120] * 10, [0.02] * 10)) == []
