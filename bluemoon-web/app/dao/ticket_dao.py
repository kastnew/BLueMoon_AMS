"""DAO cho Yêu cầu / Phản ánh Ticket & Đính kèm chứng từ (UC008 - UC009)."""

from __future__ import annotations

from typing import Any

from app.dao.base_dao import execute_insert, execute_write, fetch_all, fetch_one, fetch_scalar
from app.db.database import MySQLConnectionAdapter


def list_tickets_paginated(
    conn: Any,
    where_sql: str,
    params: list[Any],
    pending_where: str,
    pending_params: list[Any],
    page_size: int,
    offset: int,
) -> tuple[int, int, list[dict[str, Any]]]:
    total = int(
        fetch_scalar(
            conn,
            f"""
            SELECT COUNT(*) FROM tickets t
            JOIN households h ON h.id = t.household_id
            JOIN apartments a ON a.id = h.apartment_id
            WHERE {where_sql}
            """,
            params,
            0,
        )
    )
    pending_count = int(fetch_scalar(conn, pending_where, pending_params, 0))
    rows = fetch_all(
        conn,
        f"""
        SELECT t.*, h.household_code, a.apartment_number,
               au.full_name AS author_name, hu.full_name AS handler_name
        FROM tickets t
        JOIN households h ON h.id = t.household_id
        JOIN apartments a ON a.id = h.apartment_id
        LEFT JOIN users au ON au.id = t.author_id
        LEFT JOIN users hu ON hu.id = t.handler_id
        WHERE {where_sql}
        ORDER BY CASE WHEN t.status = 'PENDING' THEN 0 WHEN t.status = 'NEED_INFO' THEN 1 ELSE 2 END, t.id DESC
        LIMIT ? OFFSET ?
        """,
        [*params, page_size, offset],
    )
    return total, pending_count, rows


def find_ticket_detail(conn: Any, ticket_id: int) -> dict[str, Any] | None:
    return fetch_one(
        conn,
        """
        SELECT t.*, h.household_code, a.apartment_number,
               au.full_name AS author_name, hu.full_name AS handler_name
        FROM tickets t
        JOIN households h ON h.id = t.household_id
        JOIN apartments a ON a.id = h.apartment_id
        LEFT JOIN users au ON au.id = t.author_id
        LEFT JOIN users hu ON hu.id = t.handler_id
        WHERE t.id = ?
        """,
        (ticket_id,),
    )


def find_ticket_by_id(conn: Any, ticket_id: int, *, for_update: bool = False) -> dict[str, Any] | None:
    lock = " FOR UPDATE" if for_update and isinstance(conn, MySQLConnectionAdapter) else ""
    return fetch_one(conn, "SELECT * FROM tickets WHERE id = ?" + lock, (ticket_id,))


def find_duplicate_open_ticket(conn: Any, household_id: int, ttype: str, title: str) -> dict[str, Any] | None:
    return fetch_one(
        conn,
        """
        SELECT id, status FROM tickets
        WHERE household_id = ? AND type = ? AND LOWER(title) = LOWER(?) AND status IN ('PENDING', 'NEED_INFO')
        """,
        (household_id, ttype, title),
    )


def insert_ticket(
    conn: Any,
    ttype: str,
    title: str,
    content: str,
    household_id: int,
    author_id: int,
    proposed_data: str | None,
    attachment_name: str | None,
    attachment_path: str | None,
    created_at: str,
) -> int:
    return execute_insert(
        conn,
        """
        INSERT INTO tickets (type, title, content, household_id, author_id, proposed_data, attachment_name, attachment_path, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'PENDING', ?)
        """,
        (ttype, title, content, household_id, author_id, proposed_data, attachment_name, attachment_path, created_at),
    )


def update_ticket_supplement(
    conn: Any, ticket_id: int, content: str, attachment_name: str | None, attachment_path: str | None,
) -> None:
    execute_write(
        conn,
        """
        UPDATE tickets
        SET content = ?, attachment_name = ?, attachment_path = ?, status = 'PENDING'
        WHERE id = ?
        """,
        (content, attachment_name, attachment_path, ticket_id),
    )


def update_ticket_decision(
    conn: Any,
    ticket_id: int,
    status: str,
    response: str,
    handler_id: int,
    responded_at: str,
) -> None:
    execute_write(
        conn,
        """
        UPDATE tickets
        SET status = ?, response = ?, handler_id = ?, responded_at = ?
        WHERE id = ?
        """,
        (status, response, handler_id, responded_at, ticket_id),
    )
