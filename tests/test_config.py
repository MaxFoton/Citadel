"""Tests for configuration management."""

from __future__ import annotations

import os
import unittest
from unittest import mock

from sentiment.config import AppConfig
from sentiment.exceptions import ConfigurationError


class AppConfigTests(unittest.TestCase):
    """Validate AppConfig loading and validation."""

    def test_from_env_missing_database_url(self) -> None:
        with mock.patch.dict(os.environ, {
            "TWITTER_BEARER_TOKEN": "token",
            "REDDIT_CLIENT_ID": "client",
            "REDDIT_CLIENT_SECRET": "secret",
        }, clear=True):
            with self.assertRaises(ConfigurationError):
                AppConfig.from_env()

    def test_from_env_success(self) -> None:
        with mock.patch.dict(os.environ, {
            "DATABASE_URL": "sqlite:///tmp/test.db",
            "TWITTER_BEARER_TOKEN": "token",
            "REDDIT_CLIENT_ID": "client",
            "REDDIT_CLIENT_SECRET": "secret",
            "SENTIMENT_SOURCES": "twitter,reddit",
            "REQUEST_TIMEOUT": "5",
            "BATCH_SIZE": "10",
        }, clear=True):
            config = AppConfig.from_env()
            self.assertEqual(config.database_url, "sqlite:///tmp/test.db")
            self.assertEqual(config.batch_size, 10)
            self.assertIn("twitter", config.enabled_sources)
            self.assertIn("reddit", config.enabled_sources)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
