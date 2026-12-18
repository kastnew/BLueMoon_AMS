"""DAO cho Tài khoản & Thu hồi phiên đăng nhập (UC001 - UC004)."""

from __future__ import annotations

from typing import Any

from app.core.crypto import decrypt_field
from app.dao.base_dao import execute_insert, execute_write, fetch_all, fetch_one, fetch_scalar
from app.db.database import MySQLConnectionAdapter


def _decrypt_user(row: dict[str, Any] | None) -> dict[str, Any] | None:
    if not row:
        return None
    if row.get("email"):
        row["email"] = decrypt_field(row["email"])
    if row.get("phone"):
        row["phone"] = decrypt_field(row["phone"])
    return row


def find_user_with_household_by_id(conn: Any, user_id: int) -> dict[str, Any] | None:
    row = fetch_one(
        conn,
        """
        SELECT u.*, h.household_code, a.apartment_number
        FROM users u
        LEFT JOIN households h ON h.id = u.household_id
        LEFT JOIN apartments a ON a.id = h.apartment_id
        WHERE u.id = ?
        """,
        (user_id,),
    )
    return _decrypt_user(row)


def find_user_by_username(conn: Any, username: str) -> dict[str, Any] | None:
    row = fetch_one(conn, "SELECT * FROM users WHERE username = ?", (username,))
    return _decrypt_user(row)


def find_user_by_id(conn: Any, user_id: int) -> dict[str, Any] | None:
    row = fetch_one(conn, "SELECT * FROM users WHERE id = ?", (user_id,))
    return _decrypt_user(row)


def find_household_id_by_code_or_apartment(conn: Any, code: str) -> int | None:
    row = fetch_one(
        conn,
        """
        SELECT h.id FROM households h
        LEFT JOIN apartments a ON a.id = h.apartment_id
        WHERE UPPER(h.household_code) = UPPER(?) OR UPPER(a.apartment_number) = UPPER(?)
        """,
        (code, code),
    )
    return int(row["id"]) if row else None


def insert_user(
    conn: Any,
    username: str,
    password_hash: str,
    full_name: str,
    email_enc: str | None,
    phone_enc: str | None,
    role: str,
    status: str,
    household_id: int | None,
    created_at: str,
) -> int:
    return execute_insert(
        conn,
        """
        INSERT INTO users (username, password_hash, full_name, email, phone, role, status, household_id, failed_login_attempts, token_version, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, 1, ?)
        """,
        (username, password_hash, full_name, email_enc, phone_enc, role, status, household_id, created_at),
    )


def update_login_failure(conn: Any, user_id: int, attempts: int, new_status: str) -> None:
    if new_status == "LOCKED":
        execute_write(
            conn,
            "UPDATE users SET failed_login_attempts = ?, status = ?, token_version = token_version + 1 WHERE id = ?",
            (attempts, new_status, user_id),
        )
    else:
        execute_write(
            conn,
            "UPDATE users SET failed_login_attempts = ?, status = ? WHERE id = ?",
            (attempts, new_status, user_id),
        )


def reset_login_failures(conn: Any, user_id: int) -> None:
    execute_write(conn, "UPDATE users SET failed_login_attempts = 0 WHERE id = ?", (user_id,))


def update_user_profile(conn: Any, user_id: int, full_name: str, email_enc: str | None, phone_enc: str | None) -> None:
    execute_write(
        conn,
        "UPDATE users SET full_name = ?, email = ?, phone = ? WHERE id = ?",
        (full_name, email_enc, phone_enc, user_id),
    )


def update_user_password(conn: Any, user_id: int, new_hash: str) -> None:
    execute_write(
        conn,
        "UPDATE users SET password_hash = ?, token_version = token_version + 1 WHERE id = ?",
        (new_hash, user_id),
    )


def revoke_session_jti(conn: Any, jti: str, revoked_at: str) -> None:
    sql = (
        "INSERT IGNORE INTO revoked_sessions (jti, revoked_at) VALUES (?, ?)"
        if isinstance(conn, MySQLConnectionAdapter)
        else "INSERT OR IGNORE INTO revoked_sessions (jti, revoked_at) VALUES (?, ?)"
    )
    execute_write(conn, sql, (jti, revoked_at))


def is_session_jti_revoked(conn: Any, jti: str) -> bool:
    return fetch_one(conn, "SELECT jti FROM revoked_sessions WHERE jti = ?", (jti,)) is not None


def count_active_admins(conn: Any, admin_role: str) -> int:
    return int(
        fetch_scalar(conn, "SELECT COUNT(*) FROM users WHERE role = ? AND status = 'ACTIVE'", (admin_role,), 0)
    )


def list_accounts_paginated(
    conn: Any,
    where_sql: str,
    params: list[Any],
    page_size: int,
    offset: int,
) -> tuple[int, int, list[dict[str, Any]]]:
    total = int(
        fetch_scalar(
            conn,
            f"SELECT COUNT(*) FROM users u LEFT JOIN households h ON h.id = u.household_id WHERE {where_sql}",
            params,
            0,
        )
    )
    pending_count = int(fetch_scalar(conn, "SELECT COUNT(*) FROM users WHERE status = 'PENDING'", (), 0))
    rows = fetch_all(
        conn,
        f"""
        SELECT u.id, u.username, u.full_name, u.email, u.phone, u.role, u.status,
               u.household_id, u.failed_login_attempts, u.created_at,
               h.household_code, a.apartment_number
        FROM users u
        LEFT JOIN households h ON h.id = u.household_id
        LEFT JOIN apartments a ON a.id = h.apartment_id
        WHERE {where_sql}
        ORDER BY CASE WHEN u.status = 'PENDING' THEN 0 ELSE 1 END, u.id DESC
        LIMIT ? OFFSET ?
        """,
        [*params, page_size, offset],
    )
    return total, pending_count, [_decrypt_user(r) for r in rows if r]  # type: ignore[misc]


def user_has_history(conn: Any, user_id: int) -> bool:
    return (
        int(fetch_scalar(conn, "SELECT COUNT(*) FROM tickets WHERE author_id = ? OR handler_id = ?", (user_id, user_id), 0)) > 0
        or int(fetch_scalar(conn, "SELECT COUNT(*) FROM payments WHERE collector_id = ?", (user_id,), 0)) > 0
        or int(fetch_scalar(conn, "SELECT COUNT(*) FROM audit_logs WHERE user_id = ?", (user_id,), 0)) > 0
        or int(fetch_scalar(conn, "SELECT COUNT(*) FROM notifications WHERE publisher_id = ?", (user_id,), 0)) > 0
    )
