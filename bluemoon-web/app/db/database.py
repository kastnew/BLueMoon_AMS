"""Quản lý kết nối SQLite, giao dịch nguyên tử (Transaction) và khởi tạo CSDL."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from app.core.config import SCHEMA_PATH, get_db_path


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    target = db_path or get_db_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), timeout=15.0, isolation_level=None, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA busy_timeout = 5000;")
    return conn


@contextmanager
def db_session(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    """Context manager mở và đóng kết nối đọc/ghi an toàn."""
    conn = get_connection(db_path)
    try:
        yield conn
    finally:
        conn.close()


@contextmanager
def transaction(conn: sqlite3.Connection | None = None) -> Iterator[sqlite3.Connection]:
    """Giao dịch nguyên tử (NFR-03): rollback tự động khi có ngoại lệ."""
    own_conn = conn is None
    active = conn if conn is not None else get_connection()
    in_nested = active.in_transaction
    try:
        if not in_nested:
            active.execute("BEGIN IMMEDIATE;")
        yield active
        if not in_nested:
            active.execute("COMMIT;")
    except Exception:
        if not in_nested and active.in_transaction:
            active.execute("ROLLBACK;")
        raise
    finally:
        if own_conn:
            active.close()


def init_db(seed_data: bool = True, db_path: Path | None = None) -> None:
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with db_session(db_path) as conn:
        conn.executescript(schema_sql)
        # Bật WAL mode cho hiệu năng đọc/ghi đồng thời (NFR-01)
        conn.execute("PRAGMA journal_mode = WAL;")
        if seed_data:
            count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            if count == 0:
                from app.db.seed import seed_database

                seed_database(conn)
