import os
from typing import Any, Dict, List, Optional
from urllib.parse import quote_plus

from sqlalchemy import create_engine, text


def _clean(s: Optional[str]) -> Optional[str]:
    if s is None:
        return None
    s = s.strip()
    # strip surrounding single/double quotes if present
    if (s.startswith("'") and s.endswith("'")) or (s.startswith('"') and s.endswith('"')):
        s = s[1:-1]
    return s


def _dsn_from_parts() -> Optional[str]:
    host = _clean(os.environ.get("DB_HOST")) or "127.0.0.1"
    port = _clean(os.environ.get("DB_PORT")) or "5432"
    name = _clean(os.environ.get("DB_NAME"))
    user = _clean(os.environ.get("DB_USER"))
    pwd = _clean(os.environ.get("DB_PASSWORD"))
    if not (name and user and pwd):
        return None
    # URL-encode password
    epwd = quote_plus(pwd)
    return f"postgresql+psycopg2://{user}:{epwd}@{host}:{port}/{name}"


def get_engine():
    dsn = _clean(os.environ.get("POSTGRES_DSN")) or _dsn_from_parts()
    if not dsn:
        return None
    try:
        return create_engine(dsn, pool_pre_ping=True)
    except Exception:
        return None


def _exec(engine, sql: str, params: Optional[dict] = None):
    if not engine:
        return None
    try:
        with engine.begin() as conn:
            conn.execute(text(sql), params or {})
    except Exception:
        return None


def upsert_startup(engine, domain: str, query: str, name: str, tech_raw: Optional[str]):
    _exec(
        engine,
        """
        CREATE TABLE IF NOT EXISTS startups (
          id SERIAL PRIMARY KEY,
          name TEXT UNIQUE,
          domain TEXT,
          query TEXT,
          tech_raw TEXT,
          tech_summary TEXT,
          market_eval TEXT,
          competitor_analysis TEXT,
          decision TEXT,
          score INTEGER,
          rationale TEXT,
          sources JSONB DEFAULT '[]'::jsonb
        );
        """,
    )
    _exec(
        engine,
        """
        INSERT INTO startups(name, domain, query, tech_raw)
        VALUES (:name, :domain, :query, :tech_raw)
        ON CONFLICT (name) DO UPDATE SET domain=:domain, query=:query, tech_raw=COALESCE(:tech_raw, startups.tech_raw);
        """,
        {"name": name, "domain": domain, "query": query, "tech_raw": tech_raw},
    )


def update_startup_columns(engine, name: str, cols: Dict[str, Any]):
    if not cols:
        return
    sets = ", ".join(f"{k}=:{k}" for k in cols)
    params = dict(cols)
    params["name"] = name
    _exec(engine, f"UPDATE startups SET {sets} WHERE name=:name", params)


def add_startup_sources(engine, name: str, srcs: List[str]):
    _exec(
        engine,
        """
        UPDATE startups SET sources = (
          SELECT to_jsonb(s) FROM (
            SELECT DISTINCT jsonb_array_elements_text(sources) AS v FROM startups WHERE name=:name
            UNION
            SELECT DISTINCT unnest(ARRAY[:srcs])
          ) AS t(s)
        ) WHERE name=:name;
        """,
        {"name": name, "srcs": srcs},
    )


def get_startup_by_name(engine, name: str) -> Optional[Dict[str, Any]]:
    try:
        with engine.begin() as conn:
            rs = conn.execute(text("SELECT * FROM startups WHERE name=:name"), {"name": name})
            row = rs.mappings().first()
            return dict(row) if row else None
    except Exception:
        return None


def log_run(engine, s: dict):
    # No-op or write a simple audit trail in a separate table (optional)
    pass
