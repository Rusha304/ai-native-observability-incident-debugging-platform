#!/usr/bin/env python3
"""Load markdown runbooks into Qdrant with local embeddings."""

import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from obs_platform.config import get_settings
from obs_platform.storage.qdrant import ensure_collection, upsert_documents
from obs_platform.utils.embeddings import embed_text

RUNBOOKS_DIR = ROOT / "runbooks"


def parse_runbook(path: Path) -> dict:
    content = path.read_text(encoding="utf-8")
    title = content.split("\n")[0].lstrip("# ").strip()
    return {
        "title": title,
        "filename": path.name,
        "content": content,
        "snippet": content[:500],
    }


def doc_id(filename: str) -> str:
    return hashlib.md5(filename.encode()).hexdigest()


def main() -> None:
    settings = get_settings()
    ensure_collection(settings.qdrant_collection)

    runbook_files = sorted(RUNBOOKS_DIR.glob("*.md"))
    if not runbook_files:
        print("No runbooks found in", RUNBOOKS_DIR)
        sys.exit(1)

    ids, vectors, payloads = [], [], []
    for path in runbook_files:
        doc = parse_runbook(path)
        text = f"{doc['title']}\n{doc['content']}"
        ids.append(doc_id(path.name))
        vectors.append(embed_text(text))
        payloads.append(doc)

    upsert_documents(ids, vectors, payloads, settings.qdrant_collection)
    print(f"Loaded {len(ids)} runbooks into Qdrant collection '{settings.qdrant_collection}'")


if __name__ == "__main__":
    main()
