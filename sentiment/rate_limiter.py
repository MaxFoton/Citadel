"""Simple asynchronous rate limiter implementation."""

from __future__ import annotations

import asyncio
import time
from collections import deque

from .exceptions import RateLimitError


class AsyncRateLimiter:
    """Token bucket style async rate limiter."""

    def __init__(self, max_calls: int, period: float) -> None:
        self._max_calls = max_calls
        self._period = period
        self._calls = deque[float]()
        self._lock = asyncio.Lock()

    async def acquire(self) -> None:
        """Acquire permission to perform an operation respecting the rate limit."""

        while True:
            async with self._lock:
                now = time.monotonic()
                while self._calls and now - self._calls[0] > self._period:
                    self._calls.popleft()

                if len(self._calls) < self._max_calls:
                    self._calls.append(now)
                    return

                sleep_for = self._period - (now - self._calls[0])
                if sleep_for > self._period * 2:
                    raise RateLimitError("Rate limiter queue overflowed")
            await asyncio.sleep(max(0.0, sleep_for))
