"""Retry utilities."""

import asyncio
import time
from collections.abc import Callable
from typing import TypeVar

T = TypeVar("T")


def retry_sync(
    fn: Callable[[], T],
    max_attempts: int = 3,
    delay: float = 0.5,
    exceptions: tuple[type[Exception], ...] = (Exception,),
) -> T:
    last_exc: Exception | None = None
    for attempt in range(max_attempts):
        try:
            return fn()
        except exceptions as exc:
            last_exc = exc
            if attempt < max_attempts - 1:
                time.sleep(delay * (attempt + 1))
    raise last_exc  # type: ignore[misc]


async def retry_async(
    fn: Callable[[], T],
    max_attempts: int = 3,
    delay: float = 0.5,
    exceptions: tuple[type[Exception], ...] = (Exception,),
) -> T:
    last_exc: Exception | None = None
    for attempt in range(max_attempts):
        try:
            result = fn()
            if asyncio.iscoroutine(result):
                return await result  # type: ignore[return-value]
            return result  # type: ignore[return-value]
        except exceptions as exc:
            last_exc = exc
            if attempt < max_attempts - 1:
                await asyncio.sleep(delay * (attempt + 1))
    raise last_exc  # type: ignore[misc]
