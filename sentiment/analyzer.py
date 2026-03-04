"""Lightweight sentiment analyzer service."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Set

from .config import AppConfig
from .models import SentimentLabel, SentimentResult


@dataclass
class SentimentAnalyzer:
    """Performs rule-based sentiment analysis on sanitized text."""

    config: AppConfig
    positive_words: Set[str] = field(default_factory=lambda: {
        "great",
        "awesome",
        "good",
        "love",
        "happy",
        "fantastic",
        "win",
        "excellent",
    })
    negative_words: Set[str] = field(default_factory=lambda: {
        "bad",
        "terrible",
        "hate",
        "sad",
        "awful",
        "fail",
        "poor",
        "angry",
    })

    def analyze(self, text: str) -> SentimentResult:
        """Return the sentiment label for the given text."""

        tokens = [token.lower() for token in text.split() if token]
        score = 0
        for token in tokens:
            if token in self.positive_words:
                score += 1
            elif token in self.negative_words:
                score -= 1

        normalized_score = score / max(len(tokens), 1)
        if normalized_score >= self.config.sentiment_positive_threshold:
            label = SentimentLabel.POSITIVE
        elif normalized_score <= self.config.sentiment_negative_threshold:
            label = SentimentLabel.NEGATIVE
        else:
            label = SentimentLabel.NEUTRAL

        return SentimentResult(score=normalized_score, label=label)
