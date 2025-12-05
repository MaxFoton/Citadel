"""Tests for the sentiment analyzer service."""

from __future__ import annotations

import unittest

from sentiment.analyzer import SentimentAnalyzer
from sentiment.config import AppConfig
from sentiment.models import SentimentLabel


class SentimentAnalyzerTests(unittest.TestCase):
    """Validate sentiment scoring."""

    def setUp(self) -> None:
        self.config = AppConfig(
            database_url="sqlite:///tmp/test.db",
            twitter_bearer_token="token",
            reddit_client_id="client",
            reddit_client_secret="secret",
            sources=[],
        )
        self.analyzer = SentimentAnalyzer(self.config)

    def test_positive_sentiment(self) -> None:
        result = self.analyzer.analyze("This is a great and awesome day")
        self.assertEqual(result.label, SentimentLabel.POSITIVE)

    def test_negative_sentiment(self) -> None:
        result = self.analyzer.analyze("This is a bad and terrible idea")
        self.assertEqual(result.label, SentimentLabel.NEGATIVE)

    def test_neutral_sentiment(self) -> None:
        result = self.analyzer.analyze("The sky is blue")
        self.assertEqual(result.label, SentimentLabel.NEUTRAL)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
