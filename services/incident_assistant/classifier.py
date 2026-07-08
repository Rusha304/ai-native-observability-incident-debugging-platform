"""Failure-type classification for incidents.

Uses the fine-tuned DistilBERT model produced by ml/classifier/train.py when
it exists and transformers is installed. Falls back to a keyword classifier
so the assistant still tags incidents out of the box (fresh clone, no ML
extras, no trained model).
"""

import logging
from pathlib import Path

from ml.classifier import LABELS, MODEL_DIR

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[2]

_KEYWORDS = {
    "latency_spike": [
        "slow", "latency", "p95", "p99", "timeout", "took", "ms", "spike", "climbing",
    ],
    "error_burst": [
        "error rate", "5xx", "500", "failed", "failure rate", "provider_error", "errors",
        "burst",
    ],
    "intermittent_fault": [
        "intermittent", "flapping", "sporadic", "sometimes", "randomly", "on and off",
        "come and go", "oscillating", "blip", "retry",
    ],
    "ingestion_lag": [
        "ingest", "consumer lag", "clickhouse", "redpanda", "kafka", "missing telemetry",
        "stale", "dashboards flat", "no recent rows", "pipeline",
    ],
    "notification_backlog": [
        "notification", "email", "confirmation", "backlog", "queue depth", "sends",
    ],
}


class IncidentClassifier:
    """Tags incident text with a failure type and a confidence score."""

    def __init__(self, model_dir: Path | None = None):
        self.model_dir = model_dir or (ROOT / MODEL_DIR)
        self.backend = "keyword"
        self._pipeline = None
        self._try_load_model()

    def _try_load_model(self) -> None:
        if not (self.model_dir / "config.json").exists():
            logger.info("no fine-tuned classifier at %s, using keyword fallback", self.model_dir)
            return
        try:
            from transformers import pipeline

            self._pipeline = pipeline(
                "text-classification",
                model=str(self.model_dir),
                tokenizer=str(self.model_dir),
                truncation=True,
                max_length=256,
            )
            self.backend = "distilbert"
            logger.info("loaded fine-tuned incident classifier from %s", self.model_dir)
        except Exception as exc:
            logger.warning("could not load fine-tuned classifier (%s), using keywords", exc)

    def classify(self, text: str) -> tuple[str, float]:
        """Return (failure_type, confidence)."""
        if not text.strip():
            return "error_burst", 0.0
        if self._pipeline is not None:
            result = self._pipeline(text[:2000])[0]
            return result["label"], float(result["score"])
        return self._keyword_classify(text)

    def _keyword_classify(self, text: str) -> tuple[str, float]:
        lowered = text.lower()
        scores = {
            label: sum(1 for kw in keywords if kw in lowered)
            for label, keywords in _KEYWORDS.items()
        }
        best = max(scores, key=lambda label: scores[label])
        total = sum(scores.values())
        if total == 0:
            return "error_burst", 0.0
        return best, round(scores[best] / total, 3)


# Loaded once at import; model load takes a couple of seconds when present.
_classifier: IncidentClassifier | None = None


def get_classifier() -> IncidentClassifier:
    global _classifier
    if _classifier is None:
        _classifier = IncidentClassifier()
    return _classifier


def classify_incident(text: str) -> tuple[str, float]:
    return get_classifier().classify(text)


__all__ = ["IncidentClassifier", "classify_incident", "get_classifier", "LABELS"]
