"""Application configuration management."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import List

from .exceptions import ConfigurationError


@dataclass(slots=True)
class AppConfig:
    """Runtime configuration for the sentiment pipeline."""

    database_url: str
    twitter_bearer_token: str | None = None
    reddit_client_id: str | None = None
    reddit_client_secret: str | None = None
    request_timeout: float = 10.0
    fetch_timeout: float = 15.0
    max_retries: int = 3
    retry_backoff_factor: float = 2.0
    rate_limit_per_minute: int = 60
    rate_limit_period: float = 60.0
    batch_size: int = 25
    concurrency: int = 5
    export_path: str = "exports"
    export_format: str = "json"
    metrics_export_path: str = "metrics.json"
    min_pool_size: int = 1
    max_pool_size: int = 5
    schema_version: int = 1
    timezone: str = "UTC"
    duplicate_window_minutes: int = 120
    sentiment_positive_threshold: float = 0.2
    sentiment_negative_threshold: float = -0.2
    sources: List[str] = field(default_factory=lambda: ["twitter", "reddit"])

    def __post_init__(self) -> None:
        """Normalize configured sources."""

        self.sources = [source.strip().lower() for source in self.sources if source.strip()]

    @classmethod
    def from_env(cls) -> "AppConfig":
        """Build the configuration from environment variables."""

        env = os.environ
        sources = env.get("SENTIMENT_SOURCES")
        parsed_sources = (
            [src.strip().lower() for src in sources.split(",") if src.strip()]
            if sources
            else ["twitter", "reddit"]
        )

        config = cls(
            database_url=env.get("DATABASE_URL", "").strip(),
            twitter_bearer_token=env.get("TWITTER_BEARER_TOKEN"),
            reddit_client_id=env.get("REDDIT_CLIENT_ID"),
            reddit_client_secret=env.get("REDDIT_CLIENT_SECRET"),
            request_timeout=float(env.get("REQUEST_TIMEOUT", 10.0)),
            fetch_timeout=float(env.get("FETCH_TIMEOUT", 15.0)),
            max_retries=int(env.get("MAX_RETRIES", 3)),
            retry_backoff_factor=float(env.get("RETRY_BACKOFF_FACTOR", 2.0)),
            rate_limit_per_minute=int(env.get("RATE_LIMIT_PER_MINUTE", 60)),
            rate_limit_period=float(env.get("RATE_LIMIT_PERIOD", 60.0)),
            batch_size=int(env.get("BATCH_SIZE", 25)),
            concurrency=int(env.get("CONCURRENCY", 5)),
            export_path=env.get("EXPORT_PATH", "exports"),
            export_format=env.get("EXPORT_FORMAT", "json"),
            metrics_export_path=env.get("METRICS_EXPORT_PATH", "metrics.json"),
            min_pool_size=int(env.get("DB_POOL_MIN", 1)),
            max_pool_size=int(env.get("DB_POOL_MAX", 5)),
            schema_version=int(env.get("SCHEMA_VERSION", 1)),
            timezone=env.get("TIMEZONE", "UTC"),
            duplicate_window_minutes=int(env.get("DUPLICATE_WINDOW_MINUTES", 120)),
            sentiment_positive_threshold=float(env.get("SENTIMENT_POS_THRESHOLD", 0.2)),
            sentiment_negative_threshold=float(env.get("SENTIMENT_NEG_THRESHOLD", -0.2)),
            sources=parsed_sources,
        )
        config.validate()
        return config

    @property
    def enabled_sources(self) -> List[str]:
        """Return sources that can be instantiated with the available secrets."""

        enabled: list[str] = []
        for source in self.sources:
            if source == "twitter" and self.twitter_bearer_token:
                enabled.append(source)
            elif (
                source == "reddit"
                and self.reddit_client_id
                and self.reddit_client_secret
            ):
                enabled.append(source)
        return enabled

    def validate(self) -> None:
        """Validate that the configuration satisfies all prerequisites."""

        missing: list[str] = []
        if not self.database_url:
            missing.append("DATABASE_URL")

        normalized_sources = {source.strip().lower() for source in self.sources}
        if "twitter" in normalized_sources and not self.twitter_bearer_token:
            missing.append("TWITTER_BEARER_TOKEN")
        if "reddit" in normalized_sources:
            if not self.reddit_client_id:
                missing.append("REDDIT_CLIENT_ID")
            if not self.reddit_client_secret:
                missing.append("REDDIT_CLIENT_SECRET")

        if missing:
            raise ConfigurationError(
                "Missing required environment variables: " + ", ".join(sorted(set(missing)))
            )

        if self.max_pool_size < self.min_pool_size:
            raise ConfigurationError("DB_POOL_MAX must be >= DB_POOL_MIN")

        if self.batch_size <= 0:
            raise ConfigurationError("BATCH_SIZE must be a positive integer")

        if not normalized_sources:
            raise ConfigurationError("At least one data source must be specified")
