"""Async retry helpers."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Tuple, TypeVar

T = TypeVar("T")


async def execute_with_retry(
    operation: Callable[[], Awaitable[T]],
    *,
    max_attempts: int,
    backoff_factor: float,
    retry_exceptions: Tuple[type[BaseException], ...],
    logger: logging.Logger,
    base_delay: float = 1.0,
) -> T:
    """Execute an async callable with exponential backoff."""

    attempt = 0
    while True:
        try:
            return await operation()
        except retry_exceptions as exc:  # type: ignore[arg-type]
            attempt += 1
            if attempt >= max_attempts:
                logger.error("Operation failed after %s attempts", attempt, exc_info=exc)
                raise

            delay = base_delay * (backoff_factor ** (attempt - 1))
            logger.warning(
                "Operation failed with %s. Retrying in %.2fs (attempt %s/%s)",
                exc,
                delay,
                attempt + 1,
                max_attempts,
            )
            await asyncio.sleep(delay)
