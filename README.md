# Sentiment Analysis Pipeline

## Overview

This repository now ships a production-ready sentiment analysis pipeline that ingests
posts from social sources (Twitter and Reddit), scores their sentiment, persists the
results, exports structured data, and records runtime metrics. The pipeline was
refactored to emphasise reliability, observability, and maintainability.

## Key Features

- **Centralised configuration** via `AppConfig` with strict validation of required
  environment variables, configurable timeouts, retry counts, and batching controls.
- **Structured logging** across the stack with DEBUG/INFO/WARNING/ERROR semantics.
- **Robust API access** featuring rate limiting, exponential backoff retries,
  response validation, and sanitisation of fetched payloads.
- **Async orchestration** that fetches from multiple sources concurrently while
  respecting rate limits and tracking batch progress.
- **Modular architecture** with dedicated components for fetchers, analysis,
  persistence, exporting, and metrics.
- **Database reliability** through a repository that uses connection pooling,
  schema migrations, context-managed operations, and duplicate detection.
- **Data hygiene** by sanitising text, validating timestamps, filtering duplicates,
  and converting everything to a consistent timezone.
- **Operational insights** via metrics for processed posts, duplicates, failures,
  and per-sentiment distribution alongside optional JSON/CSV exports.

## Environment Variables

| Variable | Description |
| --- | --- |
| `DATABASE_URL` | Database connection string. Supports `sqlite:///path/to.db` or `postgres://user:pass@host:port/db`. |
| `TWITTER_BEARER_TOKEN` | Required when enabling the Twitter fetcher. |
| `REDDIT_CLIENT_ID` / `REDDIT_CLIENT_SECRET` | Required when enabling the Reddit fetcher. |
| `SENTIMENT_SOURCES` | Comma-separated list of fetchers to enable (`twitter,reddit`). Defaults to both. |
| `REQUEST_TIMEOUT` | HTTP request timeout in seconds (default `10`). |
| `MAX_RETRIES` | Number of API retry attempts (default `3`). |
| `RETRY_BACKOFF_FACTOR` | Exponential backoff multiplier (default `2`). |
| `BATCH_SIZE` | Number of posts processed concurrently in each batch (default `25`). |
| `RATE_LIMIT_PER_MINUTE` | Maximum API calls per minute (default `60`). |
| `EXPORT_PATH` | Directory for exported datasets (default `exports`). |
| `METRICS_EXPORT_PATH` | Output path for metrics JSON (default `metrics.json`). |

## Running the Pipeline

1. Ensure Python 3.11+ is available and install dependencies (e.g. `pip install -r requirements.txt`).
2. Export the required environment variables shown above.
3. Launch the CLI:

```bash
python -m sentiment.cli --query "ai" --limit 50 --export --log-level INFO
```

The CLI validates configuration, spins up the async pipeline, streams logs, and writes
metrics/exports on completion.

## Testing

Unit tests cover configuration, sanitisation, the sentiment analyser, repository,
and pipeline orchestration. Execute them with:

```bash
python -m unittest discover tests
```

## Project Structure

```
sentiment/
  analyzer.py        # Sentiment scoring service
  cli.py             # Command-line entry point
  config.py          # Dataclass-backed configuration
  exporter.py        # JSON/CSV export helpers
  fetchers/          # Twitter & Reddit API clients derived from BaseFetcher
  metrics.py         # Metrics tracking utilities
  pipeline.py        # Async orchestrator
  repository.py      # DB access layer with pooling + migrations
  sanitizer.py       # Text/time validation & sanitisation helpers
```

## Notes

- Postgres deployments require `psycopg2`. SQLite is supported out-of-the-box for
  local testing and is used inside the automated unit tests.
- Metrics are exported after each pipeline run and can be ingested by dashboards or
  alerting tooling as needed.
