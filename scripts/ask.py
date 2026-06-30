#!/usr/bin/env python3
"""Ask the incident assistant a question."""

import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from obs_platform.config import get_settings


def main():
    question = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "Why is checkout slow?"
    settings = get_settings()

    resp = httpx.post(
        f"{settings.incident_assistant_url}/ask",
        json={"question": question, "time_window_minutes": 15},
        timeout=15,
    )
    resp.raise_for_status()
    answer = resp.json()

    print(f"\nQuestion: {answer['question']}")
    print(f"Root Cause: {answer['suspected_root_cause']}")
    print(f"Confidence: {answer['confidence']:.0%} | Severity: {answer['severity']}")
    print(f"Summary: {answer['summary']}")
    print(f"Affected: {', '.join(answer.get('affected_services', []))}")
    print("\nEvidence:")
    for ev in answer.get("evidence", []):
        print(f"  [{ev['type']}] {ev.get('message') or ev.get('title', '')} (id={ev['id']})")
    print("\nRecommended Actions:")
    for action in answer.get("recommended_actions", []):
        print(f"  - {action}")


if __name__ == "__main__":
    main()
