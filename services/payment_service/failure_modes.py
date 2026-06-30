"""Thread-safe payment failure mode state."""

import random
import threading
import time
from dataclasses import dataclass, field
from typing import Literal

Mode = Literal["normal", "latency", "errors", "intermittent"]


@dataclass
class FailureModeState:
    mode: Mode = "normal"
    latency_ms: int = 0
    error_rate: float = 0.0
    _rng: random.Random = field(default_factory=lambda: random.Random(42))
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def set_mode(
        self,
        mode: Mode,
        latency_ms: int = 0,
        error_rate: float = 0.0,
        seed: int | None = None,
    ) -> None:
        with self._lock:
            self.mode = mode
            self.latency_ms = latency_ms
            self.error_rate = error_rate
            if seed is not None:
                self._rng = random.Random(seed)

    def get_state(self) -> dict:
        with self._lock:
            return {
                "mode": self.mode,
                "latency_ms": self.latency_ms,
                "error_rate": self.error_rate,
            }

    def process(self) -> tuple[bool, str, float]:
        """Returns (success, failure_reason, sleep_ms)."""
        with self._lock:
            mode = self.mode
            latency = self.latency_ms
            error_rate = self.error_rate
            rng = self._rng

        sleep_ms = 0.0
        if mode == "normal":
            sleep_ms = rng.uniform(20, 80)
            time.sleep(sleep_ms / 1000)
            return True, "", sleep_ms

        if mode == "latency":
            sleep_ms = float(latency)
            time.sleep(sleep_ms / 1000)
            if sleep_ms > 1500:
                return False, "provider_timeout", sleep_ms
            return True, "", sleep_ms

        if mode == "errors":
            sleep_ms = rng.uniform(20, 60)
            time.sleep(sleep_ms / 1000)
            if rng.random() < error_rate:
                return False, "provider_error", sleep_ms
            return True, "", sleep_ms

        if mode == "intermittent":
            sleep_ms = float(latency) if rng.random() < 0.5 else rng.uniform(50, 150)
            time.sleep(sleep_ms / 1000)
            if rng.random() < error_rate:
                return False, "provider_timeout" if sleep_ms > 800 else "provider_error", sleep_ms
            if sleep_ms > 1500:
                return False, "provider_timeout", sleep_ms
            return True, "", sleep_ms

        return True, "", 0.0


failure_state = FailureModeState()
