"""Tests for sanitizer utilities."""

from __future__ import annotations

import unittest
from datetime import datetime

from sentiment.models import SocialPost, SocialSource
from sentiment.sanitizer import sanitize_text, validate_post


class SanitizerTests(unittest.TestCase):
    """Ensure sanitizer works as expected."""

    def test_sanitize_text(self) -> None:
        text = " Hello\tWorld!!@@## "
        self.assertEqual(sanitize_text(text), "Hello World!!")

    def test_validate_post_normalizes_timezone(self) -> None:
        post = SocialPost(
            external_id="1",
            text="Some text!!!",
            author="alice",
            source=SocialSource.TWITTER,
            created_at=datetime(2024, 1, 1, 12, 0, 0),
        )
        validated = validate_post(post, "UTC")
        self.assertIsNotNone(validated.created_at.tzinfo)
        self.assertEqual(validated.text, "Some text!!!")


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
