#!/usr/bin/env python3
"""Build a labeled incident-text dataset for the failure-type classifier.

Real labeled incidents are scarce in a demo platform, so the dataset is
synthesized from templates that mirror what the assistant actually sees at
inference time: the operator's question concatenated with anomaly
descriptions and error-log lines pulled from ClickHouse. Templates are
parameterized (service names, latency values, rates, symptoms) and split
into disjoint train/val template pools so validation measures generalization
to unseen phrasings rather than memorization.

Usage:
    python ml/classifier/make_dataset.py
    python ml/classifier/make_dataset.py --per-label 400 --out ml/classifier/data
"""

import argparse
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from ml.classifier import LABELS

SERVICES = ["payment-service", "order-service", "notification-service"]

QUESTIONS = [
    "why is checkout slow?",
    "what is going on with orders?",
    "are we having an incident?",
    "why are users complaining?",
    "what broke in the last 15 minutes?",
    "investigate the current alerts",
    "",
]

TEMPLATES = {
    "latency_spike": [
        "{svc} p95 latency {p95}ms exceeds 2.5x baseline {base}ms. "
        "slow request POST /payments latency {p95}ms. checkout took {p95}ms.",
        "requests to {svc} are timing out after {p95}ms. payment.provider_timeout "
        "Payment failed: provider_timeout. order.payment_failed Payment request timed out.",
        "grafana shows p99 for {svc} climbing from {base}ms to {p95}ms over ten minutes. "
        "no error rate change. downstream spans slow.",
        "sustained high latency on {svc}: quantile 0.95 at {p95}ms for the last {mins} minutes, "
        "traffic volume normal.",
        "slow downstream dependency: {n} spans over 1500ms, avg {p95}ms, all calling {svc}.",
    ],
    "error_burst": [
        "{svc} error rate {rate}% exceeds baseline 2%. payment.failed Payment failed: "
        "provider_error. order.payment_failed Payment failed: provider_error.",
        "sudden burst of 5xx from {svc}: {n} errors in {mins} minutes. latency unchanged. "
        "http.request POST /payments 500.",
        "{svc} failure rate jumped to {rate}% while p95 stayed near {base}ms. "
        "provider_error on most requests.",
        "alert: order failures spiking. {n} order.payment_failed events, payment provider "
        "returning errors on nearly every call.",
        "error_rate_increase detected for {svc}: current {rate}% vs baseline 1.8%.",
    ],
    "intermittent_fault": [
        "{svc} flapping: short bursts of provider_timeout then healthy again. "
        "{n} anomalies in the last hour, each lasting under 3 minutes.",
        "intermittent failures on {svc} — some requests take {p95}ms, others {base}ms, "
        "errors come and go. hard to reproduce.",
        "sporadic payment.provider_timeout and payment.failed events mixed with successes; "
        "error rate oscillating between 2% and {rate}%.",
        "on-and-off latency blips on {svc}: 1-2 minute spikes to {p95}ms roughly every "
        "{mins} minutes, self-recovering.",
        "users report checkout randomly failing then working on retry. telemetry shows "
        "alternating healthy and degraded minutes for {svc}.",
    ],
    "ingestion_lag": [
        "clickhouse has no recent rows: only {n} request events in last 5 minutes, "
        "missing_telemetry anomaly fired. services look healthy.",
        "redpanda consumer group telemetry-ingestor lag {lag} and climbing. dashboards "
        "stale by {mins} minutes.",
        "grafana panels flat since {mins} minutes ago but services respond fine — "
        "telemetry pipeline behind, ingestor batches slow to flush.",
        "ingestion delay: logs written to kafka but SELECT count() FROM request_events "
        "shows nothing after the last {mins} minutes.",
        "telemetry-ingestor falling behind: insert batches taking seconds, consumer lag "
        "{lag} messages on telemetry.requests.",
    ],
    "notification_backlog": [
        "notification-service backlog growing: {n} order.notification_failed events, "
        "orders still completing payment successfully.",
        "notifications delayed by {mins} minutes. notification.failed rate {rate}% while "
        "checkout path is healthy.",
        "users not receiving order confirmation emails. notification-service queue depth "
        "rising, payment and order services normal.",
        "notification_backlog: sends failing with rate limit from provider, {n} failures "
        "in the last {mins} minutes, no order failures.",
        "order.notification_failed spike — {n} events — but zero order.payment_failed. "
        "downstream email provider degraded.",
    ],
}


def render(template: str, rng: random.Random) -> str:
    return template.format(
        svc=rng.choice(SERVICES),
        p95=rng.randint(800, 4500),
        base=rng.randint(80, 220),
        rate=rng.randint(15, 85),
        mins=rng.choice([5, 10, 15, 20, 30]),
        n=rng.randint(4, 60),
        lag=rng.randint(2000, 90000),
    )


def build_split(label: str, templates: list[str], count: int, rng: random.Random) -> list[dict]:
    rows = []
    for _ in range(count):
        text = render(rng.choice(templates), rng)
        question = rng.choice(QUESTIONS)
        if question:
            text = f"{question} {text}"
        rows.append({"text": text, "label": label})
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--per-label", type=int, default=300)
    parser.add_argument("--val-fraction", type=float, default=0.2)
    parser.add_argument("--seed", type=int, default=13)
    parser.add_argument("--out", type=Path, default=ROOT / "ml" / "classifier" / "data")
    args = parser.parse_args()

    rng = random.Random(args.seed)
    args.out.mkdir(parents=True, exist_ok=True)

    train_rows: list[dict] = []
    val_rows: list[dict] = []
    val_count = int(args.per_label * args.val_fraction)

    for label in LABELS:
        templates = TEMPLATES[label]
        # Hold out one template per label so validation sees unseen phrasing.
        val_templates = [templates[-1]]
        train_templates = templates[:-1]
        train_rows.extend(build_split(label, train_templates, args.per_label - val_count, rng))
        val_rows.extend(build_split(label, val_templates, val_count, rng))

    rng.shuffle(train_rows)
    rng.shuffle(val_rows)

    for name, rows in (("train", train_rows), ("val", val_rows)):
        path = args.out / f"{name}.jsonl"
        with path.open("w") as fh:
            for row in rows:
                fh.write(json.dumps(row) + "\n")
        print(f"wrote {len(rows)} rows to {path}")


if __name__ == "__main__":
    main()
