import os
import sqlite3
from contextlib import asynccontextmanager
from contextvars import ContextVar
from pathlib import Path

_d1: ContextVar = ContextVar("case_log_d1", default=None)

SCHEMA = """
CREATE TABLE IF NOT EXISTS cases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    language TEXT NOT NULL CHECK (language IN ('en', 'ru')),
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'waiting', 'closed')),
    priority TEXT NOT NULL DEFAULT 'normal' CHECK (priority IN ('low', 'normal', 'high')),
    summary TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);
CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    case_id INTEGER NOT NULL REFERENCES cases (id) ON DELETE CASCADE,
    body TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'waiting', 'closed')),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);
CREATE INDEX IF NOT EXISTS cases_status_idx ON cases (status);
CREATE INDEX IF NOT EXISTS cases_priority_idx ON cases (priority);
CREATE INDEX IF NOT EXISTS cases_created_idx ON cases (created_at, id);
CREATE INDEX IF NOT EXISTS notes_case_id_idx ON notes (case_id);
"""


def set_database(database):
    return _d1.set(database)


def reset_database(token) -> None:
    _d1.reset(token)


def sqlite_path() -> str:
    url = os.environ.get("DATABASE_URL", "sqlite:///caselog.db")
    prefix = "sqlite:///"
    if not url.startswith(prefix):
        raise RuntimeError("DATABASE_URL must start with sqlite:///")
    return url[len(prefix):] or ":memory:"


def on_worker() -> bool:
    return os.environ.get("CASELOG_RUNTIME") == "worker"


class Result:
    def __init__(self, rows: list[dict]):
        self._rows = rows

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return self._rows


class SqliteConn:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    async def execute(self, sql: str, params: tuple | list = ()):
        cursor = self.conn.execute(sql, tuple(params))
        if cursor.description is None:
            return Result([])
        columns = [item[0] for item in cursor.description]
        return Result([dict(zip(columns, row)) for row in cursor.fetchall()])


class D1Conn:
    def __init__(self, database):
        self.database = database

    async def execute(self, sql: str, params: tuple | list = ()):
        statement = self.database.prepare(sql)
        if params:
            statement = statement.bind(*list(params))
        upper = " ".join(sql.split()).upper()
        reads = upper.startswith("SELECT") or " RETURNING " in f" {upper} "
        if reads:
            result = await statement.all()
            rows = list(getattr(result, "results", None) or [])
            return Result([_row(item) for item in rows])
        await statement.run()
        return Result([])


def _row(item) -> dict:
    if isinstance(item, dict):
        return item
    keys = list(item.keys()) if hasattr(item, "keys") else []
    return {key: item[key] for key in keys}


def init_db() -> None:
    if on_worker():
        return
    path = sqlite_path()
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript(SCHEMA)
        conn.commit()
    finally:
        conn.close()


def reset_local() -> None:
    path = sqlite_path()
    conn = sqlite3.connect(path)
    try:
        conn.execute("PRAGMA foreign_keys = OFF")
        conn.execute("DELETE FROM notes")
        conn.execute("DELETE FROM cases")
        try:
            conn.execute("DELETE FROM sqlite_sequence")
        except sqlite3.OperationalError:
            pass
        conn.commit()
    finally:
        conn.close()


@asynccontextmanager
async def db():
    database = _d1.get()
    if database is not None:
        yield D1Conn(database)
        return
    conn = sqlite3.connect(sqlite_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield SqliteConn(conn)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
