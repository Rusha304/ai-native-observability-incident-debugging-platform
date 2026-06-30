#!/usr/bin/env python3
"""Reset payment-service to normal mode."""

import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from obs_platform.config import get_settings


def main():
    settings = get_settings()
    resp = httpx.post(
        f"{settings.payment_service_url}/admin/failure-mode",
        json={"mode": "normal"},
        timeout=5,
    )
    resp.raise_for_status()
    print(f"Reset to normal: {resp.json()}")


if __name__ == "__main__":
    main()
