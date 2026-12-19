from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import psycopg

from pipeline.config import CONFIG

ALLOWED_SCHEMAS = {"staging", "public"}

def validate_schema(schema: str) -> str:
    if schema not in ALLOWED_SCHEMAS:
        raise ValueError(f"Unsupported target schema: {schema!r}")
    return schema

class DatabaseConnectionManager:
    """
    Centralized connection lifecycle manager (uses `psycopg_pool.ConnectionPool`
    when `psycopg-pool` is installed, falling back cleanly to `psycopg.connect`).
    """

    def __init__(self, database_url: str = CONFIG.database_url) -> None:
        if not database_url:
            raise ValueError("DATABASE_URL / MARKETPLACE_DB_* is not configured.")
        self.database_url = database_url
        self._pool: Any = None
        try:
            from psycopg_pool import ConnectionPool  # type: ignore

            self._pool = ConnectionPool(
                conninfo=self.database_url,
                min_size=1,
                max_size=4,
                open=True,
                kwargs={
                    "keepalives": 1,
                    "keepalives_idle": 30,
                    "keepalives_interval": 10,
                    "keepalives_count": 5,
                },
            )
        except Exception:
            self._pool = None

    @contextmanager
    def connection(self) -> Iterator[psycopg.Connection[Any]]:
        if self._pool is not None:
            with self._pool.connection() as conn:
                yield conn
        else:
            with psycopg.connect(
                self.database_url,
                keepalives=1,
                keepalives_idle=30,
                keepalives_interval=10,
                keepalives_count=5,
            ) as conn:
                yield conn

    def close(self) -> None:
        if self._pool is not None:
            self._pool.close()
