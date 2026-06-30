#!/usr/bin/env python3
"""Generate order traffic against order-service."""

import argparse
import asyncio
import statistics
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from obs_platform.config import get_settings

settings = get_settings()


async def create_order(client: httpx.AsyncClient, sem: asyncio.Semaphore) -> tuple[bool, float]:
    async with sem:
        payload = {
            "user_id": f"user_{int(time.time() * 1000) % 10000}",
            "amount": 149.99,
            "currency": "USD",
            "items": [{"sku": "sku_1", "quantity": 2}],
        }
        start = time.perf_counter()
        try:
            resp = await client.post(f"{settings.order_service_url}/orders", json=payload)
            latency = (time.perf_counter() - start) * 1000
            return resp.status_code == 200 and resp.json().get("status") == "paid", latency
        except Exception:
            return False, (time.perf_counter() - start) * 1000


async def run(count: int, concurrency: int, delay: float) -> None:
    sem = asyncio.Semaphore(concurrency)
    latencies: list[float] = []
    successes = failures = 0

    async with httpx.AsyncClient(timeout=settings.downstream_http_timeout_seconds + 5) as client:
        for i in range(count):
            ok, lat = await create_order(client, sem)
            latencies.append(lat)
            if ok:
                successes += 1
            else:
                failures += 1
            if delay > 0 and i < count - 1:
                await asyncio.sleep(delay)

    latencies.sort()
    p50 = statistics.median(latencies) if latencies else 0
    p95 = latencies[int(len(latencies) * 0.95)] if latencies else 0
    error_rate = failures / count if count else 0

    print(f"Total requests: {count}")
    print(f"Successes:      {successes}")
    print(f"Failures:       {failures}")
    print(f"P50 latency:    {p50:.0f}ms")
    print(f"P95 latency:    {p95:.0f}ms")
    print(f"Error rate:     {error_rate:.1%}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=settings.traffic_default_count)
    parser.add_argument("--concurrency", type=int, default=settings.traffic_default_concurrency)
    parser.add_argument("--delay", type=float, default=0.05)
    args = parser.parse_args()
    asyncio.run(run(args.count, args.concurrency, args.delay))


if __name__ == "__main__":
    main()
