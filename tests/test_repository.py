"""Tests for the data repository."""

from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timezone

from sentiment.config import AppConfig
from sentiment.models import SentimentLabel, SentimentResult, SocialPost, SocialSource
from sentiment.repository import DataRepository


class DataRepositoryTests(unittest.TestCase):
    """Validate repository behaviour using sqlite."""

    def setUp(self) -> None:
        self._tmp_dir = tempfile.TemporaryDirectory()
        db_path = f"sqlite:///{self._tmp_dir.name}/test.sqlite3"
        self.config = AppConfig(
            database_url=db_path,
            twitter_bearer_token="token",
            reddit_client_id="client",
            reddit_client_secret="secret",
            sources=[],
        )
        self.repository = DataRepository(self.config)

    def tearDown(self) -> None:
        self.repository.close()
        self._tmp_dir.cleanup()

    def _build_post(self, external_id: str, sentiment_label: SentimentLabel) -> SocialPost:
        post = SocialPost(
            external_id=external_id,
            text="I love testing" if sentiment_label == SentimentLabel.POSITIVE else "I hate bugs",
            author="tester",
            source=SocialSource.TWITTER,
            created_at=datetime.now(tz=timezone.utc),
        )
        post.sentiment = SentimentResult(score=0.9 if sentiment_label == SentimentLabel.POSITIVE else -0.9, label=sentiment_label)
        return post

    def test_insert_and_fetch_posts(self) -> None:
        post = self._build_post("abc", SentimentLabel.POSITIVE)
        self.assertTrue(self.repository.insert_post(post))
        self.assertFalse(self.repository.insert_post(post))  # duplicate
        posts = self.repository.fetch_posts()
        self.assertEqual(len(posts), 1)
        self.assertEqual(posts[0].external_id, "abc")

    def test_fetch_with_sentiment_filter(self) -> None:
        positive = self._build_post("p", SentimentLabel.POSITIVE)
        negative = self._build_post("n", SentimentLabel.NEGATIVE)
        self.repository.insert_post(positive)
        self.repository.insert_post(negative)
        filtered = self.repository.fetch_posts(sentiment_filter=[SentimentLabel.POSITIVE.value])
        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0].external_id, "p")


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
