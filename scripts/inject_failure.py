#!/usr/bin/env python3
"""Inject payment-service failure modes."""

import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from obs_platform.config import get_settings

MODES = {
    "latency": {"mode": "latency", "latency_ms": 2000},
    "errors": {"mode": "errors", "error_rate": 0.75},
    "intermittent": {"mode": "intermittent", "latency_ms": 1000, "error_rate": 0.30},
    "normal": {"mode": "normal"},
}


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "latency"
    payload = MODES.get(mode, MODES["latency"])
    settings = get_settings()

    resp = httpx.post(
        f"{settings.payment_service_url}/admin/failure-mode",
        json=payload,
        timeout=5,
    )
    resp.raise_for_status()
    print(f"Failure mode set: {resp.json()}")


if __name__ == "__main__":
    main()
