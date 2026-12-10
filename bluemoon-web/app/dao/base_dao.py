"""Lớp tiện ích nền cho tầng DAO, hỗ trợ cả SQLite và MySQLConnectionAdapter."""

from __future__ import annotations

from typing import Any, Sequence


def row_to_dict(row: Any) -> dict[str, Any] | None:
    if row is None:
        return None
    return dict(row)


def fetch_one(conn: Any, sql: str, params: Sequence[Any] = ()) -> dict[str, Any] | None:
    row = conn.execute(sql, params).fetchone()
    return dict(row) if row is not None else None


def fetch_all(conn: Any, sql: str, params: Sequence[Any] = ()) -> list[dict[str, Any]]:
    rows = conn.execute(sql, params).fetchall()
    return [dict(r) for r in rows]


def fetch_scalar(conn: Any, sql: str, params: Sequence[Any] = (), default: Any = 0) -> Any:
    row = conn.execute(sql, params).fetchone()
    if row is None:
        return default
    if isinstance(row, dict):
        return next(iter(row.values()), default)
    return row[0]


def execute_insert(conn: Any, sql: str, params: Sequence[Any] = ()) -> int:
    cur = conn.execute(sql, params)
    return int(cur.lastrowid)


def execute_write(conn: Any, sql: str, params: Sequence[Any] = ()) -> None:
    conn.execute(sql, params)
