"""Tests for anomaly detector logic."""

from unittest.mock import patch

from workers.anomaly_detector.config import AnomalySettings
from workers.anomaly_detector.detector import detect_anomalies


def test_high_p95_creates_latency_anomaly():
    settings = AnomalySettings(anomaly_min_event_count=5)

    with patch("workers.anomaly_detector.detector.get_p95_latency") as mock_p95, \
         patch("workers.anomaly_detector.detector.get_error_rate") as mock_err, \
         patch("workers.anomaly_detector.detector.get_payment_failure_rate") as mock_fail, \
         patch("workers.anomaly_detector.detector.get_recent_event_count") as mock_count, \
         patch("workers.anomaly_detector.detector.get_slow_downstream_spans") as mock_spans, \
         patch("workers.anomaly_detector.detector.insert_anomaly"):

        mock_p95.side_effect = lambda svc, mins: (2500.0, 20) if mins == 2 else (500.0, 50)
        mock_err.return_value = (0.01, 20)
        mock_fail.return_value = (0.01, 20)
        mock_count.return_value = 100
        mock_spans.return_value = []

        anomalies = detect_anomalies(settings)
        latency_anomalies = [a for a in anomalies if a.get("anomaly_type") == "latency_spike"]
        assert len(latency_anomalies) >= 1
        assert latency_anomalies[0]["service_name"] == "payment-service"


def test_low_event_count_avoids_noisy_anomaly():
    settings = AnomalySettings(anomaly_min_event_count=50)

    with patch("workers.anomaly_detector.detector.get_p95_latency") as mock_p95, \
         patch("workers.anomaly_detector.detector.get_error_rate") as mock_err, \
         patch("workers.anomaly_detector.detector.get_payment_failure_rate") as mock_fail, \
         patch("workers.anomaly_detector.detector.get_recent_event_count") as mock_count, \
         patch("workers.anomaly_detector.detector.get_slow_downstream_spans") as mock_spans, \
         patch("workers.anomaly_detector.detector.insert_anomaly"):

        mock_p95.side_effect = lambda svc, mins: (2500.0, 5) if mins == 2 else (500.0, 5)
        mock_err.return_value = (0.01, 5)
        mock_fail.return_value = (0.01, 5)
        mock_count.return_value = 100
        mock_spans.return_value = []

        anomalies = detect_anomalies(settings)
        latency_anomalies = [a for a in anomalies if a.get("anomaly_type") == "latency_spike"]
        assert len(latency_anomalies) == 0


def test_high_payment_failure_rate_creates_anomaly():
    settings = AnomalySettings(anomaly_min_event_count=5)

    with patch("workers.anomaly_detector.detector.get_p95_latency") as mock_p95, \
         patch("workers.anomaly_detector.detector.get_error_rate") as mock_err, \
         patch("workers.anomaly_detector.detector.get_payment_failure_rate") as mock_fail, \
         patch("workers.anomaly_detector.detector.get_recent_event_count") as mock_count, \
         patch("workers.anomaly_detector.detector.get_slow_downstream_spans") as mock_spans, \
         patch("workers.anomaly_detector.detector.insert_anomaly"):

        mock_p95.return_value = (100.0, 20)
        mock_err.return_value = (0.01, 20)
        mock_fail.side_effect = lambda mins: (0.40, 20) if mins == 2 else (0.05, 50)
        mock_count.return_value = 100
        mock_spans.return_value = []

        anomalies = detect_anomalies(settings)
        fail_anomalies = [a for a in anomalies if a.get("anomaly_type") == "failure_rate_increase"]
        assert len(fail_anomalies) >= 1
