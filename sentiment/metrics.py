"""Metrics tracking for the sentiment pipeline."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict


@dataclass
class MetricsTracker:
    """Track ingestion metrics."""

    posts_processed: int = 0
    duplicates_skipped: int = 0
    failures: int = 0
    sentiment_distribution: Dict[str, int] = field(default_factory=lambda: {
        "positive": 0,
        "negative": 0,
        "neutral": 0,
    })

    def record_sentiment(self, label: str) -> None:
        """Update counters for sentiment labels."""

        self.posts_processed += 1
        self.sentiment_distribution[label] = self.sentiment_distribution.get(label, 0) + 1

    def record_duplicate(self) -> None:
        """Mark that a duplicate post has been skipped."""

        self.duplicates_skipped += 1

    def record_failure(self) -> None:
        """Increment failure counter."""

        self.failures += 1

    def export(self, path: str | Path) -> None:
        """Persist metrics to disk."""

        destination = Path(path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("w", encoding="utf-8") as handle:
            json.dump(self.as_dict(), handle, indent=2)

    def as_dict(self) -> Dict[str, int | Dict[str, int]]:
        """Serialize metrics to a dictionary."""

        return {
            "posts_processed": self.posts_processed,
            "duplicates_skipped": self.duplicates_skipped,
            "failures": self.failures,
            "sentiment_distribution": self.sentiment_distribution,
        }
