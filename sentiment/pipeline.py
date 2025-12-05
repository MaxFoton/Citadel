"""Sentiment pipeline orchestration."""

from __future__ import annotations

import asyncio
import logging
from typing import Iterable, List, Sequence

from .analyzer import SentimentAnalyzer
from .config import AppConfig
from .exceptions import DatabaseError, ValidationError
from .exporter import DataExporter
from .metrics import MetricsTracker
from .models import PipelineResult, SocialPost
from .repository import DataRepository
from .sanitizer import chunk_items, validate_post
from .fetchers.base import BaseFetcher


class SentimentPipeline:
    """Coordinates fetching, analyzing, and persisting social posts."""

    def __init__(
        self,
        *,
        config: AppConfig,
        repository: DataRepository,
        analyzer: SentimentAnalyzer,
        fetchers: Sequence[BaseFetcher],
        exporter: DataExporter,
        metrics: MetricsTracker,
        logger: logging.Logger | None = None,
    ) -> None:
        self.config = config
        self.repository = repository
        self.analyzer = analyzer
        self.fetchers = list(fetchers)
        self.exporter = exporter
        self.metrics = metrics
        self.logger = logger or logging.getLogger(self.__class__.__name__)
        self._semaphore = asyncio.Semaphore(config.concurrency)

    async def run(
        self,
        *,
        query: str,
        limit: int,
        sentiment_filter: Sequence[str] | None = None,
        sort_by: str = "created_at",
        descending: bool = False,
        export: bool = False,
    ) -> PipelineResult:
        """Execute the sentiment ingestion pipeline."""

        fetched_posts = await self._gather_posts(query=query, limit=limit)
        await self._process_posts(fetched_posts)

        posts = self.repository.fetch_posts(
            sentiment_filter=sentiment_filter,
            sort_by=sort_by,
            descending=descending,
        )
        if export:
            filename = "sentiment_results"
            self.exporter.export(posts, filename=filename, fmt=self.config.export_format)

        self.metrics.export(self.config.metrics_export_path)
        return PipelineResult(posts=posts, metrics=self.metrics.as_dict())

    async def _gather_posts(self, *, query: str, limit: int) -> List[SocialPost]:
        tasks = [self._fetch_with_guard(fetcher, query, limit) for fetcher in self.fetchers]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        posts: list[SocialPost] = []
        for result in results:
            if isinstance(result, Exception):
                self.metrics.record_failure()
                self.logger.error("Fetcher failed", exc_info=result)
                continue
            posts.extend(result)
        return posts

    async def _fetch_with_guard(
        self,
        fetcher: BaseFetcher,
        query: str,
        limit: int,
    ) -> List[SocialPost]:
        async with self._semaphore:
            return await asyncio.wait_for(
                fetcher.fetch(query, limit),
                timeout=self.config.fetch_timeout,
            )

    async def _process_posts(self, posts: Sequence[SocialPost]) -> None:
        total = len(posts)
        if total == 0:
            self.logger.info("No posts returned by fetchers")
            return

        processed = 0
        for chunk in chunk_items(posts, self.config.batch_size):
            await asyncio.gather(*(self._process_single(post) for post in chunk))
            processed += len(chunk)
            self.logger.info("Processed %s/%s posts", processed, total)

    async def _process_single(self, post: SocialPost) -> None:
        try:
            validated = validate_post(post, self.config.timezone)
            sentiment = self.analyzer.analyze(validated.text)
            validated.sentiment = sentiment
            inserted = await asyncio.to_thread(self.repository.insert_post, validated)
            if inserted:
                self.metrics.record_sentiment(sentiment.label.value)
            else:
                self.metrics.record_duplicate()
        except ValidationError as exc:
            self.metrics.record_failure()
            self.logger.warning("Validation failed: %s", exc)
        except DatabaseError as exc:
            self.metrics.record_failure()
            self.logger.error("Database error: %s", exc)
        except Exception as exc:  # pragma: no cover - safeguard
            self.metrics.record_failure()
            self.logger.exception("Unexpected processing error: %s", exc)
