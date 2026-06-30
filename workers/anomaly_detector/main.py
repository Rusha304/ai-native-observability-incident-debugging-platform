"""Anomaly detector worker entry point."""

import asyncio
import json
import logging
import signal

from aiokafka import AIOKafkaProducer

from obs_platform.config import get_settings
from obs_platform.telemetry.kafka_publisher import TOPIC_ANOMALIES
from workers.anomaly_detector.config import AnomalySettings
from workers.anomaly_detector.detector import detect_anomalies

logger = logging.getLogger(__name__)


async def run_detector() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    settings = AnomalySettings()
    running = True

    producer: AIOKafkaProducer | None = None
    try:
        producer = AIOKafkaProducer(
            bootstrap_servers=settings.redpanda_bootstrap_servers,
            value_serializer=lambda v: json.dumps(v, default=str).encode(),
        )
        await producer.start()
    except Exception as exc:
        logger.warning("Could not start Kafka producer for anomalies: %s", exc)

    def _shutdown(*_):
        nonlocal running
        running = False

    loop = asyncio.get_event_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, _shutdown)

    logger.info("Anomaly detector started (interval=%ds)", settings.anomaly_detection_interval_seconds)

    while running:
        try:
            anomalies = await asyncio.to_thread(detect_anomalies, settings)
            if anomalies:
                logger.info("Detected %d anomalies", len(anomalies))
                if producer:
                    for anom in anomalies:
                        await producer.send_and_wait(TOPIC_ANOMALIES, anom)
        except Exception as exc:
            logger.error("Detection cycle failed: %s", exc)

        await asyncio.sleep(settings.anomaly_detection_interval_seconds)

    if producer:
        await producer.stop()
    logger.info("Anomaly detector stopped")


def main():
    asyncio.run(run_detector())


if __name__ == "__main__":
    main()
