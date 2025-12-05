"""Utilities for validating and sanitizing incoming data."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Iterable

from zoneinfo import ZoneInfo

from .exceptions import ValidationError
from .models import SocialPost

_TEXT_FILTER = re.compile(r"[^\w\s.,!?/:;-]")
_WHITESPACE_RE = re.compile(r"\s+")


def sanitize_text(text: str) -> str:
    """Normalize whitespace and strip unwanted characters."""

    normalized = _WHITESPACE_RE.sub(" ", (text or "").strip())
    return _TEXT_FILTER.sub("", normalized)


def ensure_timezone(timestamp: datetime, timezone: str) -> datetime:
    """Return the timestamp converted to the configured timezone."""

    zone = ZoneInfo(timezone)
    if timestamp.tzinfo is None:
        return timestamp.replace(tzinfo=zone)
    return timestamp.astimezone(zone)


def validate_post(post: SocialPost, timezone: str) -> SocialPost:
    """Validate mandatory fields and normalize timestamps."""

    if not post.external_id:
        raise ValidationError("Post is missing an external identifier")

    sanitized_text = sanitize_text(post.text)
    if not sanitized_text:
        raise ValidationError("Post does not contain analyzable text")

    post.text = sanitized_text
    post.created_at = ensure_timezone(post.created_at, timezone)
    return post


def chunk_items(items: Iterable[SocialPost], chunk_size: int) -> Iterable[list[SocialPost]]:
    """Yield posts in batches for easier processing."""

    chunk: list[SocialPost] = []
    for item in items:
        chunk.append(item)
        if len(chunk) == chunk_size:
            yield chunk
            chunk = []
    if chunk:
        yield chunk
