"""DAO cho Căn hộ, Hộ gia đình, Nhân khẩu, Hồ sơ cư trú & Nhập dữ liệu (UC005 - UC007)."""

from __future__ import annotations

from typing import Any

from app.core.crypto import decrypt_field
from app.dao.base_dao import execute_insert, execute_write, fetch_all, fetch_one, fetch_scalar
from app.db.database import MySQLConnectionAdapter


def _write_lock(conn: Any, for_update: bool) -> str:
    # SQLite đã khóa lượt ghi bằng BEGIN IMMEDIATE.
    return " FOR UPDATE" if for_update and isinstance(conn, MySQLConnectionAdapter) else ""


def decrypt_household(row: dict[str, Any] | None) -> dict[str, Any] | None:
    if row and row.get("phone"):
        row["phone"] = decrypt_field(row["phone"])
    return row


def decrypt_resident(row: dict[str, Any] | None) -> dict[str, Any] | None:
    if row and row.get("id_number"):
        row["id_number"] = decrypt_field(row["id_number"])
    return row


def find_apartment_by_id(conn: Any, apt_id: int, *, for_update: bool = False) -> dict[str, Any] | None:
    return fetch_one(conn, "SELECT * FROM apartments WHERE id = ?" + _write_lock(conn, for_update), (apt_id,))


def find_apartment_by_number(conn: Any, apt_num: str, exclude_id: int | None = None) -> dict[str, Any] | None:
    if exclude_id is not None:
        return fetch_one(
            conn, "SELECT * FROM apartments WHERE UPPER(apartment_number) = ? AND id != ?", (apt_num, exclude_id)
        )
    return fetch_one(conn, "SELECT * FROM apartments WHERE UPPER(apartment_number) = ?", (apt_num,))


def find_household_by_id(conn: Any, hh_id: int, *, for_update: bool = False) -> dict[str, Any] | None:
    return decrypt_household(fetch_one(conn, "SELECT * FROM households WHERE id = ?" + _write_lock(conn, for_update), (hh_id,)))


def find_active_household(
    conn: Any, apt_id: int, *, exclude_id: int | None = None, for_update: bool = False,
) -> dict[str, Any] | None:
    sql = "SELECT id FROM households WHERE apartment_id = ? AND status = 'ACTIVE'"
    params = (apt_id,)
    if exclude_id is not None:
        sql += " AND id <> ?"
        params = (apt_id, exclude_id)
    return fetch_one(conn, sql + " LIMIT 1" + _write_lock(conn, for_update), params)


def has_household_history(conn: Any, hh_id: int) -> bool:
    return any(
        fetch_one(conn, f"SELECT id FROM {table} WHERE household_id = ? LIMIT 1" + _write_lock(conn, True), (hh_id,))
        for table in ("invoices", "payments", "residents", "users", "tickets")
    )


def find_household_detail(conn: Any, hh_id: int) -> dict[str, Any] | None:
    row = fetch_one(
        conn,
        """
        SELECT h.*, a.apartment_number, a.floor, a.area, a.status AS apartment_status,
               r.full_name AS head_name
        FROM households h
        JOIN apartments a ON a.id = h.apartment_id
        LEFT JOIN residents r ON r.id = h.head_resident_id
        WHERE h.id = ?
        """,
        (hh_id,),
    )
    return decrypt_household(row)


def find_resident_by_id(conn: Any, resident_id: int, *, for_update: bool = False) -> dict[str, Any] | None:
    return decrypt_resident(fetch_one(conn, "SELECT * FROM residents WHERE id = ?" + _write_lock(conn, for_update), (resident_id,)))


def find_resident_with_household(conn: Any, resident_id: int) -> dict[str, Any] | None:
    row = fetch_one(
        conn,
        """
        SELECT r.*, h.household_code, a.apartment_number
        FROM residents r
        JOIN households h ON h.id = r.household_id
        JOIN apartments a ON a.id = h.apartment_id
        WHERE r.id = ?
        """,
        (resident_id,),
    )
    return decrypt_resident(row)


def find_resident_by_id_hash(conn: Any, id_hash: str, exclude_id: int | None = None) -> dict[str, Any] | None:
    if exclude_id is not None:
        return fetch_one(
            conn, "SELECT id FROM residents WHERE id_number_hash = ? AND id != ?", (id_hash, exclude_id)
        )
    return fetch_one(conn, "SELECT id FROM residents WHERE id_number_hash = ?", (id_hash,))


def find_overlapping_residence_record(
    conn: Any,
    resident_id: int,
    from_date: str,
    to_date: str,
    *, exclude_record_id: int | None = None,
) -> dict[str, Any] | None:
    """Kiểm tra khoảng ngày thực tế sau khi đã khóa nhân khẩu trong giao dịch."""
    params: list[Any] = [resident_id, to_date, from_date]
    sql = """
        SELECT id, type, from_date, to_date FROM residence_records
        WHERE resident_id = ? AND type IN ('TAM_TRU', 'TAM_VANG')
          AND from_date <= ? AND (to_date IS NULL OR to_date >= ?)
    """
    if exclude_record_id is not None:
        sql += " AND id != ?"
        params.append(exclude_record_id)
    return fetch_one(conn, sql + " ORDER BY from_date, id LIMIT 1" + _write_lock(conn, True), params)


def lock_residence_record(conn: Any, record_id: int) -> dict[str, Any] | None:
    return fetch_one(conn, "SELECT * FROM residence_records WHERE id = ?" + _write_lock(conn, True), (record_id,))


def find_residence_record_by_id(conn: Any, record_id: int) -> dict[str, Any] | None:
    return fetch_one(
        conn,
        """
        SELECT rr.*, r.full_name AS resident_name, r.household_id, h.household_code, a.apartment_number
        FROM residence_records rr
        JOIN residents r ON r.id = rr.resident_id
        JOIN households h ON h.id = r.household_id
        JOIN apartments a ON a.id = h.apartment_id
        WHERE rr.id = ?
        """,
        (record_id,),
    )


def insert_residence_record(
    conn: Any,
    resident_id: int,
    rtype: str,
    from_date: str,
    to_date: str | None,
    address: str | None,
    reason: str | None,
    status: str = "ACTIVE",
) -> int:
    return execute_insert(
        conn,
        """
        INSERT INTO residence_records (resident_id, type, from_date, to_date, address, reason, status)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (resident_id, rtype, from_date, to_date, address, reason, status),
    )


def update_residence_record(
    conn: Any,
    record_id: int,
    to_date: str | None,
    address: str | None,
    reason: str | None,
    status: str,
) -> None:
    execute_write(
        conn,
        "UPDATE residence_records SET to_date = ?, address = ?, reason = ?, status = ? WHERE id = ?",
        (to_date, address, reason, status, record_id),
    )


def insert_import_history(
    conn: Any,
    data_type: str,
    file_name: str,
    valid_rows: int,
    error_rows: int,
    imported_by: int,
    created_at: str,
) -> int:
    return execute_insert(
        conn,
        """
        INSERT INTO import_histories (data_type, file_name, valid_rows, error_rows, imported_by, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (data_type, file_name, valid_rows, error_rows, imported_by, created_at),
    )


def list_import_histories(conn: Any, limit: int = 50) -> list[dict[str, Any]]:
    return fetch_all(
        conn,
        """
        SELECT ih.*, u.username AS imported_by_username, u.full_name AS imported_by_name
        FROM import_histories ih
        LEFT JOIN users u ON u.id = ih.imported_by
        ORDER BY ih.id DESC
        LIMIT ?
        """,
        (limit,),
    )


def count_rows(conn: Any, sql: str, params: list[Any] | tuple[Any, ...] = ()) -> int:
    return int(fetch_scalar(conn, sql, params, 0))
