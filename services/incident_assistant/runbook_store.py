"""Qdrant runbook store."""

from typing import Any

from obs_platform.storage.qdrant import search as qdrant_search


def search_runbooks(query_vector: list[float], limit: int = 3) -> list[dict[str, Any]]:
    try:
        return qdrant_search(query_vector, limit=limit)
    except Exception:
        return []
