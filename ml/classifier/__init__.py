"""Incident failure-type classifier (fine-tuned DistilBERT).

Shared label set for dataset generation, training, and inference. The labels
match the failure types the platform can actually produce and the runbooks
that exist for them.
"""

LABELS = [
    "latency_spike",
    "error_burst",
    "intermittent_fault",
    "ingestion_lag",
    "notification_backlog",
]

LABEL2ID = {label: idx for idx, label in enumerate(LABELS)}
ID2LABEL = {idx: label for idx, label in enumerate(LABELS)}

MODEL_DIR = "ml/models/incident-classifier"
BASE_MODEL = "distilbert-base-uncased"
