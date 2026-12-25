"""DAO cho Thông báo điện tử & Nội quy chung cư (UC017 - UC018)."""

from __future__ import annotations

from typing import Any

from app.dao.base_dao import execute_insert, execute_write, fetch_all, fetch_one, fetch_scalar
from app.db.database import MySQLConnectionAdapter


def effective_on_condition(conn: Any, alias: str) -> str:
    """Điều kiện còn hiệu lực, nhận hai tham số cùng là ngày xét. SQLite cũ có thể lưu chuỗi rỗng, MySQL thì không."""
    empty_from, empty_to = (
        ("", "") if isinstance(conn, MySQLConnectionAdapter)
        else (f" OR {alias}.effective_from = ''", f" OR {alias}.effective_to = ''")
    )
    return (
        f"({alias}.effective_from IS NULL{empty_from} OR {alias}.effective_from <= ?)"
        f" AND ({alias}.effective_to IS NULL{empty_to} OR {alias}.effective_to >= ?)"
    )


def find_duplicate_event_notification(
    conn: Any,
    ntype: str,
    target_group: str,
    related_entity_id: int,
    title: str,
    content: str,
) -> dict[str, Any] | None:
    return fetch_one(
        conn,
        """
        SELECT id FROM notifications
        WHERE type = ? AND target_group = ? AND related_entity_id = ? AND status = 'PUBLISHED'
          AND title = ? AND content = ?
        """,
        (ntype, target_group, related_entity_id, title, content),
    )


def insert_notification(
    conn: Any,
    title: str,
    content: str,
    ntype: str,
    target_group: str,
    related_entity_id: int | None,
    publisher_id: int | None,
    effective_from: str | None,
    effective_to: str | None,
    status: str,
    created_at: str,
) -> int:
    return execute_insert(
        conn,
        """
        INSERT INTO notifications (title, content, type, target_group, related_entity_id, publisher_id, effective_from, effective_to, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (title, content, ntype, target_group, related_entity_id, publisher_id, effective_from, effective_to, status, created_at),
    )


def find_notification_by_id(conn: Any, noti_id: int) -> dict[str, Any] | None:
    return fetch_one(
        conn,
        "SELECT n.*, u.full_name AS publisher_name FROM notifications n LEFT JOIN users u ON u.id = n.publisher_id WHERE n.id = ?",
        (noti_id,),
    )


def update_notification(
    conn: Any,
    noti_id: int,
    title: str,
    content: str,
    ntype: str,
    target_group: str,
    effective_from: str | None,
    effective_to: str | None,
    status: str,
) -> None:
    execute_write(
        conn,
        """
        UPDATE notifications
        SET title = ?, content = ?, type = ?, target_group = ?, effective_from = ?, effective_to = ?, status = ?
        WHERE id = ?
        """,
        (title, content, ntype, target_group, effective_from, effective_to, status, noti_id),
    )


def revoke_notification(conn: Any, noti_id: int) -> None:
    execute_write(conn, "UPDATE notifications SET status = 'REVOKED' WHERE id = ?", (noti_id,))


def list_notifications_paginated(
    conn: Any,
    where_sql: str,
    params: list[Any],
    page_size: int,
    offset: int,
) -> tuple[int, list[dict[str, Any]]]:
    total = int(fetch_scalar(conn, f"SELECT COUNT(*) FROM notifications n WHERE {where_sql}", params, 0))
    rows = fetch_all(
        conn,
        f"""
        SELECT n.*, u.full_name AS publisher_name
        FROM notifications n
        LEFT JOIN users u ON u.id = n.publisher_id
        WHERE {where_sql}
        ORDER BY n.id DESC
        LIMIT ? OFFSET ?
        """,
        [*params, page_size, offset],
    )
    return total, rows
