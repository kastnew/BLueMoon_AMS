"""Quản lý kết nối CSDL (SQLite mặc định & MySQL Server qua TLS), giao dịch nguyên tử (Transaction) và khởi tạo lược đồ."""

from __future__ import annotations

import sqlite3
import ssl
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from app.core.config import (
    SCHEMA_MYSQL_PATH,
    SCHEMA_PATH,
    get_db_backend,
    get_db_path,
    get_mysql_config,
)


class _MySQLCursorWrapper:
    """Adapter giúp cursor PyMySQL tương thích giao diện sqlite3.Cursor."""

    def __init__(self, cursor: Any) -> None:
        self._cur = cursor

    @property
    def lastrowid(self) -> int:
        return int(self._cur.lastrowid or 0)

    def fetchone(self) -> Any:
        return self._cur.fetchone()

    def fetchall(self) -> list[Any]:
        return list(self._cur.fetchall())


class MySQLConnectionAdapter:
    """Adapter kết nối MySQL (PyMySQL + TLS) tương thích phương thức execute() của sqlite3."""

    def __init__(self, raw_conn: Any) -> None:
        self._conn = raw_conn
        self.in_transaction = False

    def execute(self, sql: str, params: Any = ()) -> _MySQLCursorWrapper:
        converted = sql.replace("?", "%s")
        cur = self._conn.cursor()
        cur.execute(converted, tuple(params) if params is not None else ())
        return _MySQLCursorWrapper(cur)

    def begin(self) -> None:
        self._conn.begin()
        self.in_transaction = True

    def commit(self) -> None:
        self._conn.commit()
        self.in_transaction = False

    def rollback(self) -> None:
        self._conn.rollback()
        self.in_transaction = False

    def close(self) -> None:
        self._conn.close()


def _open_mysql_connection() -> MySQLConnectionAdapter:
    try:
        import pymysql
        from pymysql.cursors import DictCursor
    except ImportError as exc:
        raise RuntimeError(
            "Chưa cài đặt thư viện PyMySQL để kết nối MySQL Server. Chạy: pip install pymysql cryptography"
        ) from exc

    cfg = get_mysql_config()
    kwargs: dict[str, Any] = {
        "host": cfg["host"],
        "port": cfg["port"],
        "user": cfg["user"],
        "password": cfg["password"],
        "database": cfg["database"],
        "charset": "utf8mb4",
        "autocommit": True,
        "cursorclass": DictCursor,
        "connect_timeout": 10,
    }
    if cfg["ssl_enabled"]:
        ssl_ctx = ssl.create_default_context(cafile=cfg["ssl_ca"] if cfg["ssl_ca"] else None)
        if not cfg["ssl_ca"]:
            ssl_ctx.check_hostname = False
            ssl_ctx.verify_mode = ssl.CERT_NONE
        kwargs["ssl"] = ssl_ctx

    return MySQLConnectionAdapter(pymysql.connect(**kwargs))


def get_connection(db_path: Path | None = None) -> Any:
    if db_path is None and get_db_backend() == "mysql":
        return _open_mysql_connection()
    target = db_path or get_db_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), timeout=15.0, isolation_level=None, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA busy_timeout = 5000;")
    return conn


@contextmanager
def db_session(db_path: Path | None = None) -> Iterator[Any]:
    """Context manager mở và đóng kết nối đọc/ghi an toàn."""
    conn = get_connection(db_path)
    try:
        yield conn
    finally:
        conn.close()


@contextmanager
def transaction(conn: Any = None) -> Iterator[Any]:
    """Giao dịch nguyên tử (NFR-03): rollback tự động khi có ngoại lệ."""
    own_conn = conn is None
    active = conn if conn is not None else get_connection()
    is_mysql = isinstance(active, MySQLConnectionAdapter)
    in_nested = active.in_transaction
    try:
        if not in_nested:
            if is_mysql:
                active.begin()
            else:
                active.execute("BEGIN IMMEDIATE;")
        yield active
        if not in_nested:
            if is_mysql:
                active.commit()
            else:
                active.execute("COMMIT;")
    except Exception:
        if not in_nested and active.in_transaction:
            if is_mysql:
                active.rollback()
            else:
                active.execute("ROLLBACK;")
        raise
    finally:
        if own_conn:
            active.close()


def _apply_sqlite_migrations(conn: sqlite3.Connection) -> None:
    """Tự động bổ sung các cột mới cho tệp SQLite cũ mà không làm mất dữ liệu."""
    migrations = [
        ("residents", "id_number_hash", "TEXT NULL"),
        ("users", "token_version", "INTEGER NOT NULL DEFAULT 1"),
        ("residence_records", "address", "TEXT NULL"),
        ("residence_records", "status", "TEXT NOT NULL DEFAULT 'ACTIVE'"),
        ("tickets", "attachment_name", "TEXT NULL"),
        ("tickets", "attachment_path", "TEXT NULL"),
        ("invoices", "unit_price", "TEXT NOT NULL DEFAULT '0.00'"),
        ("notifications", "effective_from", "TEXT NULL"),
        ("notifications", "effective_to", "TEXT NULL"),
    ]
    for table, col, ddl in migrations:
        existing_cols = {row[1] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
        if col not in existing_cols:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")
    conn.execute(
        "CREATE TABLE IF NOT EXISTS revoked_sessions (jti TEXT PRIMARY KEY, revoked_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')))"
    )
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_res_id_hash_uq ON residents(id_number_hash)")


def init_db(seed_data: bool = True, db_path: Path | None = None) -> None:
    if db_path is None and get_db_backend() == "mysql":
        schema_sql = SCHEMA_MYSQL_PATH.read_text(encoding="utf-8")
        with db_session() as conn:
            for stmt in schema_sql.split(";"):
                s = stmt.strip()
                if s and not s.upper().startswith(("CREATE DATABASE", "USE ")):
                    conn.execute(s)
            if seed_data:
                row = conn.execute("SELECT COUNT(*) AS cnt FROM users").fetchone()
                cnt = row["cnt"] if isinstance(row, dict) else row[0]
                if cnt == 0:
                    from app.db.seed import seed_database

                    seed_database(conn)
        return

    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with db_session(db_path) as conn:
        conn.executescript(schema_sql)
        _apply_sqlite_migrations(conn)
        # Bật WAL mode cho hiệu năng đọc/ghi đồng thời (NFR-01)
        conn.execute("PRAGMA journal_mode = WAL;")
        if seed_data:
            count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            if count == 0:
                from app.db.seed import seed_database

                seed_database(conn)
