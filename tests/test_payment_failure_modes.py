"""Tests for payment failure modes."""

from unittest.mock import patch

import pytest

from services.payment_service.failure_modes import FailureModeState


@pytest.fixture
def state():
    return FailureModeState()


@pytest.fixture(autouse=True)
def _no_sleep():
    with patch("services.payment_service.failure_modes.time.sleep"):
        yield


def test_normal_mode_returns_success(state):
    state.set_mode("normal", seed=42)
    success, reason, sleep_ms = state.process()
    assert success is True
    assert reason == ""
    assert sleep_ms > 0


def test_latency_mode_applies_delay(state):
    state.set_mode("latency", latency_ms=500, seed=42)
    success, reason, sleep_ms = state.process()
    assert success is True
    assert sleep_ms == 500


def test_latency_mode_timeout_at_high_latency(state):
    state.set_mode("latency", latency_ms=2000, seed=42)
    success, reason, _ = state.process()
    assert success is False
    assert reason == "provider_timeout"


def test_errors_mode_high_failure_rate(state):
    state.set_mode("errors", error_rate=0.75, seed=42)
    results = [state.process()[0] for _ in range(100)]
    failure_rate = 1 - sum(results) / len(results)
    assert failure_rate > 0.5


def test_intermittent_mode_mixes_latency_and_errors(state):
    state.set_mode("intermittent", latency_ms=1000, error_rate=0.30, seed=42)
    outcomes = [state.process() for _ in range(50)]
    failures = [o for o in outcomes if not o[0]]
    assert len(failures) > 0
    assert any(o[2] >= 500 for o in outcomes)
