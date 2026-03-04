"""Reddit fetcher implementation."""

from __future__ import annotations

import base64
from datetime import datetime, timezone
from typing import Any, Dict, List

from ..config import AppConfig
from ..exceptions import APIFetchError
from ..models import SocialPost, SocialSource
from ..sanitizer import sanitize_text
from .base import BaseFetcher


class RedditFetcher(BaseFetcher):
    """Fetch posts from Reddit's public search API."""

    API_URL = "https://www.reddit.com/search.json"

    def __init__(self, config: AppConfig) -> None:
        super().__init__(config)
        if not config.reddit_client_id or not config.reddit_client_secret:
            raise APIFetchError("Reddit credentials are missing")

    async def fetch(self, query: str, limit: int) -> List[SocialPost]:
        params = {
            "q": query,
            "limit": min(max(limit, 10), 100),
            "sort": "new",
            "restrict_sr": False,
        }
        headers = {
            "User-Agent": "sentiment-analyzer/1.0",
            "Authorization": f"Basic {self._encode_credentials()}",
        }
        response = await self._request(self.API_URL, params, headers)
        self._validate_keys(response, ["data"])
        children = response["data"].get("children", [])
        return [self._build_post(child.get("data", {})) for child in children]

    def _encode_credentials(self) -> str:
        token = f"{self.config.reddit_client_id}:{self.config.reddit_client_secret}"
        encoded = base64.b64encode(token.encode("utf-8")).decode("ascii")
        return encoded

    def _build_post(self, payload: Dict[str, Any]) -> SocialPost:
        created_utc = payload.get("created_utc")
        created_at = datetime.fromtimestamp(created_utc, tz=timezone.utc) if created_utc else datetime.now(tz=timezone.utc)
        return SocialPost(
            external_id=str(payload.get("id")),
            text=sanitize_text(payload.get("selftext") or payload.get("title", "")),
            author=str(payload.get("author", "unknown")),
            source=SocialSource.REDDIT,
            created_at=created_at,
            url=f"https://www.reddit.com{payload.get('permalink', '')}",
            metadata={"raw": payload},
        )
