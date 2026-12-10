"""DAO cho Nhật ký hoạt động, Cảnh báo an ninh & Sao lưu/Phục hồi (UC019 - UC020)."""

from __future__ import annotations

from typing import Any

from app.dao.base_dao import execute_insert, execute_write, fetch_all, fetch_one, fetch_scalar


def insert_audit_log(
    conn: Any,
    user_id: int | None,
    action: str,
    target: str,
    result: str,
    is_alert: int,
    created_at: str,
) -> int:
    return execute_insert(
        conn,
        """
        INSERT INTO audit_logs (user_id, action, target, result, is_alert, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (user_id, action[:50], target[:120], result[:255], is_alert, created_at),
    )


def list_audit_logs_paginated(
    conn: Any,
    where_sql: str,
    params: list[Any],
    page_size: int,
    offset: int,
) -> tuple[int, int, list[dict[str, Any]], list[str]]:
    total = int(
        fetch_scalar(
            conn,
            f"SELECT COUNT(*) FROM audit_logs a LEFT JOIN users u ON u.id = a.user_id WHERE {where_sql}",
            params,
            0,
        )
    )
    alert_count = int(fetch_scalar(conn, "SELECT COUNT(*) FROM audit_logs WHERE is_alert = 1", (), 0))
    rows = fetch_all(
        conn,
        f"""
        SELECT a.id, a.user_id, u.username, u.full_name, a.action, a.target, a.result, a.is_alert, a.created_at
        FROM audit_logs a
        LEFT JOIN users u ON u.id = a.user_id
        WHERE {where_sql}
        ORDER BY a.id DESC
        LIMIT ? OFFSET ?
        """,
        [*params, page_size, offset],
    )
    actions = [
        r["action"]
        for r in fetch_all(conn, "SELECT DISTINCT action FROM audit_logs ORDER BY action")
    ]
    return total, alert_count, rows, actions


def list_all_backups(conn: Any) -> list[dict[str, Any]]:
    return fetch_all(
        conn,
        """
        SELECT b.*, u.username AS created_by_username, u.full_name AS created_by_name
        FROM backups b
        LEFT JOIN users u ON u.id = b.created_by
        ORDER BY b.id DESC
        """,
    )


def find_latest_verified_backup(conn: Any) -> dict[str, Any] | None:
    return fetch_one(
        conn,
        "SELECT * FROM backups WHERE status = 'VERIFIED' ORDER BY created_at DESC, id DESC LIMIT 1",
    )


def find_backup_by_id(conn: Any, backup_id: int) -> dict[str, Any] | None:
    return fetch_one(
        conn,
        """
        SELECT b.*, u.username AS created_by_username, u.full_name AS created_by_name
        FROM backups b LEFT JOIN users u ON u.id = b.created_by WHERE b.id = ?
        """,
        (backup_id,),
    )


def insert_backup(
    conn: Any,
    file_name: str,
    backup_type: str,
    status: str,
    created_by: int | None,
    created_at: str,
) -> int:
    return execute_insert(
        conn,
        "INSERT INTO backups (file_name, type, status, created_by, created_at) VALUES (?, ?, ?, ?, ?)",
        (file_name, backup_type, status, created_by, created_at),
    )


def update_backup_status(conn: Any, backup_id: int, status: str) -> None:
    execute_write(conn, "UPDATE backups SET status = ? WHERE id = ?", (status, backup_id))
