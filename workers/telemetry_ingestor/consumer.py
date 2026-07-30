"""Kafka consumer for telemetry ingestion."""

import asyncio
import json
import logging
import signal
from typing import Any

from aiokafka import AIOKafkaConsumer, AIOKafkaProducer

from obs_platform.telemetry.kafka_publisher import TOPIC_DEADLETTER
from workers.telemetry_ingestor.clickhouse_writer import (
    write_logs,
    write_metrics,
    write_requests,
    write_spans,
)
from workers.telemetry_ingestor.config import IngestorSettings

logger = logging.getLogger(__name__)

TOPICS = ["telemetry.logs", "telemetry.requests", "telemetry.spans", "telemetry.metrics"]


class TelemetryIngestor:
    def __init__(self, settings: IngestorSettings | None = None):
        self.settings = settings or IngestorSettings()
        self._running = True
        self._log_buffer: list[dict[str, Any]] = []
        self._req_buffer: list[dict[str, Any]] = []
        self._span_buffer: list[dict[str, Any]] = []
        self._metric_buffer: list[dict[str, Any]] = []
        self._consumer: AIOKafkaConsumer | None = None
        self._dl_producer: AIOKafkaProducer | None = None

    async def start(self) -> None:
        logger.info("Starting telemetry ingestor...")
        for attempt in range(10):
            try:
                self._consumer = AIOKafkaConsumer(
                    *TOPICS,
                    bootstrap_servers=self.settings.redpanda_bootstrap_servers,
                    group_id="telemetry-ingestor",
                    auto_offset_reset="earliest",
                    enable_auto_commit=True,
                )
                await self._consumer.start()
                self._dl_producer = AIOKafkaProducer(
                    bootstrap_servers=self.settings.redpanda_bootstrap_servers,
                    value_serializer=lambda v: json.dumps(v).encode(),
                )
                await self._dl_producer.start()
                logger.info("Connected to Kafka, consuming topics: %s", TOPICS)
                break
            except Exception as exc:
                logger.warning("Kafka connect attempt %d: %s", attempt + 1, exc)
                await asyncio.sleep(2)

        if self._consumer is None:
            raise RuntimeError("Could not connect to Kafka")

        flush_task = asyncio.create_task(self._flush_loop())
        try:
            async for msg in self._consumer:
                if not self._running:
                    break
                await self._handle_message(msg.topic, msg.value)
        finally:
            flush_task.cancel()
            await self._flush_all()
            await self._consumer.stop()
            if self._dl_producer:
                await self._dl_producer.stop()

    async def _handle_message(self, topic: str, raw: bytes) -> None:
        try:
            data = json.loads(raw.decode())
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            logger.warning("Malformed message on %s: %s", topic, exc)
            await self._send_deadletter(raw.decode(errors="replace"), str(exc))
            return

        if topic == "telemetry.logs":
            self._log_buffer.append(data)
        elif topic == "telemetry.requests":
            self._req_buffer.append(data)
        elif topic == "telemetry.spans":
            self._span_buffer.append(data)
        elif topic == "telemetry.metrics":
            self._metric_buffer.append(data)

        total = (
            len(self._log_buffer) + len(self._req_buffer)
            + len(self._span_buffer) + len(self._metric_buffer)
        )
        if total >= self.settings.telemetry_batch_size:
            await self._flush_all()

    async def _flush_loop(self) -> None:
        while self._running:
            await asyncio.sleep(self.settings.telemetry_flush_interval_seconds)
            await self._flush_all()

    async def _flush_all(self) -> None:
        logs, reqs, spans, metrics = (
            self._log_buffer, self._req_buffer, self._span_buffer, self._metric_buffer,
        )
        self._log_buffer, self._req_buffer, self._span_buffer, self._metric_buffer = (
            [], [], [], [],
        )
        try:
            if logs:
                await asyncio.to_thread(write_logs, logs)
                logger.info("Flushed %d log events", len(logs))
            if reqs:
                await asyncio.to_thread(write_requests, reqs)
                logger.info("Flushed %d request events", len(reqs))
            if spans:
                await asyncio.to_thread(write_spans, spans)
                logger.info("Flushed %d span events", len(spans))
            if metrics:
                await asyncio.to_thread(write_metrics, metrics)
                logger.info("Flushed %d metric events", len(metrics))
        except Exception as exc:
            logger.error("ClickHouse write failed: %s", exc)

    async def _send_deadletter(self, raw: str, error: str) -> None:
        if self._dl_producer:
            try:
                await self._dl_producer.send_and_wait(TOPIC_DEADLETTER, {"raw": raw, "error": error})
            except Exception as exc:
                logger.error("Dead letter publish failed: %s", exc)

    def stop(self) -> None:
        self._running = False


async def run_ingestor() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    ingestor = TelemetryIngestor()
    loop = asyncio.get_event_loop()

    def _shutdown(*_):
        logger.info("Shutdown signal received")
        ingestor.stop()

    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, _shutdown)

    await ingestor.start()
