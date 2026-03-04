"""Data export helpers."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Iterable, List

from .models import SocialPost


class DataExporter:
    """Exports processed posts to disk."""

    def __init__(self, output_dir: str | Path) -> None:
        self._output_dir = Path(output_dir)
        self._output_dir.mkdir(parents=True, exist_ok=True)

    def export(self, posts: Iterable[SocialPost], *, filename: str, fmt: str = "json") -> Path:
        """Export posts to the requested format."""

        if fmt not in {"json", "csv"}:
            raise ValueError("Unsupported export format")

        path = self._output_dir / f"{filename}.{fmt}"
        if fmt == "json":
            self._export_json(posts, path)
        else:
            self._export_csv(posts, path)
        return path

    def _export_json(self, posts: Iterable[SocialPost], path: Path) -> None:
        serialized = [self._serialize_post(post) for post in posts]
        with path.open("w", encoding="utf-8") as handle:
            json.dump(serialized, handle, indent=2)

    def _export_csv(self, posts: Iterable[SocialPost], path: Path) -> None:
        serialized = [self._serialize_post(post) for post in posts]
        if not serialized:
            path.touch()
            return

        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(serialized[0].keys()))
            writer.writeheader()
            writer.writerows(serialized)

    @staticmethod
    def _serialize_post(post: SocialPost) -> dict:
        result = {
            "external_id": post.external_id,
            "author": post.author,
            "source": post.source.value,
            "created_at": post.created_at.isoformat(),
            "text": post.text,
            "url": post.url,
            "metadata": post.metadata,
        }
        if post.sentiment:
            result["sentiment_score"] = post.sentiment.score
            result["sentiment_label"] = post.sentiment.label.value
        return result
