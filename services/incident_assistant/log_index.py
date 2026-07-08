"""Semantic error-log index in Qdrant.

Recent error logs from ClickHouse are upserted into an `error_logs`
collection (point ids derived from the log id, so re-indexing is idempotent)
and retrieved by similarity to the operator's question. The most relevant
logs — not just the most recent — are what gets passed to the LLM.
"""

import logging
import uuid
from typing import Any

from obs_platform.storage.qdrant import ensure_collection, search, upsert_documents
from obs_platform.utils.embeddings import embed_text

logger = logging.getLogger(__name__)

COLLECTION = "error_logs"


def _log_text(log: dict[str, Any]) -> str:
    parts = [
        str(log.get("service_name", "")),
        str(log.get("event_name", "")),
        str(log.get("message", "")),
    ]
    return " ".join(p for p in parts if p)


def _point_id(log_id: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"error-log:{log_id}"))


def index_error_logs(logs: list[dict[str, Any]]) -> int:
    """Upsert error logs into Qdrant. Returns number indexed (0 on failure)."""
    if not logs:
        return 0
    try:
        ensure_collection(COLLECTION)
        ids, vectors, payloads = [], [], []
        for log in logs:
            log_id = str(log.get("id", ""))
            text = _log_text(log)
            if not log_id or not text:
                continue
            ids.append(_point_id(log_id))
            vectors.append(embed_text(text))
            payloads.append({
                "log_id": log_id,
                "service_name": str(log.get("service_name", "")),
                "event_name": str(log.get("event_name", "")),
                "message": str(log.get("message", "")),
                "trace_id": str(log.get("trace_id", "")),
                "timestamp": str(log.get("timestamp", "")),
            })
        if ids:
            upsert_documents(ids, vectors, payloads, collection_name=COLLECTION)
        return len(ids)
    except Exception as exc:
        logger.warning("error-log indexing skipped: %s", exc)
        return 0


def search_error_logs(question: str, limit: int = 8) -> list[dict[str, Any]]:
    """Return the error logs most relevant to the question."""
    try:
        return search(embed_text(question), limit=limit, collection_name=COLLECTION)
    except Exception as exc:
        logger.warning("error-log search skipped: %s", exc)
        return []
