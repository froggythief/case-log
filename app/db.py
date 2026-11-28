import os
import re
from contextlib import contextmanager
from urllib.parse import urlparse, urlunparse

import psycopg
from psycopg import sql
from psycopg.rows import dict_row

_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

TABLES = (
    """
    CREATE TABLE IF NOT EXISTS cases (
        id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        title TEXT NOT NULL,
        language TEXT NOT NULL CHECK (language IN ('en', 'ru')),
        status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'waiting', 'closed')),
        priority TEXT NOT NULL DEFAULT 'normal' CHECK (priority IN ('low', 'normal', 'high')),
        summary TEXT NOT NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS notes (
        id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        case_id BIGINT NOT NULL REFERENCES cases (id) ON DELETE CASCADE,
        body TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'waiting', 'closed')),
        created_at TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    "CREATE INDEX IF NOT EXISTS cases_status_idx ON cases (status)",
    "CREATE INDEX IF NOT EXISTS cases_priority_idx ON cases (priority)",
    "CREATE INDEX IF NOT EXISTS cases_created_idx ON cases (created_at DESC, id DESC)",
    "CREATE INDEX IF NOT EXISTS notes_case_id_idx ON notes (case_id)",
)


def database_url() -> str:
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set")
    return url


def ensure_database() -> None:
    url = database_url()
    try:
        with psycopg.connect(url, connect_timeout=5) as conn:
            conn.execute("SELECT 1")
        return
    except psycopg.OperationalError:
        parsed = urlparse(url)
        name = parsed.path.lstrip("/")
        if not _NAME.fullmatch(name):
            raise
        maintenance = urlunparse(parsed._replace(path="/postgres"))
        with psycopg.connect(maintenance, autocommit=True, connect_timeout=5) as conn:
            conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))


@contextmanager
def db():
    conn = psycopg.connect(database_url(), row_factory=dict_row)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    ensure_database()
    with db() as conn:
        for statement in TABLES:
            conn.execute(statement)
        conn.execute(
            "ALTER TABLE cases ADD COLUMN IF NOT EXISTS priority TEXT NOT NULL DEFAULT 'normal'"
        )
        conn.execute(
            "ALTER TABLE notes ADD COLUMN IF NOT EXISTS status TEXT NOT NULL DEFAULT 'open'"
        )
        conn.execute(
            """
            DO $$ BEGIN
                ALTER TABLE cases ADD CONSTRAINT cases_priority_check
                    CHECK (priority IN ('low', 'normal', 'high'));
            EXCEPTION
                WHEN duplicate_object THEN NULL;
            END $$
            """
        )
        conn.execute(
            """
            DO $$ BEGIN
                ALTER TABLE notes ADD CONSTRAINT notes_status_check
                    CHECK (status IN ('open', 'waiting', 'closed'));
            EXCEPTION
                WHEN duplicate_object THEN NULL;
            END $$
            """
        )
        _search_indexes(conn)


def _search_indexes(conn) -> None:
    conn.execute("SAVEPOINT search_indexes")
    try:
        conn.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
        conn.execute(
            "CREATE INDEX IF NOT EXISTS cases_title_trgm ON cases USING gin (title gin_trgm_ops)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS cases_summary_trgm ON cases USING gin (summary gin_trgm_ops)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS notes_body_trgm ON notes USING gin (body gin_trgm_ops)"
        )
    except Exception:
        conn.execute("ROLLBACK TO SAVEPOINT search_indexes")
    else:
        conn.execute("RELEASE SAVEPOINT search_indexes")
