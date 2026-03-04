"""Logging helpers for the sentiment analysis project."""

from __future__ import annotations

import logging
from typing import Optional


def configure_logging(level: str = "INFO") -> logging.Logger:
    """Configure and return the application logger.

    Args:
        level: Desired log level name.

    Returns:
        Configured root logger.
    """

    numeric_level = getattr(logging, level.upper(), logging.INFO)
    logger = logging.getLogger("sentiment")

    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)

    logger.setLevel(numeric_level)
    logger.propagate = False
    return logger
