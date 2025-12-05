"""Pipeline integration tests."""

from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from sentiment.analyzer import SentimentAnalyzer
from sentiment.config import AppConfig
from sentiment.exporter import DataExporter
from sentiment.metrics import MetricsTracker
from sentiment.models import SocialPost, SocialSource
from sentiment.pipeline import SentimentPipeline
from sentiment.repository import DataRepository
from sentiment.fetchers.base import BaseFetcher


class DummyFetcher(BaseFetcher):
    """Test double returning pre-defined posts."""

    def __init__(self, config: AppConfig, posts: list[SocialPost]):
        super().__init__(config)
        self._posts = posts

    async def fetch(self, query: str, limit: int):
        return self._posts[:limit]


class PipelineTests(unittest.IsolatedAsyncioTestCase):
    """Validate the pipeline end-to-end using sqlite."""

    async def asyncSetUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.export_dir = Path(self.tmp_dir.name) / "exports"
        db_path = f"sqlite:///{self.tmp_dir.name}/pipeline.sqlite3"
        self.config = AppConfig(
            database_url=db_path,
            twitter_bearer_token="token",
            reddit_client_id="client",
            reddit_client_secret="secret",
            sources=[],
            batch_size=2,
        )
        self.repository = DataRepository(self.config)
        self.analyzer = SentimentAnalyzer(self.config)
        self.exporter = DataExporter(self.export_dir)
        self.metrics = MetricsTracker()
        now = datetime.now(tz=timezone.utc)
        posts = [
            SocialPost(
                external_id="1",
                text="I love async pipelines",
                author="alice",
                source=SocialSource.TWITTER,
                created_at=now,
            ),
            SocialPost(
                external_id="2",
                text="I hate slow databases",
                author="bob",
                source=SocialSource.REDDIT,
                created_at=now,
            ),
        ]
        self.fetcher = DummyFetcher(self.config, posts)
        self.pipeline = SentimentPipeline(
            config=self.config,
            repository=self.repository,
            analyzer=self.analyzer,
            fetchers=[self.fetcher],
            exporter=self.exporter,
            metrics=self.metrics,
        )

    async def asyncTearDown(self) -> None:
        self.repository.close()
        self.tmp_dir.cleanup()

    async def test_pipeline_runs_and_persists_posts(self) -> None:
        result = await self.pipeline.run(query="ai", limit=10, export=False)
        self.assertGreaterEqual(result.metrics["posts_processed"], 1)
        posts = self.repository.fetch_posts()
        self.assertEqual(len(posts), 2)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
