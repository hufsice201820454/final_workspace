"""Database utilities for logging uploads and RMSE metrics into PostgreSQL."""

from __future__ import annotations

import os
import threading
from contextlib import contextmanager
from typing import Optional

import pandas as pd
from dotenv import load_dotenv

try:
    import psycopg2
    from psycopg2.pool import SimpleConnectionPool
except ImportError:  # pragma: no cover - handled gracefully at runtime
    psycopg2 = None  # type: ignore
    SimpleConnectionPool = None  # type: ignore

try:
    from sqlalchemy import create_engine
except ImportError:  # pragma: no cover
    create_engine = None  # type: ignore

load_dotenv()

_POOL: Optional[SimpleConnectionPool] = None
_POOL_LOCK = threading.Lock()
_TABLES_INITIALISED = False


def _db_settings() -> Optional[dict]:
    host = os.getenv("POSTGRES_HOST")
    if not host:
        return None
    return {
        "host": host,
        "port": os.getenv("POSTGRES_PORT", "5432"),
        "dbname": os.getenv("POSTGRES_DB"),
        "user": os.getenv("POSTGRES_USER"),
        "password": os.getenv("POSTGRES_PASSWORD"),
        "sslmode": os.getenv("POSTGRES_SSLMODE", "prefer"),
    }


def _get_pool() -> Optional[SimpleConnectionPool]:
    global _POOL
    if psycopg2 is None or SimpleConnectionPool is None:
        return None
    if _POOL is None:
        settings = _db_settings()
        if not settings or not settings.get("dbname") or not settings.get("user"):
            return None
        with _POOL_LOCK:
            if _POOL is None:
                _POOL = SimpleConnectionPool(minconn=1, maxconn=int(os.getenv("POSTGRES_POOL_MAX", "5")), **settings)
    return _POOL


@contextmanager
def _get_connection():
    pool = _get_pool()
    if pool is None:
        yield None
        return
    conn = pool.getconn()
    try:
        yield conn
    finally:
        pool.putconn(conn)


def _ensure_tables(conn) -> None:
    global _TABLES_INITIALISED
    if conn is None or _TABLES_INITIALISED:
        return
    with conn.cursor() as cur:
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS uploaded_csvs (
                id SERIAL PRIMARY KEY,
                filename TEXT,
                uploaded_at TIMESTAMPTZ DEFAULT NOW(),
                csv_data TEXT NOT NULL
            );
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS rmse_logs (
                id SERIAL PRIMARY KEY,
                filename TEXT,
                rmse_value DOUBLE PRECISION,
                rmse_message TEXT,
                created_at TIMESTAMPTZ DEFAULT NOW()
            );
            """
        )
    conn.commit()
    _TABLES_INITIALISED = True


def log_uploaded_csv(filename: str, dataframe: pd.DataFrame) -> bool:
    """Persist the raw CSV content to PostgreSQL."""
    with _get_connection() as conn:
        if conn is None:
            print("[warn] PostgreSQL connection not available; CSV logging skipped.")
            return False
        _ensure_tables(conn)
        csv_payload = dataframe.to_csv(index=False)
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO uploaded_csvs (filename, csv_data)
                    VALUES (%s, %s);
                    """,
                    (filename, csv_payload),
                )
            conn.commit()

            if create_engine is not None:
                try:
                    engine = create_engine(_build_sqlalchemy_url())
                    safe_columns = {col: _sanitize_column(col) for col in dataframe.columns}
                    df_to_store = dataframe.rename(columns=safe_columns).copy()
                    df_to_store["source_filename"] = filename
                    df_to_store.to_sql("uploaded_csv_rows", engine, if_exists="append", index=False)
                    print("[info] CSV rows appended to 'uploaded_csv_rows'.")
                except Exception as table_exc:
                    print(f"[warn] failed to append CSV rows: {table_exc}")
            else:
                print("[info] CSV logged (per-column table skipped; SQLAlchemy unavailable).")
            return True
        except Exception as exc:  # pragma: no cover - logging failure shouldn't break flow
            conn.rollback()
            print(f"[warn] failed to log CSV to PostgreSQL: {exc}")
            return False


def log_rmse(filename: str, rmse_value: float, rmse_message: str) -> bool:
    """Persist RMSE metric for a given upload."""
    with _get_connection() as conn:
        if conn is None:
            print("[warn] PostgreSQL connection not available; RMSE logging skipped.")
            return False
        _ensure_tables(conn)
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO rmse_logs (filename, rmse_value, rmse_message)
                    VALUES (%s, %s, %s);
                    """,
                    (filename, rmse_value, rmse_message),
                )
            conn.commit()
            print(f"[info] RMSE logged to PostgreSQL (filename={filename}, rmse={rmse_value}).")
            return True
        except Exception as exc:  # pragma: no cover
            conn.rollback()
            print(f"[warn] failed to log RMSE to PostgreSQL: {exc}")
            return False


def _sanitize_column(column: str) -> str:
    safe = "".join(ch if ch.isalnum() or ch == "_" else "_" for ch in column.strip())
    if not safe:
        safe = "col"
    if safe[0].isdigit():
        safe = f"col_{safe}"
    return safe.lower()


def _build_sqlalchemy_url() -> str:
    settings = _db_settings() or {}
    user = settings.get("user", "")
    password = settings.get("password", "")
    host = settings.get("host", "localhost")
    port = settings.get("port", "5432")
    dbname = settings.get("dbname", "")
    return f"postgresql+psycopg2://{user}:{password}@{host}:{port}/{dbname}"
