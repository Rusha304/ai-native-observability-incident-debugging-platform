"""Async Kafka telemetry publisher."""

import asyncio
import json
import logging
from typing import Any

from aiokafka import AIOKafkaProducer

from obs_platform.config import get_settings
from obs_platform.telemetry.event_models import (
    LogEvent,
    MetricEvent,
    RequestEvent,
    SpanEvent,
    event_to_dict,
)

logger = logging.getLogger(__name__)

TOPIC_LOGS = "telemetry.logs"
TOPIC_REQUESTS = "telemetry.requests"
TOPIC_SPANS = "telemetry.spans"
TOPIC_METRICS = "telemetry.metrics"
TOPIC_DEADLETTER = "telemetry.deadletter"
TOPIC_ANOMALIES = "anomaly.events"

_producer: AIOKafkaProducer | None = None
_lock = asyncio.Lock()


async def get_producer() -> AIOKafkaProducer | None:
    global _producer
    async with _lock:
        if _producer is not None:
            return _producer
        settings = get_settings()
        for attempt in range(5):
            try:
                _producer = AIOKafkaProducer(
                    bootstrap_servers=settings.redpanda_bootstrap_servers,
                    value_serializer=lambda v: json.dumps(v, default=str).encode(),
                )
                await _producer.start()
                return _producer
            except Exception as exc:
                logger.warning("Kafka connect attempt %d failed: %s", attempt + 1, exc)
                await asyncio.sleep(1.0 * (attempt + 1))
        logger.error("Could not connect to Kafka broker")
        return None


async def publish(topic: str, payload: dict[str, Any]) -> bool:
    producer = await get_producer()
    if producer is None:
        return False
    try:
        await producer.send_and_wait(topic, payload)
        return True
    except Exception as exc:
        logger.warning("Failed to publish to %s: %s", topic, exc)
        return False


async def publish_log(event: LogEvent) -> bool:
    return await publish(TOPIC_LOGS, event_to_dict(event))


async def publish_request(event: RequestEvent) -> bool:
    return await publish(TOPIC_REQUESTS, event_to_dict(event))


async def publish_span(event: SpanEvent) -> bool:
    return await publish(TOPIC_SPANS, event_to_dict(event))


async def publish_metric(event: MetricEvent) -> bool:
    return await publish(TOPIC_METRICS, event_to_dict(event))


async def publish_deadletter(raw: str, error: str) -> bool:
    return await publish(TOPIC_DEADLETTER, {"raw": raw, "error": error})


async def close_producer() -> None:
    global _producer
    if _producer is not None:
        await _producer.stop()
        _producer = None
