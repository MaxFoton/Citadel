"""Base fetcher definition."""

from __future__ import annotations

import asyncio
import json
import logging
import urllib.error
import urllib.parse
import urllib.request
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Dict, List, Mapping, Optional

from ..config import AppConfig
from ..exceptions import APIFetchError
from ..models import SocialPost
from ..rate_limiter import AsyncRateLimiter
from ..retry import execute_with_retry


class BaseFetcher(ABC):
    """Common functionality for remote data fetchers."""

    def __init__(self, config: AppConfig, logger: logging.Logger | None = None) -> None:
        self.config = config
        self.logger = logger or logging.getLogger(self.__class__.__name__)
        self.rate_limiter = AsyncRateLimiter(
            config.rate_limit_per_minute,
            config.rate_limit_period,
        )

    @abstractmethod
    async def fetch(self, query: str, limit: int) -> List[SocialPost]:
        """Fetch posts for the given query."""

    async def _request(self, url: str, params: Mapping[str, Any], headers: Mapping[str, str]) -> Dict[str, Any]:
        """Execute an HTTP GET request with retry and rate limiting."""

        await self.rate_limiter.acquire()

        async def _call() -> Dict[str, Any]:
            return await asyncio.to_thread(self._perform_request, url, params, headers)

        return await execute_with_retry(
            _call,
            max_attempts=self.config.max_retries,
            backoff_factor=self.config.retry_backoff_factor,
            retry_exceptions=(APIFetchError, urllib.error.URLError, urllib.error.HTTPError, ConnectionError),
            logger=self.logger,
            base_delay=1.0,
        )

    def _perform_request(
        self,
        url: str,
        params: Mapping[str, Any],
        headers: Mapping[str, str],
    ) -> Dict[str, Any]:
        """Perform an HTTP GET request synchronously."""

        try:
            query = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
            delimiter = "?" if "?" not in url else "&"
            target = f"{url}{delimiter}{query}" if query else url
            request = urllib.request.Request(target, headers=headers)
            with urllib.request.urlopen(request, timeout=self.config.request_timeout) as response:
                payload = response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:  # pragma: no cover - network errors
            raise APIFetchError(f"HTTP error {exc.code}: {exc.reason}") from exc
        except urllib.error.URLError as exc:  # pragma: no cover - network errors
            raise APIFetchError(f"Network error: {exc.reason}") from exc

        try:
            return json.loads(payload)
        except json.JSONDecodeError as exc:
            raise APIFetchError("API response was not valid JSON") from exc

    @staticmethod
    def _parse_timestamp(value: str | None) -> Optional[datetime]:
        if not value:
            return None
        normalized = value.replace("Z", "+00:00")
        return datetime.fromisoformat(normalized)

    @staticmethod
    def _validate_keys(payload: Mapping[str, Any], required_keys: List[str]) -> None:
        missing = [key for key in required_keys if key not in payload]
        if missing:
            raise APIFetchError(f"API response missing keys: {', '.join(missing)}")
