"""Command line interface for the sentiment pipeline."""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from typing import List

from .analyzer import SentimentAnalyzer
from .config import AppConfig
from .exceptions import ConfigurationError
from .exporter import DataExporter
from .fetchers.reddit import RedditFetcher
from .fetchers.twitter import TwitterFetcher
from .logging_utils import configure_logging
from .metrics import MetricsTracker
from .pipeline import SentimentPipeline
from .repository import DataRepository


async def async_main(args: argparse.Namespace) -> int:
    """Run the async pipeline entry point."""

    try:
        config = AppConfig.from_env()
    except ConfigurationError as exc:
        logging.getLogger("sentiment").error("Configuration error: %s", exc)
        return 1

    configure_logging(args.log_level)
    logger = logging.getLogger("sentiment.cli")

    fetchers: List = []
    if "twitter" in config.enabled_sources:
        try:
            fetchers.append(TwitterFetcher(config))
        except Exception as exc:
            logger.error("Twitter fetcher initialization failed: %s", exc)
    if "reddit" in config.enabled_sources:
        try:
            fetchers.append(RedditFetcher(config))
        except Exception as exc:
            logger.error("Reddit fetcher initialization failed: %s", exc)

    if not fetchers:
        logger.error("No fetchers available. Ensure credentials are configured correctly.")
        return 1

    repository = DataRepository(config)
    analyzer = SentimentAnalyzer(config)
    exporter = DataExporter(config.export_path)
    metrics = MetricsTracker()

    pipeline = SentimentPipeline(
        config=config,
        repository=repository,
        analyzer=analyzer,
        fetchers=fetchers,
        exporter=exporter,
        metrics=metrics,
    )

    try:
        result = await pipeline.run(
            query=args.query,
            limit=args.limit,
            sentiment_filter=args.sentiment,
            sort_by=args.sort_by,
            descending=args.descending,
            export=args.export,
        )
        logger.info(
            "Processed %s posts (duplicates: %s)",
            result.metrics["posts_processed"],
            result.metrics["duplicates_skipped"],
        )
        return 0
    finally:
        repository.close()


def build_parser() -> argparse.ArgumentParser:
    """Create an argument parser for the CLI."""

    parser = argparse.ArgumentParser(description="Social sentiment pipeline")
    parser.add_argument("--query", default="ai", help="Search query")
    parser.add_argument("--limit", type=int, default=25, help="Max items per fetcher")
    parser.add_argument(
        "--sentiment",
        nargs="*",
        choices=["positive", "negative", "neutral"],
        help="Filter output posts by sentiment",
    )
    parser.add_argument(
        "--sort-by",
        choices=["created_at", "author", "sentiment_score"],
        default="created_at",
        help="Sort column",
    )
    parser.add_argument("--descending", action="store_true", help="Sort descending")
    parser.add_argument("--export", action="store_true", help="Export processed posts")
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Log verbosity",
    )
    return parser


def main(argv: List[str] | None = None) -> int:
    """Synchronous CLI entry point."""

    parser = build_parser()
    args = parser.parse_args(argv)
    return asyncio.run(async_main(args))


if __name__ == "__main__":  # pragma: no cover - manual execution
    sys.exit(main())
