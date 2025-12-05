"""Custom exceptions for the sentiment analysis pipeline."""

from __future__ import annotations


class SentimentError(Exception):
    """Base exception for sentiment related errors."""


class ConfigurationError(SentimentError):
    """Raised when the application configuration is invalid."""


class APIFetchError(SentimentError):
    """Raised when an upstream API call fails."""


class DatabaseError(SentimentError):
    """Raised when database operations fail."""


class DuplicatePostError(DatabaseError):
    """Raised when attempting to insert an already persisted post."""


class RateLimitError(SentimentError):
    """Raised when the rate limiter cannot provide capacity in time."""


class ValidationError(SentimentError):
    """Raised when data validation fails."""
