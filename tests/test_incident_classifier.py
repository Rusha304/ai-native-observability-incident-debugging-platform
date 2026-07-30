"""Tests for the incident failure-type classifier (keyword and DistilBERT paths)."""

from pathlib import Path

import pytest

from ml.classifier import LABELS, MODEL_DIR
from services.incident_assistant.classifier import IncidentClassifier

ROOT = Path(__file__).resolve().parents[1]
_MODEL_PATH = ROOT / MODEL_DIR
_HAS_MODEL = (_MODEL_PATH / "model.safetensors").exists() or (_MODEL_PATH / "pytorch_model.bin").exists()


def _keyword_classifier() -> IncidentClassifier:
    return IncidentClassifier(model_dir=Path("/nonexistent"))


def test_falls_back_to_keywords_without_model():
    clf = _keyword_classifier()
    assert clf.backend == "keyword"


def test_latency_incident():
    clf = _keyword_classifier()
    label, confidence = clf.classify("checkout is slow, p95 latency at 2400ms and climbing")
    assert label == "latency_spike"
    assert confidence > 0


def test_error_burst_incident():
    clf = _keyword_classifier()
    label, _ = clf.classify("sudden burst of 5xx errors, failure rate at 60%")
    assert label == "error_burst"


def test_intermittent_incident():
    clf = _keyword_classifier()
    label, _ = clf.classify("payments randomly failing then working on retry, flapping")
    assert label == "intermittent_fault"


def test_ingestion_incident():
    clf = _keyword_classifier()
    label, _ = clf.classify("redpanda consumer lag climbing, clickhouse dashboards stale")
    assert label == "ingestion_lag"


def test_notification_incident():
    clf = _keyword_classifier()
    label, _ = clf.classify("users not getting confirmation emails, notification backlog rising")
    assert label == "notification_backlog"


def test_labels_are_consistent():
    assert len(LABELS) == 5
    clf = _keyword_classifier()
    label, _ = clf.classify("some vague problem")
    assert label in LABELS


# ---------------------------------------------------------------------------
# DistilBERT model tests — optional; skipped when weights are absent or heavy.
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def distilbert_classifier():
    """Load the real DistilBERT classifier when weights are present."""
    if not _HAS_MODEL:
        pytest.skip(f"trained model not found at {_MODEL_PATH}")
    pytest.importorskip("transformers")
    clf = IncidentClassifier(model_dir=_MODEL_PATH)
    if clf.backend != "distilbert":
        pytest.skip("model failed to load via transformers pipeline")
    return clf


@pytest.mark.slow
class TestDistilBERTClassifier:
    """Integration tests against the fine-tuned incident classifier."""

    def test_loads_distilbert_backend(self, distilbert_classifier):
        assert distilbert_classifier.backend == "distilbert"

    def test_latency_spike_classification(self, distilbert_classifier):
        label, score = distilbert_classifier.classify(
            "service checkout latency spiked to 3200ms p95, SLO breached"
        )
        assert label == "latency_spike"
        assert score > 0.5

    def test_error_burst_classification(self, distilbert_classifier):
        label, score = distilbert_classifier.classify(
            "payment provider returning 503, error rate at 72% and climbing"
        )
        assert label == "error_burst"
        assert score > 0.5

    def test_intermittent_fault_classification(self, distilbert_classifier):
        label, score = distilbert_classifier.classify(
            "orders randomly failing then succeeding on retry, appears to be flapping"
        )
        assert label == "intermittent_fault"
        assert score > 0.5

    def test_ingestion_lag_classification(self, distilbert_classifier):
        label, score = distilbert_classifier.classify(
            "telemetry pipeline backed up, consumer lag at 45s, dashboards showing stale data"
        )
        assert label == "ingestion_lag"
        assert score > 0.5

    def test_notification_backlog_classification(self, distilbert_classifier):
        label, score = distilbert_classifier.classify(
            "email confirmation queue depth growing, users not receiving order notifications"
        )
        assert label == "notification_backlog"
        assert score > 0.5

    def test_returns_valid_label(self, distilbert_classifier):
        label, score = distilbert_classifier.classify("something is broken")
        assert label in LABELS
        assert 0.0 <= score <= 1.0
