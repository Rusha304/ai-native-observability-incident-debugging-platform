"""Tests for order service flow with mocked downstream services."""

from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from services.order_service.main import app


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.mark.asyncio
async def test_successful_order_includes_trace_id(client):
    with patch("services.order_service.main.call_payment", new_callable=AsyncMock) as mock_pay, \
         patch("services.order_service.main.call_notification", new_callable=AsyncMock) as mock_notif:
        mock_pay.return_value = (
            {"payment_id": "pay_123", "status": "succeeded", "trace_id": "t1"},
            200,
        )
        mock_notif.return_value = ({"status": "sent"}, 200)

        resp = await client.post("/orders", json={
            "user_id": "u1", "amount": 99.99, "currency": "USD",
            "items": [{"sku": "s1", "quantity": 1}],
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "paid"
        assert "trace_id" in data
        mock_notif.assert_called_once()


@pytest.mark.asyncio
async def test_failed_payment_handled_gracefully(client):
    with patch("services.order_service.main.call_payment", new_callable=AsyncMock) as mock_pay:
        mock_pay.return_value = (
            {"payment_id": "pay_fail", "status": "failed", "failure_reason": "provider_timeout"},
            200,
        )
        resp = await client.post("/orders", json={
            "user_id": "u1", "amount": 99.99, "currency": "USD",
            "items": [{"sku": "s1", "quantity": 1}],
        })
        data = resp.json()
        assert data["status"] == "failed"
        assert data["failure_reason"] == "provider_timeout"
        assert "trace_id" in data
