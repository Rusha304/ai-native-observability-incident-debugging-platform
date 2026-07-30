"""Tests for order service flow with mocked downstream services."""

from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient


@asynccontextmanager
async def _noop_lifespan(app):
    yield


@pytest.fixture
async def client():
    # Patch Kafka/OTel before importing the app so lifespan cannot connect.
    with (
        patch("obs_platform.telemetry.kafka_publisher.get_producer", new_callable=AsyncMock) as mock_prod,
        patch("obs_platform.telemetry.kafka_publisher.close_producer", new_callable=AsyncMock),
        patch("obs_platform.telemetry.kafka_publisher.publish_log", new_callable=AsyncMock, return_value=True),
        patch("obs_platform.telemetry.kafka_publisher.publish_request", new_callable=AsyncMock, return_value=True),
        patch("obs_platform.telemetry.kafka_publisher.publish_span", new_callable=AsyncMock, return_value=True),
        patch("obs_platform.telemetry.kafka_publisher.publish_metric", new_callable=AsyncMock, return_value=True),
        patch("obs_platform.telemetry.middleware.publish_log", new_callable=AsyncMock, return_value=True),
        patch("obs_platform.telemetry.middleware.publish_request", new_callable=AsyncMock, return_value=True),
        patch("obs_platform.telemetry.middleware.publish_span", new_callable=AsyncMock, return_value=True),
        patch("obs_platform.telemetry.tracing.setup_tracing"),
        patch("obs_platform.telemetry.logging.setup_logging"),
    ):
        mock_prod.return_value = AsyncMock()
        import services.order_service.main as order_main

        order_main.app.router.lifespan_context = _noop_lifespan
        transport = ASGITransport(app=order_main.app, raise_app_exceptions=True)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            yield ac


@pytest.mark.asyncio
async def test_successful_order_includes_trace_id(client):
    with (
        patch("services.order_service.main.call_payment", new_callable=AsyncMock) as mock_pay,
        patch("services.order_service.main.call_notification", new_callable=AsyncMock) as mock_notif,
        patch("services.order_service.main.emit_business_log", new_callable=AsyncMock),
    ):
        mock_pay.return_value = (
            {"payment_id": "pay_123", "status": "succeeded", "trace_id": "t1"},
            200,
        )
        mock_notif.return_value = ({"status": "sent"}, 200)

        resp = await client.post(
            "/orders",
            json={
                "user_id": "u1",
                "amount": 99.99,
                "currency": "USD",
                "items": [{"sku": "s1", "quantity": 1}],
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "paid"
        assert "trace_id" in data
        mock_notif.assert_called_once()


@pytest.mark.asyncio
async def test_failed_payment_handled_gracefully(client):
    with (
        patch("services.order_service.main.call_payment", new_callable=AsyncMock) as mock_pay,
        patch("services.order_service.main.emit_business_log", new_callable=AsyncMock),
    ):
        mock_pay.return_value = (
            {
                "payment_id": "pay_fail",
                "status": "failed",
                "failure_reason": "provider_timeout",
            },
            200,
        )
        resp = await client.post(
            "/orders",
            json={
                "user_id": "u1",
                "amount": 99.99,
                "currency": "USD",
                "items": [{"sku": "s1", "quantity": 1}],
            },
        )
        data = resp.json()
        assert data["status"] == "failed"
        assert data["failure_reason"] == "provider_timeout"
        assert "trace_id" in data
