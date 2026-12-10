"""DAO cho Danh mục khoản thu, Hóa đơn, Thanh toán & Chốt sổ công nợ (UC010 - UC015)."""

from __future__ import annotations

from typing import Any

from app.dao.base_dao import execute_insert, execute_write, fetch_all, fetch_one, fetch_scalar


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


def find_fee_category_by_id(conn: Any, fee_id: int) -> dict[str, Any] | None:
    return fetch_one(conn, "SELECT * FROM fee_categories WHERE id = ?", (fee_id,))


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


def find_invoice_by_id(conn: Any, invoice_id: int) -> dict[str, Any] | None:
    return fetch_one(conn, "SELECT * FROM invoices WHERE id = ?", (invoice_id,))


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
