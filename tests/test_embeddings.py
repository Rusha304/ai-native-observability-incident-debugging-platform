"""Tests for local hash embeddings and runbook retrieval."""

from obs_platform.utils.embeddings import embed_text, tokenize


def test_tokenize_lowercases():
    tokens = tokenize("Payment Provider TIMEOUT")
    assert "payment" in tokens
    assert "provider" in tokens
    assert "timeout" in tokens


def test_embed_produces_normalized_vector():
    vec = embed_text("payment provider timeout debugging")
    assert len(vec) == 384
    import math
    norm = math.sqrt(sum(v * v for v in vec))
    assert abs(norm - 1.0) < 0.01 or norm == 0


def test_payment_timeout_query_matches_runbook():
    from pathlib import Path

    ROOT = Path(__file__).resolve().parents[1]
    runbooks_dir = ROOT / "runbooks"
    files = list(runbooks_dir.glob("*.md"))
    assert len(files) >= 6

    query_vec = embed_text("payment provider timeout checkout slow")
    best_file = None
    best_score = -1.0
    for path in files:
        content = path.read_text()
        doc_vec = embed_text(content)
        score = sum(a * b for a, b in zip(query_vec, doc_vec))
        if score > best_score:
            best_score = score
            best_file = path.name

    assert best_file == "payment_provider_timeout.md"
