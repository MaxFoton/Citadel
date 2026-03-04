"""Twitter API fetcher."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List

from ..config import AppConfig
from ..exceptions import APIFetchError
from ..models import SocialPost, SocialSource
from ..sanitizer import sanitize_text
from .base import BaseFetcher


class TwitterFetcher(BaseFetcher):
    """Fetches tweets using the Twitter v2 API."""

    API_URL = "https://api.twitter.com/2/tweets/search/recent"

    def __init__(self, config: AppConfig) -> None:
        super().__init__(config)
        if not config.twitter_bearer_token:
            raise APIFetchError("Twitter bearer token is missing")

    async def fetch(self, query: str, limit: int) -> List[SocialPost]:
        params = {
            "query": query,
            "max_results": min(max(limit, 10), 100),
            "tweet.fields": "created_at,author_id,lang"
        }
        headers = {
            "Authorization": f"Bearer {self.config.twitter_bearer_token}",
        }
        response = await self._request(self.API_URL, params, headers)
        self._validate_keys(response, ["data"])
        return [self._build_post(tweet) for tweet in response.get("data", [])]

    def _build_post(self, tweet: Dict[str, Any]) -> SocialPost:
        text = sanitize_text(tweet.get("text", ""))
        created_at = self._parse_timestamp(tweet.get("created_at")) or datetime.utcnow()
        return SocialPost(
            external_id=str(tweet.get("id")),
            text=text,
            author=str(tweet.get("author_id", "unknown")),
            source=SocialSource.TWITTER,
            created_at=created_at,
            url=f"https://twitter.com/i/web/status/{tweet.get('id')}",
            metadata={"raw": tweet},
        )
