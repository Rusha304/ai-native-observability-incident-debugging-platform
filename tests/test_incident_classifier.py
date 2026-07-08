"""Tests for the incident failure-type classifier (keyword fallback path)."""

from pathlib import Path

from ml.classifier import LABELS
from services.incident_assistant.classifier import IncidentClassifier


def _keyword_classifier() -> IncidentClassifier:
    # Point at a directory with no trained model so the keyword path is used
    # regardless of whether ml/models exists locally.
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
