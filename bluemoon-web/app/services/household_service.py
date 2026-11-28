"""Tầng Service xử lý Căn hộ, Hộ gia đình, Nhân khẩu, Tạm trú/Tạm vắng & Nhập CSV (UC005 - UC007)."""

from __future__ import annotations

import csv
import io
from datetime import date
from decimal import Decimal
from typing import Any

from app.core.config import ROLE_ADMIN, ROLE_RESIDENT, ROLE_TREASURER
from app.core.formatting import (
    calculate_age_on,
    dec_str,
    local_now_iso,
    mask_cccd,
    parse_date,
    to_decimal,
    validate_cccd,
    validate_phone,
)
from app.core.security import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ValidationError,
    require_active_user,
    require_role,
)
from app.db.database import db_session, transaction
from app.services.system_service import log_action, log_action_safe

VALID_APT_STATUS = {"OCCUPIED", "VACANT", "INACTIVE"}
VALID_HH_STATUS = {"ACTIVE", "MOVED_OUT", "INACTIVE"}
VALID_RES_STATUS = {"THUONG_TRU", "TAM_TRU", "TAM_VANG", "CHUYEN_DI", "INACTIVE"}
VALID_REC_TYPES = {"TAM_TRU", "TAM_VANG", "CHUYEN_DEN", "CHUYEN_DI", "THAY_DOI"}


# ============================================================================
# 1. CĂN HỘ (UC005)
# ============================================================================

def list_apartments(
    actor: dict[str, Any] | None,
    keyword: str | None = None,
    status: str | None = None,
    floor: int | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    require_role(actor, ROLE_ADMIN, ROLE_TREASURER)
    where = ["1=1"]
    params: list[Any] = []
    if keyword and keyword.strip():
        kw = f"%{keyword.strip()}%"
        where.append("(a.apartment_number LIKE ? OR COALESCE(h.household_code, '') LIKE ?)")
        params.extend([kw, kw])
    if status and status.strip():
        where.append("a.status = ?")
        params.append(status.strip().upper())
    if floor is not None:
        where.append("a.floor = ?")
        params.append(int(floor))

    where_sql = " AND ".join(where)
    offset = max(0, (page - 1) * page_size)

    with db_session() as conn:
        total = conn.execute(
            f"""
            SELECT COUNT(*) FROM apartments a
            LEFT JOIN households h ON h.apartment_id = a.id AND h.status = 'ACTIVE'
            WHERE {where_sql}
            """,
            params,
        ).fetchone()[0]
        rows = conn.execute(
            f"""
            SELECT a.*, h.id AS active_household_id, h.household_code AS active_household_code
            FROM apartments a
            LEFT JOIN households h ON h.apartment_id = a.id AND h.status = 'ACTIVE'
            WHERE {where_sql}
            ORDER BY a.floor ASC, a.apartment_number ASC
            LIMIT ? OFFSET ?
            """,
            [*params, page_size, offset],
        ).fetchall()
    return {"items": [dict(r) for r in rows], "total": int(total), "page": page, "page_size": page_size}


def create_apartment(actor: dict[str, Any] | None, data: dict[str, Any]) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    apt_num = (data.get("apartment_number") or "").strip().upper()
    if not apt_num:
        raise ValidationError("Mã căn hộ không được để trống.", field="apartment_number")
    try:
        floor = int(data.get("floor"))
    except (TypeError, ValueError) as exc:
        raise ValidationError("Tầng phải là số nguyên từ 1 đến 30.", field="floor") from exc
    if floor < 1 or floor > 30:
        raise ValidationError("Chung cư BlueMoon gồm 30 tầng (tầng hợp lệ từ 1 đến 30).", field="floor")

    area = to_decimal(data.get("area"), field="area")
    if area <= Decimal("0.00"):
        raise ValidationError("Diện tích căn hộ phải lớn hơn 0 m².", field="area")
    status = (data.get("status") or "VACANT").strip().upper()
    if status not in VALID_APT_STATUS:
        raise ValidationError("Trạng thái căn hộ không hợp lệ.", field="status")

    with db_session() as conn:
        if conn.execute("SELECT id FROM apartments WHERE UPPER(apartment_number) = ?", (apt_num,)).fetchone():
            raise ConflictError(f"Mã căn hộ '{apt_num}' đã tồn tại.", field="apartment_number")

    with transaction() as conn:
        cur = conn.execute(
            "INSERT INTO apartments (apartment_number, floor, area, status) VALUES (?, ?, ?, ?)",
            (apt_num, floor, dec_str(area), status),
        )
        aid = int(cur.lastrowid)
        log_action(conn, admin["id"], "APARTMENT_CREATE", f"apt:{apt_num}", f"AREA:{dec_str(area)}", is_alert=False)
        row = conn.execute("SELECT * FROM apartments WHERE id = ?", (aid,)).fetchone()
    return dict(row)


def update_apartment(actor: dict[str, Any] | None, apt_id: int, data: dict[str, Any]) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    with db_session() as conn:
        existing = conn.execute("SELECT * FROM apartments WHERE id = ?", (apt_id,)).fetchone()
        if not existing:
            raise NotFoundError(f"Không tìm thấy căn hộ #{apt_id}.")
        apt_num = (data.get("apartment_number") or existing["apartment_number"]).strip().upper()
        if not apt_num:
            raise ValidationError("Mã căn hộ không được để trống.", field="apartment_number")
        try:
            floor = int(data.get("floor") if data.get("floor") is not None else existing["floor"])
        except (TypeError, ValueError) as exc:
            raise ValidationError("Tầng phải là số nguyên từ 1 đến 30.", field="floor") from exc
        if floor < 1 or floor > 30:
            raise ValidationError("Tầng hợp lệ phải nằm trong khoảng 1–30.", field="floor")
        area = to_decimal(data.get("area") if data.get("area") is not None else existing["area"], field="area")
        if area <= Decimal("0.00"):
            raise ValidationError("Diện tích căn hộ phải lớn hơn 0 m².", field="area")
        status = (data.get("status") or existing["status"]).strip().upper()
        if status not in VALID_APT_STATUS:
            raise ValidationError("Trạng thái căn hộ không hợp lệ.", field="status")

        dup = conn.execute(
            "SELECT id FROM apartments WHERE UPPER(apartment_number) = ? AND id != ?",
            (apt_num, apt_id),
        ).fetchone()
        if dup:
            raise ConflictError(f"Mã căn hộ '{apt_num}' đã tồn tại.", field="apartment_number")

    # UC005 6d: Đổi diện tích căn hộ chỉ áp dụng cho kỳ mới, không hồi tố hóa đơn đã phát hành
    with transaction() as conn:
        conn.execute(
            "UPDATE apartments SET apartment_number = ?, floor = ?, area = ?, status = ? WHERE id = ?",
            (apt_num, floor, dec_str(area), status, apt_id),
        )
        log_action(
            conn,
            admin["id"],
            "APARTMENT_UPDATE",
            f"apt:{apt_num}",
            f"AREA:{dec_str(area)},STATUS:{status}",
            is_alert=False,
        )
        row = conn.execute("SELECT * FROM apartments WHERE id = ?", (apt_id,)).fetchone()
    return dict(row)


def deactivate_apartment(actor: dict[str, Any] | None, apt_id: int) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    with db_session() as conn:
        existing = conn.execute("SELECT * FROM apartments WHERE id = ?", (apt_id,)).fetchone()
        if not existing:
            raise NotFoundError(f"Không tìm thấy căn hộ #{apt_id}.")
        active_hh = conn.execute(
            "SELECT id FROM households WHERE apartment_id = ? AND status = 'ACTIVE'", (apt_id,)
        ).fetchone()
        if active_hh:
            raise ConflictError("Không thể ngừng sử dụng căn hộ đang có hộ gia đình cư trú.")
        has_hh = conn.execute("SELECT COUNT(*) FROM households WHERE apartment_id = ?", (apt_id,)).fetchone()[0] > 0

    with transaction() as conn:
        if has_hh:
            conn.execute("UPDATE apartments SET status = 'INACTIVE' WHERE id = ?", (apt_id,))
            log_action(conn, admin["id"], "APARTMENT_DISABLE", f"apt:{existing['apartment_number']}", "INACTIVE", is_alert=False)
            return {"id": apt_id, "action": "INACTIVE", "message": "Đã chuyển căn hộ sang trạng thái Ngừng sử dụng."}
        conn.execute("DELETE FROM apartments WHERE id = ?", (apt_id,))
        log_action(conn, admin["id"], "APARTMENT_DELETE", f"apt:{existing['apartment_number']}", "DELETED", is_alert=False)
        return {"id": apt_id, "action": "DELETED", "message": "Đã xóa căn hộ."}


# ============================================================================
# 2. HỘ GIA ĐÌNH (UC005, UC006)
# ============================================================================

def list_households(
    actor: dict[str, Any] | None,
    keyword: str | None = None,
    status: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    user = require_active_user(actor)
    where = ["1=1"]
    params: list[Any] = []

    if user["role"] == ROLE_RESIDENT:
        if not user.get("household_id"):
            raise ForbiddenError("Tài khoản chưa được liên kết với hộ gia đình.")
        where.append("h.id = ?")
        params.append(user["household_id"])

    if keyword and keyword.strip():
        kw = f"%{keyword.strip()}%"
        where.append(
            """(h.household_code LIKE ? OR a.apartment_number LIKE ? OR COALESCE(r.full_name, '') LIKE ?
                OR EXISTS (SELECT 1 FROM residents rx WHERE rx.household_id = h.id AND (rx.full_name LIKE ? OR COALESCE(rx.id_number, '') LIKE ?)))"""
        )
        params.extend([kw, kw, kw, kw, kw])
    if status and status.strip():
        where.append("h.status = ?")
        params.append(status.strip().upper())

    where_sql = " AND ".join(where)
    offset = max(0, (page - 1) * page_size)

    with db_session() as conn:
        total = conn.execute(
            f"""
            SELECT COUNT(*) FROM households h
            JOIN apartments a ON a.id = h.apartment_id
            LEFT JOIN residents r ON r.id = h.head_resident_id
            WHERE {where_sql}
            """,
            params,
        ).fetchone()[0]
        rows = conn.execute(
            f"""
            SELECT h.id, h.household_code, h.apartment_id, h.head_resident_id, h.phone, h.status,
                   a.apartment_number, a.floor, a.area,
                   r.full_name AS head_name,
                   (SELECT COUNT(*) FROM residents rx WHERE rx.household_id = h.id AND rx.status NOT IN ('CHUYEN_DI', 'INACTIVE')) AS member_count,
                   (SELECT COUNT(*) FROM residents rx WHERE rx.household_id = h.id AND rx.status = 'TAM_TRU') AS temp_resident_count
            FROM households h
            JOIN apartments a ON a.id = h.apartment_id
            LEFT JOIN residents r ON r.id = h.head_resident_id
            WHERE {where_sql}
            ORDER BY a.floor ASC, a.apartment_number ASC
            LIMIT ? OFFSET ?
            """,
            [*params, page_size, offset],
        ).fetchall()

    return {"items": [dict(r) for r in rows], "total": int(total), "page": page, "page_size": page_size}


def get_household_detail(actor: dict[str, Any] | None, household_id: int) -> dict[str, Any]:
    user = require_active_user(actor)
    if user["role"] == ROLE_RESIDENT and int(user.get("household_id") or 0) != int(household_id):
        log_action_safe(user["id"], "ACCESS_DENIED", f"household:{household_id}", "CROSS_HOUSEHOLD_VIEW", is_alert=True)
        raise ForbiddenError("Cư dân chỉ được xem thông tin hộ gia đình của chính mình.")

    with db_session() as conn:
        hh = conn.execute(
            """
            SELECT h.*, a.apartment_number, a.floor, a.area, a.status AS apartment_status,
                   r.full_name AS head_name
            FROM households h
            JOIN apartments a ON a.id = h.apartment_id
            LEFT JOIN residents r ON r.id = h.head_resident_id
            WHERE h.id = ?
            """,
            (household_id,),
        ).fetchone()
        if not hh:
            raise NotFoundError(f"Không tìm thấy hộ gia đình #{household_id}.")

        res_rows = conn.execute(
            "SELECT * FROM residents WHERE household_id = ? ORDER BY CASE WHEN id = ? THEN 0 ELSE 1 END, id ASC",
            (household_id, hh["head_resident_id"] or -1),
        ).fetchall()
        rec_rows = conn.execute(
            """
            SELECT rr.*, r.full_name AS resident_name
            FROM residence_records rr
            JOIN residents r ON r.id = rr.resident_id
            WHERE r.household_id = ?
            ORDER BY rr.from_date DESC, rr.id DESC
            """,
            (household_id,),
        ).fetchall()

    # UC006 & Nghị định 13/2023/NĐ-CP: Thủ quỹ chỉ xem thông tin phục vụ thu phí (ẩn số CCCD)
    members = []
    for r in res_rows:
        item = dict(r)
        if user["role"] == ROLE_TREASURER and item.get("id_number"):
            item["id_number"] = mask_cccd(item["id_number"])
        members.append(item)

    result = dict(hh)
    result["members"] = members
    result["residence_records"] = [dict(r) for r in rec_rows]
    return result


def create_household(actor: dict[str, Any] | None, data: dict[str, Any]) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    code = (data.get("household_code") or "").strip().upper()
    if not code:
        raise ValidationError("Mã hộ gia đình không được để trống.", field="household_code")
    try:
        apt_id = int(data.get("apartment_id"))
    except (TypeError, ValueError) as exc:
        raise ValidationError("Vui lòng chọn căn hộ.", field="apartment_id") from exc
    phone = validate_phone(data.get("phone"), field="phone")
    status = (data.get("status") or "ACTIVE").strip().upper()
    if status not in VALID_HH_STATUS:
        raise ValidationError("Trạng thái hộ gia đình không hợp lệ.", field="status")

    with db_session() as conn:
        if conn.execute("SELECT id FROM households WHERE UPPER(household_code) = ?", (code,)).fetchone():
            raise ConflictError(f"Mã hộ '{code}' đã tồn tại.", field="household_code")
        apt = conn.execute("SELECT * FROM apartments WHERE id = ?", (apt_id,)).fetchone()
        if not apt:
            raise ValidationError("Căn hộ không tồn tại.", field="apartment_id")
        if status == "ACTIVE" and conn.execute(
            "SELECT id FROM households WHERE apartment_id = ? AND status = 'ACTIVE'", (apt_id,)
        ).fetchone():
            raise ConflictError(f"Căn hộ {apt['apartment_number']} đã có hộ gia đình đang cư trú.", field="apartment_id")

    with transaction() as conn:
        cur = conn.execute(
            "INSERT INTO households (household_code, apartment_id, head_resident_id, phone, status) VALUES (?, ?, NULL, ?, ?)",
            (code, apt_id, phone, status),
        )
        hh_id = int(cur.lastrowid)
        if status == "ACTIVE":
            conn.execute("UPDATE apartments SET status = 'OCCUPIED' WHERE id = ?", (apt_id,))
        log_action(conn, admin["id"], "HOUSEHOLD_CREATE", f"hh:{code}", f"APT:{apt['apartment_number']}", is_alert=False)
    return get_household_detail(admin, hh_id)


def update_household(actor: dict[str, Any] | None, hh_id: int, data: dict[str, Any]) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    with db_session() as conn:
        existing = conn.execute("SELECT * FROM households WHERE id = ?", (hh_id,)).fetchone()
        if not existing:
            raise NotFoundError(f"Không tìm thấy hộ gia đình #{hh_id}.")

        code = (data.get("household_code") or existing["household_code"]).strip().upper()
        if not code:
            raise ValidationError("Mã hộ không được để trống.", field="household_code")
        if conn.execute("SELECT id FROM households WHERE UPPER(household_code) = ? AND id != ?", (code, hh_id)).fetchone():
            raise ConflictError(f"Mã hộ '{code}' đã tồn tại.", field="household_code")

        phone = validate_phone(data.get("phone") if "phone" in data else existing["phone"], field="phone")
        status = (data.get("status") or existing["status"]).strip().upper()
        if status not in VALID_HH_STATUS:
            raise ValidationError("Trạng thái hộ gia đình không hợp lệ.", field="status")

        head_id = existing["head_resident_id"]
        if "head_resident_id" in data:
            raw_head = data.get("head_resident_id")
            if raw_head in (None, ""):
                head_id = None
            else:
                head_id = int(raw_head)
                res = conn.execute("SELECT id, household_id FROM residents WHERE id = ?", (head_id,)).fetchone()
                if not res or int(res["household_id"]) != int(hh_id):
                    raise ValidationError("Chủ hộ phải là nhân khẩu thuộc hộ gia đình này.", field="head_resident_id")

    with transaction() as conn:
        conn.execute(
            "UPDATE households SET household_code = ?, head_resident_id = ?, phone = ?, status = ? WHERE id = ?",
            (code, head_id, phone, status, hh_id),
        )
        if status in ("MOVED_OUT", "INACTIVE"):
            other_active = conn.execute(
                "SELECT id FROM households WHERE apartment_id = ? AND status = 'ACTIVE' AND id != ?",
                (existing["apartment_id"], hh_id),
            ).fetchone()
            if not other_active:
                conn.execute("UPDATE apartments SET status = 'VACANT' WHERE id = ?", (existing["apartment_id"],))
        log_action(conn, admin["id"], "HOUSEHOLD_UPDATE", f"hh:{code}", f"STATUS:{status}", is_alert=False)
    return get_household_detail(admin, hh_id)


def deactivate_household(actor: dict[str, Any] | None, hh_id: int) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    with db_session() as conn:
        existing = conn.execute("SELECT * FROM households WHERE id = ?", (hh_id,)).fetchone()
        if not existing:
            raise NotFoundError(f"Không tìm thấy hộ gia đình #{hh_id}.")
        has_dep = (
            conn.execute("SELECT COUNT(*) FROM invoices WHERE household_id = ?", (hh_id,)).fetchone()[0] > 0
            or conn.execute("SELECT COUNT(*) FROM payments WHERE household_id = ?", (hh_id,)).fetchone()[0] > 0
            or conn.execute("SELECT COUNT(*) FROM residents WHERE household_id = ?", (hh_id,)).fetchone()[0] > 0
        )

    with transaction() as conn:
        if has_dep:
            conn.execute("UPDATE households SET status = 'INACTIVE' WHERE id = ?", (hh_id,))
            conn.execute("UPDATE apartments SET status = 'VACANT' WHERE id = ?", (existing["apartment_id"],))
            log_action(conn, admin["id"], "HOUSEHOLD_DISABLE", f"hh:{existing['household_code']}", "INACTIVE", is_alert=False)
            return {"id": hh_id, "action": "INACTIVE", "message": "Hộ gia đình đã có dữ liệu liên quan nên đã được chuyển sang Ngừng hiệu lực."}
        conn.execute("DELETE FROM households WHERE id = ?", (hh_id,))
        conn.execute("UPDATE apartments SET status = 'VACANT' WHERE id = ?", (existing["apartment_id"],))
        log_action(conn, admin["id"], "HOUSEHOLD_DELETE", f"hh:{existing['household_code']}", "DELETED", is_alert=False)
        return {"id": hh_id, "action": "DELETED", "message": "Đã xóa hộ gia đình."}


# ============================================================================
# 3. NHÂN KHẨU & HỒ SƠ CƯ TRÚ (UC005, UC006)
# ============================================================================

def list_residents(
    actor: dict[str, Any] | None,
    keyword: str | None = None,
    status: str | None = None,
    household_id: int | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    user = require_active_user(actor)
    if user["role"] == ROLE_RESIDENT:
        if household_id and int(household_id) != int(user.get("household_id") or 0):
            log_action_safe(user["id"], "ACCESS_DENIED", f"residents_hh:{household_id}", "CROSS_HOUSEHOLD", is_alert=True)
            raise ForbiddenError("Cư dân chỉ được xem nhân khẩu của hộ gia đình mình.")
        household_id = user.get("household_id")

    where = ["1=1"]
    params: list[Any] = []
    if household_id:
        where.append("r.household_id = ?")
        params.append(int(household_id))
    if status and status.strip():
        where.append("r.status = ?")
        params.append(status.strip().upper())
    if keyword and keyword.strip():
        kw = f"%{keyword.strip()}%"
        where.append("(r.full_name LIKE ? OR COALESCE(r.id_number, '') LIKE ? OR h.household_code LIKE ? OR a.apartment_number LIKE ?)")
        params.extend([kw, kw, kw, kw])

    where_sql = " AND ".join(where)
    offset = max(0, (page - 1) * page_size)

    with db_session() as conn:
        total = conn.execute(
            f"""
            SELECT COUNT(*) FROM residents r
            JOIN households h ON h.id = r.household_id
            JOIN apartments a ON a.id = h.apartment_id
            WHERE {where_sql}
            """,
            params,
        ).fetchone()[0]
        rows = conn.execute(
            f"""
            SELECT r.*, h.household_code, a.apartment_number
            FROM residents r
            JOIN households h ON h.id = r.household_id
            JOIN apartments a ON a.id = h.apartment_id
            WHERE {where_sql}
            ORDER BY a.apartment_number ASC, r.id ASC
            LIMIT ? OFFSET ?
            """,
            [*params, page_size, offset],
        ).fetchall()

    items = []
    for r in rows:
        d = dict(r)
        if user["role"] == ROLE_TREASURER and d.get("id_number"):
            d["id_number"] = mask_cccd(d["id_number"])
        items.append(d)
    return {"items": items, "total": int(total), "page": page, "page_size": page_size}


def _validate_resident_payload(
    conn: Any,
    data: dict[str, Any],
    exclude_resident_id: int | None = None,
) -> dict[str, Any]:
    full_name = (data.get("full_name") or "").strip()
    if len(full_name) < 2 or len(full_name) > 100:
        raise ValidationError("Họ và tên nhân khẩu phải từ 2 đến 100 ký tự.", field="full_name")

    dob = parse_date(data.get("date_of_birth"), field="date_of_birth", required=True)
    assert dob is not None
    if dob > date.today():
        raise ValidationError("Ngày sinh không được lớn hơn ngày hiện tại.", field="date_of_birth")

    age = calculate_age_on(dob, date.today())
    id_number = validate_cccd(data.get("id_number"), required=(age >= 14), field="id_number")
    if id_number:
        if exclude_resident_id:
            dup = conn.execute(
                "SELECT id FROM residents WHERE id_number = ? AND id != ?", (id_number, exclude_resident_id)
            ).fetchone()
        else:
            dup = conn.execute("SELECT id FROM residents WHERE id_number = ?", (id_number,)).fetchone()
        if dup:
            raise ConflictError(f"Số CCCD '{id_number}' đã tồn tại trong hệ thống.", field="id_number")

    gender = (data.get("gender") or "Nam").strip()
    relationship = (data.get("relationship") or "").strip()
    if not relationship:
        raise ValidationError("Quan hệ với chủ hộ không được để trống.", field="relationship")

    status = (data.get("status") or "THUONG_TRU").strip().upper()
    if status not in VALID_RES_STATUS:
        raise ValidationError("Trạng thái cư trú không hợp lệ.", field="status")

    try:
        hh_id = int(data.get("household_id"))
    except (TypeError, ValueError) as exc:
        raise ValidationError("Vui lòng chọn hộ gia đình.", field="household_id") from exc
    if not conn.execute("SELECT id FROM households WHERE id = ?", (hh_id,)).fetchone():
        raise ValidationError("Hộ gia đình không tồn tại.", field="household_id")

    return {
        "full_name": full_name,
        "date_of_birth": dob.isoformat(),
        "gender": gender,
        "id_number": id_number,
        "relationship": relationship,
        "household_id": hh_id,
        "status": status,
    }


def create_resident_in_tx(conn: Any, actor_id: int, data: dict[str, Any]) -> dict[str, Any]:
    cleaned = _validate_resident_payload(conn, data)
    cur = conn.execute(
        """
        INSERT INTO residents (full_name, date_of_birth, gender, id_number, relationship, household_id, status)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            cleaned["full_name"],
            cleaned["date_of_birth"],
            cleaned["gender"],
            cleaned["id_number"],
            cleaned["relationship"],
            cleaned["household_id"],
            cleaned["status"],
        ),
    )
    rid = int(cur.lastrowid)
    if cleaned["relationship"] == "Chủ hộ":
        conn.execute(
            "UPDATE households SET head_resident_id = ? WHERE id = ? AND head_resident_id IS NULL",
            (rid, cleaned["household_id"]),
        )
    log_action(conn, actor_id, "RESIDENT_CREATE", f"resident:{rid}", cleaned["full_name"], is_alert=False)
    row = conn.execute(
        "SELECT r.*, h.household_code, a.apartment_number FROM residents r JOIN households h ON h.id = r.household_id JOIN apartments a ON a.id = h.apartment_id WHERE r.id = ?",
        (rid,),
    ).fetchone()
    return dict(row)


def create_resident(actor: dict[str, Any] | None, data: dict[str, Any]) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    with transaction() as conn:
        return create_resident_in_tx(conn, int(admin["id"]), data)


def update_resident(actor: dict[str, Any] | None, resident_id: int, data: dict[str, Any]) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    with db_session() as conn:
        existing = conn.execute("SELECT * FROM residents WHERE id = ?", (resident_id,)).fetchone()
        if not existing:
            raise NotFoundError(f"Không tìm thấy nhân khẩu #{resident_id}.")
        merged = {
            "full_name": data.get("full_name") if data.get("full_name") is not None else existing["full_name"],
            "date_of_birth": data.get("date_of_birth") if data.get("date_of_birth") is not None else existing["date_of_birth"],
            "gender": data.get("gender") if data.get("gender") is not None else existing["gender"],
            "id_number": data.get("id_number") if "id_number" in data else existing["id_number"],
            "relationship": data.get("relationship") if data.get("relationship") is not None else existing["relationship"],
            "household_id": data.get("household_id") if data.get("household_id") is not None else existing["household_id"],
            "status": data.get("status") if data.get("status") is not None else existing["status"],
        }
        cleaned = _validate_resident_payload(conn, merged, exclude_resident_id=resident_id)

    with transaction() as conn:
        conn.execute(
            """
            UPDATE residents
            SET full_name = ?, date_of_birth = ?, gender = ?, id_number = ?, relationship = ?, household_id = ?, status = ?
            WHERE id = ?
            """,
            (
                cleaned["full_name"],
                cleaned["date_of_birth"],
                cleaned["gender"],
                cleaned["id_number"],
                cleaned["relationship"],
                cleaned["household_id"],
                cleaned["status"],
                resident_id,
            ),
        )
        log_action(conn, admin["id"], "RESIDENT_UPDATE", f"resident:{resident_id}", cleaned["status"], is_alert=False)
        row = conn.execute(
            "SELECT r.*, h.household_code, a.apartment_number FROM residents r JOIN households h ON h.id = r.household_id JOIN apartments a ON a.id = h.apartment_id WHERE r.id = ?",
            (resident_id,),
        ).fetchone()
    return dict(row)


def deactivate_resident(actor: dict[str, Any] | None, resident_id: int) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    with db_session() as conn:
        existing = conn.execute("SELECT * FROM residents WHERE id = ?", (resident_id,)).fetchone()
        if not existing:
            raise NotFoundError(f"Không tìm thấy nhân khẩu #{resident_id}.")
        is_head = conn.execute("SELECT id FROM households WHERE head_resident_id = ?", (resident_id,)).fetchone()
        if is_head:
            raise ConflictError("Nhân khẩu này đang là Chủ hộ. Vui lòng đổi Chủ hộ khác trước khi ngừng cư trú.")
        has_records = conn.execute("SELECT COUNT(*) FROM residence_records WHERE resident_id = ?", (resident_id,)).fetchone()[0] > 0

    with transaction() as conn:
        if has_records:
            conn.execute("UPDATE residents SET status = 'INACTIVE' WHERE id = ?", (resident_id,))
            log_action(conn, admin["id"], "RESIDENT_DISABLE", f"resident:{resident_id}", "INACTIVE", is_alert=False)
            return {"id": resident_id, "action": "INACTIVE", "message": "Nhân khẩu đã có lịch sử cư trú nên được chuyển sang Ngừng cư trú."}
        conn.execute("DELETE FROM residents WHERE id = ?", (resident_id,))
        log_action(conn, admin["id"], "RESIDENT_DELETE", f"resident:{resident_id}", "DELETED", is_alert=False)
        return {"id": resident_id, "action": "DELETED", "message": "Đã xóa hồ sơ nhân khẩu."}


def list_residence_records(
    actor: dict[str, Any] | None,
    rtype: str | None = None,
    keyword: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    user = require_active_user(actor)
    where = ["1=1"]
    params: list[Any] = []
    if user["role"] == ROLE_RESIDENT:
        where.append("r.household_id = ?")
        params.append(user.get("household_id") or -1)
    if rtype and rtype.strip():
        where.append("rr.type = ?")
        params.append(rtype.strip().upper())
    if keyword and keyword.strip():
        kw = f"%{keyword.strip()}%"
        where.append("(r.full_name LIKE ? OR h.household_code LIKE ? OR COALESCE(rr.reason, '') LIKE ?)")
        params.extend([kw, kw, kw])

    where_sql = " AND ".join(where)
    offset = max(0, (page - 1) * page_size)

    with db_session() as conn:
        total = conn.execute(
            f"""
            SELECT COUNT(*) FROM residence_records rr
            JOIN residents r ON r.id = rr.resident_id
            JOIN households h ON h.id = r.household_id
            WHERE {where_sql}
            """,
            params,
        ).fetchone()[0]
        rows = conn.execute(
            f"""
            SELECT rr.*, r.full_name AS resident_name, r.household_id, h.household_code, a.apartment_number
            FROM residence_records rr
            JOIN residents r ON r.id = rr.resident_id
            JOIN households h ON h.id = r.household_id
            JOIN apartments a ON a.id = h.apartment_id
            WHERE {where_sql}
            ORDER BY rr.from_date DESC, rr.id DESC
            LIMIT ? OFFSET ?
            """,
            [*params, page_size, offset],
        ).fetchall()
    return {"items": [dict(r) for r in rows], "total": int(total), "page": page, "page_size": page_size}


def create_residence_record_in_tx(conn: Any, actor_id: int, data: dict[str, Any]) -> dict[str, Any]:
    try:
        resident_id = int(data.get("resident_id"))
    except (TypeError, ValueError) as exc:
        raise ValidationError("Vui lòng chọn nhân khẩu.", field="resident_id") from exc
    res = conn.execute("SELECT * FROM residents WHERE id = ?", (resident_id,)).fetchone()
    if not res:
        raise ValidationError("Nhân khẩu không tồn tại.", field="resident_id")

    rtype = (data.get("type") or "").strip().upper()
    if rtype not in VALID_REC_TYPES:
        raise ValidationError("Loại biến động cư trú không hợp lệ.", field="type")

    from_date = parse_date(data.get("from_date"), field="from_date", required=True)
    to_date = parse_date(data.get("to_date"), field="to_date", required=(rtype in ("TAM_TRU", "TAM_VANG")))
    assert from_date is not None
    if to_date is not None and from_date > to_date:
        raise ValidationError("Từ ngày không được sau Đến ngày.", field="to_date")
    reason = (data.get("reason") or "").strip() or None

    cur = conn.execute(
        "INSERT INTO residence_records (resident_id, type, from_date, to_date, reason) VALUES (?, ?, ?, ?, ?)",
        (resident_id, rtype, from_date.isoformat(), to_date.isoformat() if to_date else None, reason),
    )
    rec_id = int(cur.lastrowid)
    if rtype in ("TAM_TRU", "TAM_VANG", "CHUYEN_DI"):
        conn.execute("UPDATE residents SET status = ? WHERE id = ?", (rtype, resident_id))
    elif rtype == "CHUYEN_DEN":
        conn.execute("UPDATE residents SET status = 'THUONG_TRU' WHERE id = ?", (resident_id,))

    log_action(conn, actor_id, "RESIDENCE_RECORD", f"resident:{resident_id}", rtype, is_alert=False)
    row = conn.execute(
        """
        SELECT rr.*, r.full_name AS resident_name, r.household_id, h.household_code, a.apartment_number
        FROM residence_records rr
        JOIN residents r ON r.id = rr.resident_id
        JOIN households h ON h.id = r.household_id
        JOIN apartments a ON a.id = h.apartment_id
        WHERE rr.id = ?
        """,
        (rec_id,),
    ).fetchone()
    return dict(row)


def create_residence_record(actor: dict[str, Any] | None, data: dict[str, Any]) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    with transaction() as conn:
        return create_residence_record_in_tx(conn, int(admin["id"]), data)


# ============================================================================
# 4. NHẬP DỮ LIỆU TỪ BIỂU MẪU CSV CHUẨN HÓA (UC007)
# ============================================================================

IMPORT_TEMPLATES: dict[str, tuple[list[str], str]] = {
    "APARTMENT": (
        ["apartment_number", "floor", "area", "status"],
        "apartment_number,floor,area,status\n1701,17,82.50,VACANT\n1702,17,95.00,VACANT\n",
    ),
    "HOUSEHOLD": (
        ["household_code", "apartment_number", "phone", "status"],
        "household_code,apartment_number,phone,status\nH1701,1701,0912334455,ACTIVE\n",
    ),
    "RESIDENT": (
        ["household_code", "full_name", "date_of_birth", "gender", "id_number", "relationship", "status"],
        "household_code,full_name,date_of_birth,gender,id_number,relationship,status\nH1201,Nguyễn Văn Bình,1992-05-10,Nam,001092008899,Em trai,THUONG_TRU\n",
    ),
}


def get_import_template(actor: dict[str, Any] | None, data_type: str) -> tuple[str, str]:
    require_role(actor, ROLE_ADMIN)
    dt = (data_type or "").strip().upper()
    if dt not in IMPORT_TEMPLATES:
        raise ValidationError("Loại biểu mẫu import chỉ hỗ trợ APARTMENT, HOUSEHOLD hoặc RESIDENT.")
    _, content = IMPORT_TEMPLATES[dt]
    return f"mau_nhap_{dt.lower()}.csv", "\ufeff" + content


def _parse_and_validate_csv(conn: Any, data_type: str, csv_text: str) -> dict[str, Any]:
    dt = (data_type or "").strip().upper()
    if dt not in IMPORT_TEMPLATES:
        raise ValidationError("Loại dữ liệu import không hợp lệ.", field="data_type")
    expected_cols, _ = IMPORT_TEMPLATES[dt]
    text = (csv_text or "").lstrip("\ufeff").strip()
    if not text:
        raise ValidationError("Nội dung tệp CSV rỗng.", field="csv_text")

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValidationError("Tệp CSV thiếu dòng tiêu đề cột.", field="csv_text")
    actual_cols = [c.strip() for c in reader.fieldnames]
    missing = [c for c in expected_cols if c not in actual_cols]
    if missing:
        raise ValidationError(
            f"Tệp CSV thiếu cột bắt buộc: {', '.join(missing)}.",
            field="csv_text",
        )

    valid_rows: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    seen_keys: set[str] = set()

    for idx, raw_row in enumerate(reader, start=2):
        row = {k.strip(): (v.strip() if v is not None else "") for k, v in raw_row.items() if k}
        try:
            if dt == "APARTMENT":
                apt_num = row["apartment_number"].upper()
                if not apt_num:
                    raise ValueError("Thiếu apartment_number")
                if apt_num in seen_keys or conn.execute("SELECT id FROM apartments WHERE UPPER(apartment_number) = ?", (apt_num,)).fetchone():
                    raise ValueError(f"Trùng mã căn hộ {apt_num}")
                floor = int(row["floor"])
                if floor < 1 or floor > 30:
                    raise ValueError("Tầng phải từ 1 đến 30")
                area = to_decimal(row["area"])
                if area <= Decimal("0.00"):
                    raise ValueError("Diện tích phải > 0")
                status = (row.get("status") or "VACANT").upper()
                if status not in VALID_APT_STATUS:
                    raise ValueError(f"Trạng thái không hợp lệ: {status}")
                seen_keys.add(apt_num)
                valid_rows.append({"line": idx, "apartment_number": apt_num, "floor": floor, "area": dec_str(area), "status": status})

            elif dt == "HOUSEHOLD":
                hh_code = row["household_code"].upper()
                apt_num = row["apartment_number"].upper()
                if not hh_code or not apt_num:
                    raise ValueError("Thiếu household_code hoặc apartment_number")
                if hh_code in seen_keys or conn.execute("SELECT id FROM households WHERE UPPER(household_code) = ?", (hh_code,)).fetchone():
                    raise ValueError(f"Trùng mã hộ {hh_code}")
                apt = conn.execute("SELECT id FROM apartments WHERE UPPER(apartment_number) = ?", (apt_num,)).fetchone()
                if not apt:
                    raise ValueError(f"Không tìm thấy căn hộ {apt_num}")
                phone = validate_phone(row.get("phone"))
                status = (row.get("status") or "ACTIVE").upper()
                if status not in VALID_HH_STATUS:
                    raise ValueError(f"Trạng thái không hợp lệ: {status}")
                seen_keys.add(hh_code)
                valid_rows.append({"line": idx, "household_code": hh_code, "apartment_id": int(apt["id"]), "apartment_number": apt_num, "phone": phone, "status": status})

            elif dt == "RESIDENT":
                hh_code = row["household_code"].upper()
                hh = conn.execute("SELECT id FROM households WHERE UPPER(household_code) = ?", (hh_code,)).fetchone()
                if not hh:
                    raise ValueError(f"Không tìm thấy mã hộ {hh_code}")
                full_name = row["full_name"]
                if len(full_name) < 2:
                    raise ValueError("Họ tên không hợp lệ")
                dob = parse_date(row["date_of_birth"], required=True)
                assert dob is not None
                if dob > date.today():
                    raise ValueError("Ngày sinh lớn hơn ngày hiện tại")
                age = calculate_age_on(dob, date.today())
                cccd = validate_cccd(row.get("id_number"), required=(age >= 14))
                if cccd:
                    if cccd in seen_keys or conn.execute("SELECT id FROM residents WHERE id_number = ?", (cccd,)).fetchone():
                        raise ValueError(f"Trùng số CCCD {cccd}")
                    seen_keys.add(cccd)
                rel = row["relationship"] or "Thành viên"
                status = (row.get("status") or "THUONG_TRU").upper()
                if status not in VALID_RES_STATUS:
                    raise ValueError(f"Trạng thái cư trú không hợp lệ: {status}")
                valid_rows.append(
                    {
                        "line": idx,
                        "household_id": int(hh["id"]),
                        "household_code": hh_code,
                        "full_name": full_name,
                        "date_of_birth": dob.isoformat(),
                        "gender": row.get("gender") or "Nam",
                        "id_number": cccd,
                        "relationship": rel,
                        "status": status,
                    }
                )
        except Exception as exc:
            msg = exc.message if hasattr(exc, "message") else str(exc)
            errors.append({"line": idx, "error": msg, "raw": raw_row})

    return {
        "data_type": dt,
        "total_rows": len(valid_rows) + len(errors),
        "valid_count": len(valid_rows),
        "error_count": len(errors),
        "valid_rows": valid_rows,
        "errors": errors,
    }


def preview_import(actor: dict[str, Any] | None, data_type: str, csv_text: str) -> dict[str, Any]:
    require_role(actor, ROLE_ADMIN)
    with db_session() as conn:
        return _parse_and_validate_csv(conn, data_type, csv_text)


def confirm_import(actor: dict[str, Any] | None, data_type: str, file_name: str, csv_text: str) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    fname = (file_name or "import.csv").strip()
    with transaction() as conn:
        parsed = _parse_and_validate_csv(conn, data_type, csv_text)
        if parsed["valid_count"] == 0:
            raise ValidationError("Không có dòng hợp lệ nào để nhập vào hệ thống.", details=parsed)

        dt = parsed["data_type"]
        for r in parsed["valid_rows"]:
            if dt == "APARTMENT":
                conn.execute(
                    "INSERT INTO apartments (apartment_number, floor, area, status) VALUES (?, ?, ?, ?)",
                    (r["apartment_number"], r["floor"], r["area"], r["status"]),
                )
            elif dt == "HOUSEHOLD":
                conn.execute(
                    "INSERT INTO households (household_code, apartment_id, head_resident_id, phone, status) VALUES (?, ?, NULL, ?, ?)",
                    (r["household_code"], r["apartment_id"], r["phone"], r["status"]),
                )
                if r["status"] == "ACTIVE":
                    conn.execute("UPDATE apartments SET status = 'OCCUPIED' WHERE id = ?", (r["apartment_id"],))
            elif dt == "RESIDENT":
                cur = conn.execute(
                    "INSERT INTO residents (full_name, date_of_birth, gender, id_number, relationship, household_id, status) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (r["full_name"], r["date_of_birth"], r["gender"], r["id_number"], r["relationship"], r["household_id"], r["status"]),
                )
                if r["relationship"] == "Chủ hộ":
                    conn.execute(
                        "UPDATE households SET head_resident_id = ? WHERE id = ? AND head_resident_id IS NULL",
                        (cur.lastrowid, r["household_id"]),
                    )

        conn.execute(
            """
            INSERT INTO import_histories (data_type, file_name, valid_rows, error_rows, imported_by, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (dt, fname, parsed["valid_count"], parsed["error_count"], admin["id"], local_now_iso()),
        )
        log_action(
            conn,
            admin["id"],
            "CSV_IMPORT",
            f"import:{dt}:{fname}",
            f"VALID={parsed['valid_count']},ERROR={parsed['error_count']}",
            is_alert=False,
        )
    return parsed


def list_import_histories(actor: dict[str, Any] | None) -> list[dict[str, Any]]:
    require_role(actor, ROLE_ADMIN)
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT ih.*, u.username AS imported_by_username, u.full_name AS imported_by_name
            FROM import_histories ih
            LEFT JOIN users u ON u.id = ih.imported_by
            ORDER BY ih.id DESC
            LIMIT 50
            """
        ).fetchall()
    return [dict(r) for r in rows]
