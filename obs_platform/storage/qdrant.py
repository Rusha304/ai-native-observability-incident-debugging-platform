"""Qdrant client helpers."""

from typing import Any

from qdrant_client import QdrantClient
from qdrant_client.http import models

from obs_platform.config import get_settings
from obs_platform.utils.embeddings import EMBEDDING_DIM

_client: QdrantClient | None = None


def get_client() -> QdrantClient:
    global _client
    if _client is None:
        settings = get_settings()
        _client = QdrantClient(url=settings.qdrant_url)
    return _client


def ensure_collection(collection_name: str | None = None, dim: int = EMBEDDING_DIM) -> None:
    settings = get_settings()
    name = collection_name or settings.qdrant_collection
    client = get_client()
    collections = [c.name for c in client.get_collections().collections]
    if name not in collections:
        client.create_collection(
            collection_name=name,
            vectors_config=models.VectorParams(size=dim, distance=models.Distance.COSINE),
        )


def upsert_documents(
    ids: list[str],
    vectors: list[list[float]],
    payloads: list[dict[str, Any]],
    collection_name: str | None = None,
) -> None:
    settings = get_settings()
    name = collection_name or settings.qdrant_collection
    client = get_client()
    points = [
        models.PointStruct(id=idx, vector=vec, payload=pl)
        for idx, vec, pl in zip(ids, vectors, payloads)
    ]
    client.upsert(collection_name=name, points=points)


def search(
    query_vector: list[float],
    limit: int = 5,
    collection_name: str | None = None,
) -> list[dict[str, Any]]:
    settings = get_settings()
    name = collection_name or settings.qdrant_collection
    client = get_client()
    results = client.search(collection_name=name, query_vector=query_vector, limit=limit)
    return [
        {"id": str(hit.id), "score": hit.score, **(hit.payload or {})}
        for hit in results
    ]
