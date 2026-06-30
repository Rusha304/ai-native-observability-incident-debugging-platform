#!/usr/bin/env python3
"""End-to-end smoke test for the observability platform."""

import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from obs_platform.config import get_settings

settings = get_settings()
PASS = 0
FAIL = 0


def check(name: str, ok: bool, detail: str = ""):
    global PASS, FAIL
    if ok:
        PASS += 1
        print(f"  PASS  {name}" + (f" — {detail}" if detail else ""))
    else:
        FAIL += 1
        print(f"  FAIL  {name}" + (f" — {detail}" if detail else ""))


def main():
    print("Smoke Test — Observability Platform\n")

    print("[Infrastructure]")
    for name, url in [
        ("ClickHouse", "http://localhost:8123/ping"),
        ("Prometheus", f"{settings.prometheus_url}/-/healthy"),
        ("Qdrant", f"{settings.qdrant_url}/readyz"),
    ]:
        try:
            r = httpx.get(url, timeout=5)
            check(name, r.status_code == 200)
        except Exception as exc:
            check(name, False, str(exc))

    print("\n[Services]")
    for name, url in [
        ("order-service", f"{settings.order_service_url}/health"),
        ("payment-service", f"{settings.payment_service_url}/health"),
        ("notification-service", f"{settings.notification_service_url}/health"),
        ("incident-assistant", f"{settings.incident_assistant_url}/health"),
    ]:
        try:
            r = httpx.get(url, timeout=5)
            check(name, r.status_code == 200 and r.json().get("status") == "healthy")
        except Exception as exc:
            check(name, False, str(exc))

    print("\n[Order Flow]")
    try:
        r = httpx.post(
            f"{settings.order_service_url}/orders",
            json={"user_id": "smoke_user", "amount": 49.99, "currency": "USD", "items": [{"sku": "s1", "quantity": 1}]},
            timeout=10,
        )
        data = r.json()
        check("create order", r.status_code == 200, f"status={data.get('status')}, trace_id={data.get('trace_id', '')[:8]}...")
    except Exception as exc:
        check("create order", False, str(exc))

    print("\n[Assistant]")
    time.sleep(3)
    try:
        r = httpx.post(
            f"{settings.incident_assistant_url}/ask",
            json={"question": "Why is checkout slow?", "time_window_minutes": 15},
            timeout=15,
        )
        answer = r.json()
        check("ask assistant", r.status_code == 200 and "suspected_root_cause" in answer,
              f"confidence={answer.get('confidence', 0):.0%}")
    except Exception as exc:
        check("ask assistant", False, str(exc))

    print(f"\nResults: {PASS} passed, {FAIL} failed")
    sys.exit(0 if FAIL == 0 else 1)


if __name__ == "__main__":
    main()
