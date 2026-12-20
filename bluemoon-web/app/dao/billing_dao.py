"""DAO cho Danh mục khoản thu, Hóa đơn, Thanh toán & Chốt sổ công nợ (UC010 - UC015)."""

from __future__ import annotations

import sqlite3
from typing import Any

import pymysql

from app.core.security import ConflictError
from app.dao.base_dao import execute_insert, execute_write, fetch_all, fetch_one, fetch_scalar
from app.db.database import MySQLConnectionAdapter


def ensure_reference_available(conn: Any, reference_code: str | None) -> None:
    if reference_code and conn.execute(
        """
        SELECT id FROM payments WHERE UPPER(TRIM(reference_code)) = UPPER(?)
          AND status IN ('PENDING_RECONCILIATION', 'CONFIRMED')
        """,
        (reference_code,),
    ).fetchone():
        raise ConflictError(
            "Mã tham chiếu đang chờ đối soát hoặc đã được xác nhận.", field="reference_code",
        )


def insert_payment(
    conn: Any, *, receipt_code: str, household_id: int, invoice_id: int | None,
    fee_category_id: int, amount: str, method: str, reference_code: str | None,
    paid_at: str, collector_id: int | None, status: str,
) -> int:
    try:
        return execute_insert(
            conn,
            """
            INSERT INTO payments (receipt_code, household_id, invoice_id, fee_category_id,
                                  amount, method, reference_code, paid_at, collector_id, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (receipt_code, household_id, invoice_id, fee_category_id, amount, method,
             reference_code, paid_at, collector_id, status),
        )
    except (sqlite3.IntegrityError, pymysql.IntegrityError) as exc:
        if "uq_payments_active_reference" not in str(exc):
            raise
        raise ConflictError(
            "Mã tham chiếu đang chờ đối soát hoặc đã được xác nhận.",
            field="reference_code",
        ) from exc


def list_fee_categories(conn: Any, where_sql: str, params: list[Any]) -> list[dict[str, Any]]:
    return fetch_all(
        conn,
        f"""
        SELECT fc.*,
               (SELECT COUNT(*) FROM invoices i WHERE i.fee_category_id = fc.id) AS invoice_count,
               (SELECT COUNT(*) FROM payments p WHERE p.fee_category_id = fc.id AND p.status = 'CONFIRMED') AS payment_count
        FROM fee_categories fc
        WHERE {where_sql}
        ORDER BY CASE WHEN fc.type = 'BAT_BUOC_DIEN_TICH' THEN 0 ELSE 1 END, fc.id DESC
        """,
        params,
    )


def find_fee_category_by_id(conn: Any, fee_id: int, *, for_update: bool = False) -> dict[str, Any] | None:
    # SQLite đã khóa lượt ghi bằng BEGIN IMMEDIATE trong transaction().
    lock = " FOR UPDATE" if for_update and isinstance(conn, MySQLConnectionAdapter) else ""
    return fetch_one(conn, f"SELECT * FROM fee_categories WHERE id = ?{lock}", (fee_id,))


def list_fee_prices(conn: Any, fee_id: int) -> list[dict[str, Any]]:
    return fetch_all(
        conn,
        "SELECT * FROM fee_category_prices WHERE fee_category_id = ? ORDER BY start_date",
        (fee_id,),
    )


def list_billable_fee_prices(
    conn: Any, first_day: str, last_day: str, fee_id: int | None = None,
) -> list[dict[str, Any]]:
    fee_filter = " AND id = ?" if fee_id is not None else ""
    params: list[str | int] = [first_day, first_day, last_day, first_day]
    if fee_id is not None:
        params.append(fee_id)
    return fetch_all(
        conn,
        f"""
        WITH eligible_fees AS (
            SELECT id, name, due_day,
                   CASE WHEN start_date > ? THEN start_date ELSE ? END AS price_date
            FROM fee_categories
            WHERE type = 'BAT_BUOC_DIEN_TICH' AND status = 'ACTIVE'
              AND start_date <= ? AND (end_date IS NULL OR end_date >= ?){fee_filter}
        )
        SELECT f.id, f.name, f.due_day, p.unit_price
        FROM eligible_fees f
        JOIN fee_category_prices p ON p.fee_category_id = f.id
         AND p.start_date <= f.price_date
         AND (p.end_date IS NULL OR p.end_date >= f.price_date)
        ORDER BY f.id
        """,
        params,
    )


def insert_fee_price(
    conn: Any, fee_id: int, unit_price: str, start_date: str, end_date: str | None,
) -> None:
    execute_write(
        conn,
        """
        INSERT INTO fee_category_prices (fee_category_id, unit_price, start_date, end_date)
        VALUES (?, ?, ?, ?)
        """,
        (fee_id, unit_price, start_date, end_date),
    )


def update_fee_price_end(conn: Any, fee_id: int, start_date: str, end_date: str | None) -> None:
    execute_write(
        conn,
        "UPDATE fee_category_prices SET end_date = ? WHERE fee_category_id = ? AND start_date = ?",
        (end_date, fee_id, start_date),
    )


def insert_invoice(
    conn: Any,
    household_id: int,
    fee_category_id: int,
    billing_month: str,
    area: str,
    unit_price: str,
    amount: str,
    previous_debt: str,
    due_date: str,
) -> int:
    return execute_insert(
        conn,
        """
        INSERT INTO invoices (household_id, fee_category_id, billing_month, area, unit_price, amount, previous_debt, paid_amount, due_date, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, '0.00', ?, 'UNPAID')
        """,
        (household_id, fee_category_id, billing_month, area, unit_price, amount, previous_debt, due_date),
    )


def find_invoice_by_id(conn: Any, invoice_id: int, *, for_update: bool = False) -> dict[str, Any] | None:
    # Dùng trong giao dịch ghi thu. SQLite khóa lượt ghi qua BEGIN IMMEDIATE.
    lock = " FOR UPDATE" if for_update and isinstance(conn, MySQLConnectionAdapter) else ""
    return fetch_one(conn, f"SELECT * FROM invoices WHERE id = ?{lock}", (invoice_id,))


def update_invoice_paid(conn: Any, invoice_id: int, paid_amount: str, status: str) -> None:
    execute_write(
        conn,
        "UPDATE invoices SET paid_amount = ?, status = ? WHERE id = ?",
        (paid_amount, status, invoice_id),
    )


def find_debt_closing_by_month(conn: Any, billing_month: str) -> dict[str, Any] | None:
    return fetch_one(conn, "SELECT * FROM debt_closings WHERE billing_month = ?", (billing_month,))


def count_pending_reconciliation_for_month(conn: Any, billing_month: str) -> int:
    return int(
        fetch_scalar(
            conn,
            """
            SELECT COUNT(*)
            FROM payments p
            LEFT JOIN invoices i ON i.id = p.invoice_id
            WHERE p.status = 'PENDING_RECONCILIATION'
              AND (i.billing_month = ? OR (p.invoice_id IS NULL AND substr(p.paid_at, 1, 7) = ?))
            """,
            (billing_month, billing_month),
            0,
        )
    )


def insert_debt_closing(
    conn: Any,
    billing_month: str,
    total_receivable: str,
    total_collected: str,
    total_remaining: str,
    closed_by: int,
    closed_at: str,
) -> int:
    return execute_insert(
        conn,
        """
        INSERT INTO debt_closings (billing_month, total_receivable, total_collected, total_remaining, closed_by, closed_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (billing_month, total_receivable, total_collected, total_remaining, closed_by, closed_at),
    )


def list_debt_closings(conn: Any) -> list[dict[str, Any]]:
    return fetch_all(
        conn,
        """
        SELECT dc.*, u.full_name AS closed_by_name, u.username AS closed_by_username
        FROM debt_closings dc
        LEFT JOIN users u ON u.id = dc.closed_by
        ORDER BY dc.billing_month DESC
        """,
    )
