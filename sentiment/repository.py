"""Database repository with connection pooling and migrations."""

from __future__ import annotations

import json
import logging
import sqlite3
import threading
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from queue import Queue
from typing import Any, List, Sequence
from urllib.parse import urlparse

try:  # pragma: no cover - optional dependency at runtime
    from psycopg2.pool import SimpleConnectionPool  # type: ignore
except Exception:  # pragma: no cover - handle environments without psycopg2
    SimpleConnectionPool = None  # type: ignore

from .config import AppConfig
from .exceptions import DatabaseError
from .models import SentimentLabel, SentimentResult, SocialPost, SocialSource


class SQLiteConnectionPool:
    """Simple connection pool for sqlite3 connections."""

    def __init__(self, database: str, max_size: int) -> None:
        self._database = database
        self._max_size = max_size
        self._lock = threading.Lock()
        self._created = 0
        self._queue: "Queue[sqlite3.Connection]" = Queue()

    def getconn(self) -> sqlite3.Connection:
        with self._lock:
            if not self._queue.empty():
                return self._queue.get()
            if self._created < self._max_size:
                conn = sqlite3.connect(
                    self._database,
                    detect_types=sqlite3.PARSE_DECLTYPES,
                    check_same_thread=False,
                )
                conn.row_factory = sqlite3.Row
                self._created += 1
                return conn
        return self._queue.get()

    def putconn(self, connection: sqlite3.Connection) -> None:
        self._queue.put(connection)

    def closeall(self) -> None:
        while not self._queue.empty():
            conn = self._queue.get()
            conn.close()


@dataclass
class SchemaManager:
    """Apply schema migrations sequentially."""

    repository: "DataRepository"
    target_version: int

    def apply_migrations(self) -> None:
        current_version = self._get_current_version()
        while current_version < self.target_version:
            next_version = current_version + 1
            migration = getattr(self, f"_migration_v{next_version}", None)
            if migration is None:
                raise DatabaseError(f"Missing migration for version {next_version}")
            migration()
            self._record_version(next_version)
            current_version = next_version

    def _get_current_version(self) -> int:
        self.repository._ensure_migrations_table()
        rows = self.repository._execute("SELECT MAX(version) as version FROM schema_migrations", fetch=True)
        if not rows or rows[0]["version"] is None:
            return 0
        return int(rows[0]["version"])

    def _record_version(self, version: int) -> None:
        placeholder = self.repository.placeholder
        query = f"INSERT INTO schema_migrations (version, applied_at) VALUES ({placeholder}, {placeholder})"
        now = datetime.now(timezone.utc).isoformat()
        self.repository._execute(query, (version, now))

    def _migration_v1(self) -> None:
        driver = self.repository.driver
        timestamp_type = "TIMESTAMPTZ" if driver == "postgres" else "TEXT"
        metadata_type = "JSONB" if driver == "postgres" else "TEXT"
        id_column = (
            "SERIAL PRIMARY KEY"
            if driver == "postgres"
            else "INTEGER PRIMARY KEY AUTOINCREMENT"
        )

        schema_statements = [
            f"""
            CREATE TABLE IF NOT EXISTS social_posts (
                id {id_column},
                external_id TEXT UNIQUE NOT NULL,
                text TEXT NOT NULL,
                author TEXT NOT NULL,
                source TEXT NOT NULL,
                created_at {timestamp_type} NOT NULL,
                url TEXT,
                sentiment_label TEXT,
                sentiment_score REAL,
                metadata {metadata_type},
                inserted_at {timestamp_type} DEFAULT CURRENT_TIMESTAMP
            );
            """,
        ]

        for statement in schema_statements:
            self.repository._execute(statement)


class DataRepository:
    """Provides database access with pooling and schema management."""

    def __init__(self, config: AppConfig, logger: logging.Logger | None = None) -> None:
        self.config = config
        self.logger = logger or logging.getLogger(self.__class__.__name__)
        self.driver: str
        self.placeholder: str
        self._pool = self._create_pool()
        self.schema_manager = SchemaManager(self, config.schema_version)
        self.schema_manager.apply_migrations()

    def _create_pool(self) -> Any:
        parsed = urlparse(self.config.database_url)
        scheme = (parsed.scheme or "sqlite").lower()
        if scheme.startswith("postgres"):
            if SimpleConnectionPool is None:
                raise DatabaseError("psycopg2 is required for PostgreSQL connections")
            self.driver = "postgres"
            self.placeholder = "%s"
            dbname = (parsed.path or "/")[1:]
            pool = SimpleConnectionPool(
                self.config.min_pool_size,
                self.config.max_pool_size,
                user=parsed.username,
                password=parsed.password,
                host=parsed.hostname,
                port=parsed.port or 5432,
                database=dbname,
                connect_timeout=int(self.config.request_timeout),
            )
            return pool

        if scheme.startswith("sqlite"):
            self.driver = "sqlite"
            self.placeholder = "?"
            path = parsed.path or parsed.netloc
            if path.startswith("/"):
                db_path = path
            else:
                db_path = f"./{path}" if path else "./sentiment.sqlite3"
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
            return SQLiteConnectionPool(db_path, self.config.max_pool_size)

        raise DatabaseError(f"Unsupported database scheme: {scheme}")

    @contextmanager
    def get_connection(self) -> Iterator[Any]:
        connection = self._acquire_connection()
        try:
            yield connection
            connection.commit()
        except sqlite3.Error as exc:  # pragma: no cover - exercised indirectly
            connection.rollback()
            self.logger.error("SQLite error: %s", exc)
            raise DatabaseError(str(exc)) from exc
        except Exception as exc:  # pragma: no cover - exercised indirectly
            connection.rollback()
            self.logger.error("Database error: %s", exc)
            raise
        finally:
            self._release_connection(connection)

    def _acquire_connection(self) -> Any:
        if self.driver == "postgres":
            return self._pool.getconn()
        return self._pool.getconn()

    def _release_connection(self, connection: Any) -> None:
        if self.driver == "postgres":
            self._pool.putconn(connection)
        else:
            self._pool.putconn(connection)

    def _ensure_migrations_table(self) -> None:
        timestamp_type = "TIMESTAMPTZ" if self.driver == "postgres" else "TEXT"
        statement = f"""
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            applied_at {timestamp_type} NOT NULL
        );
        """
        self._execute(statement)

    def insert_post(self, post: SocialPost) -> bool:
        """Insert a post if it does not already exist."""

        exists_query = (
            "SELECT 1 FROM social_posts WHERE external_id = "
            f"{self.placeholder} LIMIT 1"
        )
        params = (post.external_id,)
        rows = self._execute(exists_query, params, fetch=True)
        if rows:
            return False

        insert_query = (
            "INSERT INTO social_posts (external_id, text, author, source, created_at, url, "
            "sentiment_label, sentiment_score, metadata) "
            f"VALUES ({', '.join([self.placeholder] * 9)})"
        )
        try:
            metadata_value = json.dumps(post.metadata)
        except TypeError:
            metadata_value = json.dumps({"raw": str(post.metadata)})
        sentiment_label = (
            post.sentiment.label.value if post.sentiment else None
        )
        sentiment_score = (
            float(post.sentiment.score) if post.sentiment else None
        )
        created_at_value = (
            post.created_at if self.driver == "postgres" else post.created_at.isoformat()
        )
        insert_params = (
            post.external_id,
            post.text,
            post.author,
            post.source.value,
            created_at_value,
            post.url,
            sentiment_label,
            sentiment_score,
            metadata_value,
        )
        self._execute(insert_query, insert_params)
        return True

    def fetch_posts(
        self,
        *,
        sentiment_filter: Sequence[str] | None = None,
        limit: int | None = None,
        sort_by: str = "created_at",
        descending: bool = False,
    ) -> List[SocialPost]:
        """Fetch posts optionally filtered and sorted."""

        allowed_sort = {"created_at", "author", "sentiment_score"}
        if sort_by not in allowed_sort:
            raise ValueError("Unsupported sort column")

        clauses: list[str] = []
        params: list[Any] = []
        if sentiment_filter:
            placeholders = ", ".join([self.placeholder] * len(sentiment_filter))
            clauses.append(f"sentiment_label IN ({placeholders})")
            params.extend(sentiment_filter)

        where_sql = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        order_sql = f" ORDER BY {sort_by} {'DESC' if descending else 'ASC'}"
        limit_sql = f" LIMIT {limit}" if limit else ""

        query = (
            "SELECT external_id, text, author, source, created_at, url, sentiment_label, sentiment_score, metadata "
            "FROM social_posts"
            f"{where_sql}{order_sql}{limit_sql}"
        )
        rows = self._execute(query, tuple(params), fetch=True) or []
        return [self._row_to_post(row) for row in rows]

    def export(self, exporter, *, sentiment_filter: Sequence[str] | None = None, filename: str = "posts") -> None:
        posts = self.fetch_posts(sentiment_filter=sentiment_filter)
        exporter.export(posts, filename=filename)

    def close(self) -> None:
        """Close all pooled connections."""

        if self.driver == "postgres":  # pragma: no cover - requires postgres runtime
            self._pool.closeall()
        else:
            self._pool.closeall()

    # Internal helpers -------------------------------------------------

    def _execute(
        self,
        query: str,
        params: Sequence[Any] | None = None,
        *,
        fetch: bool = False,
    ) -> List[dict[str, Any]] | None:
        params = params or []
        with self.get_connection() as connection:
            cursor = connection.cursor()
            try:
                cursor.execute(query, params)
                if fetch:
                    columns = [desc[0] for desc in cursor.description]  # type: ignore[assignment]
                    rows = [dict(zip(columns, row)) for row in cursor.fetchall()]
                    return rows
            finally:
                cursor.close()
        return None

    def _row_to_post(self, row: dict[str, Any]) -> SocialPost:
        created_at_raw = row["created_at"]
        if isinstance(created_at_raw, datetime):
            created_at = created_at_raw
        else:
            created_at = datetime.fromisoformat(str(created_at_raw))

        metadata_value = row.get("metadata")
        if isinstance(metadata_value, str):
            try:
                metadata = json.loads(metadata_value)
            except json.JSONDecodeError:
                metadata = {"raw": metadata_value}
        else:
            metadata = metadata_value or {}

        sentiment = None
        if row.get("sentiment_label"):
            sentiment = SentimentResult(
                score=float(row.get("sentiment_score") or 0.0),
                label=SentimentLabel(row["sentiment_label"]),
            )

        return SocialPost(
            external_id=row["external_id"],
            text=row["text"],
            author=row["author"],
            source=SocialSource(row["source"]),
            created_at=created_at,
            url=row.get("url"),
            metadata=metadata,
            sentiment=sentiment,
        )
