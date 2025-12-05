"""Data models used throughout the sentiment pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional


class SocialSource(str, Enum):
    """Supported social data sources."""

    TWITTER = "twitter"
    REDDIT = "reddit"


class SentimentLabel(str, Enum):
    """Possible sentiment labels."""

    POSITIVE = "positive"
    NEGATIVE = "negative"
    NEUTRAL = "neutral"


@dataclass(slots=True)
class SentimentResult:
    """Represents the sentiment of a chunk of text."""

    score: float
    label: SentimentLabel


@dataclass(slots=True)
class SocialPost:
    """Normalized social post structure."""

    external_id: str
    text: str
    author: str
    source: SocialSource
    created_at: datetime
    url: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    sentiment: Optional[SentimentResult] = None


@dataclass(slots=True)
class PipelineResult:
    """Holds aggregate pipeline output."""

    posts: List[SocialPost]
    metrics: Dict[str, Any]
