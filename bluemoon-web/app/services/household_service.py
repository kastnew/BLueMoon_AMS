"""Tầng Service xử lý Căn hộ, Hộ gia đình, Nhân khẩu, Tạm trú/Tạm vắng & Nhập CSV/Excel (UC005 - UC007)."""

from __future__ import annotations

import csv
import io
from datetime import date, timedelta
from typing import Any

from app.core.config import ROLE_ADMIN, ROLE_RESIDENT, ROLE_TREASURER
from app.core.crypto import blind_index, decrypt_field, encrypt_field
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
from app.core.xlsx_util import rows_to_xlsx_bytes, xlsx_base64_to_csv_text
from app.dao import base_dao, household_dao
from app.db.database import db_session, transaction
from app.services.system_service import log_action, log_action_safe

VALID_APT_STATUS = {"OCCUPIED", "VACANT", "INACTIVE"}
VALID_HH_STATUS = {"ACTIVE", "MOVED_OUT", "INACTIVE"}
VALID_RES_STATUS = {"THUONG_TRU", "TAM_TRU", "TAM_VANG", "CHUYEN_DI", "INACTIVE"}
VALID_REC_TYPES = {"TAM_TRU", "TAM_VANG", "CHUYEN_DEN", "CHUYEN_DI", "THAY_DOI"}


# ============================================================================
# 1. CĂN HỘ (UC005)
# ============================================================================

def _validate_apartment_dimensions(raw_floor: Any, raw_area: Any) -> tuple[int, str]:
    try:
        floor = int(str(raw_floor))
    except ValueError as exc:
        raise ValidationError("Tầng phải là số nguyên từ 1 đến 30.", field="floor") from exc
    if not 1 <= floor <= 30:
        raise ValidationError("Tầng hợp lệ phải nằm trong khoảng 1–30.", field="floor")
    area = to_decimal(raw_area, field="area")
    if not area.is_finite() or area <= 0:
        raise ValidationError("Diện tích căn hộ phải lớn hơn 0 m².", field="area")
    return floor, dec_str(area)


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
        total = household_dao.count_rows(
            conn,
            f"""
            SELECT COUNT(*) FROM apartments a
            LEFT JOIN households h ON h.apartment_id = a.id AND h.status = 'ACTIVE'
            WHERE {where_sql}
            """,
            params,
        )
        rows = base_dao.fetch_all(
            conn,
            f"""
            SELECT a.*, h.id AS active_household_id, h.household_code AS active_household_code
            FROM apartments a
            LEFT JOIN households h ON h.apartment_id = a.id AND h.status = 'ACTIVE'
            WHERE {where_sql}
            ORDER BY a.floor ASC, a.apartment_number ASC
            LIMIT ? OFFSET ?
            """,
            [*params, page_size, offset],
        )
    return {"items": rows, "total": int(total), "page": page, "page_size": page_size}


def create_apartment(actor: dict[str, Any] | None, data: dict[str, Any]) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    apt_num = (data.get("apartment_number") or "").strip().upper()
    if not apt_num:
        raise ValidationError("Mã căn hộ không được để trống.", field="apartment_number")
    floor, area = _validate_apartment_dimensions(data.get("floor"), data.get("area"))
    status = (data.get("status") or "VACANT").strip().upper()
    if status not in VALID_APT_STATUS:
        raise ValidationError("Trạng thái căn hộ không hợp lệ.", field="status")

    with transaction() as conn:
        if household_dao.find_apartment_by_number(conn, apt_num):
            raise ConflictError(f"Mã căn hộ '{apt_num}' đã tồn tại.", field="apartment_number")
        aid = base_dao.execute_insert(
            conn,
            "INSERT INTO apartments (apartment_number, floor, area, status) VALUES (?, ?, ?, ?)",
            (apt_num, floor, area, status),
        )
        log_action(conn, admin["id"], "APARTMENT_CREATE", f"apt:{apt_num}", f"AREA:{area}", is_alert=False)
        row = household_dao.find_apartment_by_id(conn, aid)
    return row  # type: ignore[return-value]


def update_apartment(actor: dict[str, Any] | None, apt_id: int, data: dict[str, Any]) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    with transaction() as conn:
        existing = household_dao.find_apartment_by_id(conn, apt_id, for_update=True)
        if not existing:
            raise NotFoundError(f"Không tìm thấy căn hộ #{apt_id}.")
        apt_num = (data.get("apartment_number") or existing["apartment_number"]).strip().upper()
        if not apt_num:
            raise ValidationError("Mã căn hộ không được để trống.", field="apartment_number")
        floor, area = _validate_apartment_dimensions(
            data["floor"] if data.get("floor") is not None else existing["floor"],
            data["area"] if data.get("area") is not None else existing["area"],
        )
        status = (data.get("status") or existing["status"]).strip().upper()
        if status not in VALID_APT_STATUS:
            raise ValidationError("Trạng thái căn hộ không hợp lệ.", field="status")

        if household_dao.find_apartment_by_number(conn, apt_num, exclude_id=apt_id):
            raise ConflictError(f"Mã căn hộ '{apt_num}' đã tồn tại.", field="apartment_number")
        if status != "OCCUPIED" and household_dao.find_active_household(conn, apt_id, for_update=True):
            raise ConflictError("Căn hộ đang có hộ gia đình cư trú.", field="status")

        # Chỉ cập nhật căn hộ. Hóa đơn đã phát hành giữ diện tích đã ghi.
        base_dao.execute_write(
            conn,
            "UPDATE apartments SET apartment_number = ?, floor = ?, area = ?, status = ? WHERE id = ?",
            (apt_num, floor, area, status, apt_id),
        )
        log_action(
            conn,
            admin["id"],
            "APARTMENT_UPDATE",
            f"apt:{apt_num}",
            f"AREA:{area},STATUS:{status}",
            is_alert=False,
        )
        row = household_dao.find_apartment_by_id(conn, apt_id)
    return row  # type: ignore[return-value]


def deactivate_apartment(actor: dict[str, Any] | None, apt_id: int) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    with transaction() as conn:
        existing = household_dao.find_apartment_by_id(conn, apt_id, for_update=True)
        if not existing:
            raise NotFoundError(f"Không tìm thấy căn hộ #{apt_id}.")
        if household_dao.find_active_household(conn, apt_id, for_update=True):
            raise ConflictError("Không thể ngừng sử dụng căn hộ đang có hộ gia đình cư trú.")
        has_hh = household_dao.count_rows(conn, "SELECT COUNT(*) FROM households WHERE apartment_id = ?", (apt_id,)) > 0

        if has_hh:
            base_dao.execute_write(conn, "UPDATE apartments SET status = 'INACTIVE' WHERE id = ?", (apt_id,))
            log_action(conn, admin["id"], "APARTMENT_DISABLE", f"apt:{existing['apartment_number']}", "INACTIVE", is_alert=False)
            return {"id": apt_id, "action": "INACTIVE", "message": "Đã chuyển căn hộ sang trạng thái Ngừng sử dụng."}
        base_dao.execute_write(conn, "DELETE FROM apartments WHERE id = ?", (apt_id,))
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
        kw_raw = keyword.strip()
        kw = f"%{kw_raw}%"
        cccd_hash = blind_index(kw_raw, "cccd")
        where.append(
            """(h.household_code LIKE ? OR a.apartment_number LIKE ? OR COALESCE(r.full_name, '') LIKE ?
                OR EXISTS (SELECT 1 FROM residents rx WHERE rx.household_id = h.id AND (rx.full_name LIKE ? OR rx.id_number_hash = ?)))"""
        )
        params.extend([kw, kw, kw, kw, cccd_hash or ""])
    if status and status.strip():
        where.append("h.status = ?")
        params.append(status.strip().upper())

    where_sql = " AND ".join(where)
    offset = max(0, (page - 1) * page_size)

    with db_session() as conn:
        total = household_dao.count_rows(
            conn,
            f"""
            SELECT COUNT(*) FROM households h
            JOIN apartments a ON a.id = h.apartment_id
            LEFT JOIN residents r ON r.id = h.head_resident_id
            WHERE {where_sql}
            """,
            params,
        )
        rows = base_dao.fetch_all(
            conn,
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
        )

    items = [household_dao.decrypt_household(r) for r in rows]
    return {"items": items, "total": int(total), "page": page, "page_size": page_size}


def get_household_detail(actor: dict[str, Any] | None, household_id: int) -> dict[str, Any]:
    user = require_active_user(actor)
    if user["role"] == ROLE_RESIDENT and int(user.get("household_id") or 0) != int(household_id):
        log_action_safe(user["id"], "ACCESS_DENIED", f"household:{household_id}", "CROSS_HOUSEHOLD_VIEW", is_alert=True)
        raise ForbiddenError("Cư dân chỉ được xem thông tin hộ gia đình của chính mình.")

    with db_session() as conn:
        hh = household_dao.find_household_detail(conn, household_id)
        if not hh:
            raise NotFoundError(f"Không tìm thấy hộ gia đình #{household_id}.")

        res_rows = base_dao.fetch_all(
            conn,
            "SELECT * FROM residents WHERE household_id = ? ORDER BY CASE WHEN id = ? THEN 0 ELSE 1 END, id ASC",
            (household_id, hh["head_resident_id"] or -1),
        )
        rec_rows = base_dao.fetch_all(
            conn,
            """
            SELECT rr.*, r.full_name AS resident_name
            FROM residence_records rr
            JOIN residents r ON r.id = rr.resident_id
            WHERE r.household_id = ?
            ORDER BY rr.from_date DESC, rr.id DESC
            """,
            (household_id,),
        )

    # UC006 & Nghị định 13/2023/NĐ-CP: Thủ quỹ chỉ xem thông tin phục vụ thu phí (ẩn số CCCD)
    members = []
    for item in res_rows:
        household_dao.decrypt_resident(item)
        item.pop("id_number_hash", None)
        if user["role"] == ROLE_TREASURER and item.get("id_number"):
            item["id_number"] = mask_cccd(item["id_number"])
        members.append(item)

    hh["members"] = members
    hh["residence_records"] = rec_rows
    return hh


def _validate_active_household_apartment(
    conn: Any, apartment: dict[str, Any], *, exclude_id: int | None = None, for_update: bool = False,
) -> None:
    if apartment["status"] == "INACTIVE":
        raise ConflictError("Căn hộ đã ngừng sử dụng.", field="apartment_id")
    if household_dao.find_active_household(conn, apartment["id"], exclude_id=exclude_id, for_update=for_update):
        raise ConflictError(
            f"Căn hộ {apartment['apartment_number']} đã có hộ gia đình đang cư trú.", field="apartment_id",
        )


def _insert_household(conn: Any, apt_id: int, code: str, phone: str | None, status: str) -> tuple[int, str]:
    apartment = household_dao.find_apartment_by_id(conn, apt_id, for_update=True)
    if not apartment:
        raise ValidationError("Căn hộ không tồn tại.", field="apartment_id")
    if status == "ACTIVE":
        _validate_active_household_apartment(conn, apartment, for_update=True)
    hh_id = base_dao.execute_insert(
        conn,
        "INSERT INTO households (household_code, apartment_id, head_resident_id, phone, status) VALUES (?, ?, NULL, ?, ?)",
        (code, apt_id, encrypt_field(phone), status),
    )
    if status == "ACTIVE":
        base_dao.execute_write(conn, "UPDATE apartments SET status = 'OCCUPIED' WHERE id = ?", (apt_id,))
    return hh_id, apartment["apartment_number"]


def _lock_household_and_apartment(conn: Any, hh_id: int) -> tuple[dict[str, Any], dict[str, Any]]:
    household = household_dao.find_household_by_id(conn, hh_id)
    if not household:
        raise NotFoundError(f"Không tìm thấy hộ gia đình #{hh_id}.")
    # Mọi thao tác đổi trạng thái cư trú khóa căn trước, rồi mới khóa hộ.
    apartment = household_dao.find_apartment_by_id(conn, household["apartment_id"], for_update=True)
    household = household_dao.find_household_by_id(conn, hh_id, for_update=True)
    if not apartment or not household:
        raise NotFoundError(f"Không tìm thấy hộ gia đình #{hh_id}.")
    return household, apartment


def _release_apartment_if_empty(conn: Any, apartment: dict[str, Any]) -> None:
    apt_id = apartment["id"]
    if apartment["status"] != "INACTIVE" and not household_dao.find_active_household(conn, apt_id, for_update=True):
        base_dao.execute_write(conn, "UPDATE apartments SET status = 'VACANT' WHERE id = ?", (apt_id,))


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

    with transaction() as conn:
        if base_dao.fetch_one(conn, "SELECT id FROM households WHERE UPPER(household_code) = ?", (code,)):
            raise ConflictError(f"Mã hộ '{code}' đã tồn tại.", field="household_code")
        hh_id, apt_number = _insert_household(conn, apt_id, code, phone, status)
        log_action(conn, admin["id"], "HOUSEHOLD_CREATE", f"hh:{code}", f"APT:{apt_number}", is_alert=False)
    return get_household_detail(admin, hh_id)


def update_household_in_tx(conn: Any, actor_id: int, hh_id: int, data: dict[str, Any]) -> dict[str, Any]:
    existing, apartment = _lock_household_and_apartment(conn, hh_id)

    code = (data.get("household_code") or existing["household_code"]).strip().upper()
    if not code:
        raise ValidationError("Mã hộ không được để trống.", field="household_code")
    if base_dao.fetch_one(conn, "SELECT id FROM households WHERE UPPER(household_code) = ? AND id != ?", (code, hh_id)):
        raise ConflictError(f"Mã hộ '{code}' đã tồn tại.", field="household_code")

    phone = validate_phone(data.get("phone") if "phone" in data else existing["phone"], field="phone")
    status = (data.get("status") or existing["status"]).strip().upper()
    if status not in VALID_HH_STATUS:
        raise ValidationError("Trạng thái hộ gia đình không hợp lệ.", field="status")
    if status == "ACTIVE":
        _validate_active_household_apartment(conn, apartment, exclude_id=hh_id, for_update=True)

    head_id = existing["head_resident_id"]
    if "head_resident_id" in data:
        raw_head = data.get("head_resident_id")
        if raw_head in (None, ""):
            head_id = None
        else:
            try:
                head_id = int(str(raw_head))
            except ValueError as exc:
                raise ValidationError("Mã nhân khẩu của chủ hộ phải là số nguyên.", field="head_resident_id") from exc
            res = household_dao.find_resident_by_id(conn, head_id, for_update=True)
            if not res or res["household_id"] != hh_id:
                raise ValidationError("Chủ hộ phải là nhân khẩu thuộc hộ gia đình này.", field="head_resident_id")

    base_dao.execute_write(
        conn,
        "UPDATE households SET household_code = ?, head_resident_id = ?, phone = ?, status = ? WHERE id = ?",
        (code, head_id, encrypt_field(phone), status, hh_id),
    )
    if status == "ACTIVE" and apartment["status"] != "OCCUPIED":
        base_dao.execute_write(conn, "UPDATE apartments SET status = 'OCCUPIED' WHERE id = ?", (apartment["id"],))
    elif status != "ACTIVE" and existing["status"] == "ACTIVE":
        _release_apartment_if_empty(conn, apartment)
    log_action(conn, actor_id, "HOUSEHOLD_UPDATE", f"hh:{code}", f"STATUS:{status}", is_alert=False)
    return household_dao.find_household_detail(conn, hh_id)  # type: ignore[return-value]


def update_household(actor: dict[str, Any] | None, hh_id: int, data: dict[str, Any]) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    with transaction() as conn:
        update_household_in_tx(conn, int(admin["id"]), hh_id, data)
    return get_household_detail(admin, hh_id)


def deactivate_household(actor: dict[str, Any] | None, hh_id: int) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    with transaction() as conn:
        existing, apartment = _lock_household_and_apartment(conn, hh_id)
        if household_dao.has_household_history(conn, hh_id):
            base_dao.execute_write(conn, "UPDATE households SET status = 'INACTIVE' WHERE id = ?", (hh_id,))
            if existing["status"] == "ACTIVE":
                _release_apartment_if_empty(conn, apartment)
            log_action(conn, admin["id"], "HOUSEHOLD_DISABLE", f"hh:{existing['household_code']}", "INACTIVE", is_alert=False)
            return {"id": hh_id, "action": "INACTIVE", "message": "Hộ gia đình đã có dữ liệu liên quan nên đã được chuyển sang Ngừng hiệu lực."}
        base_dao.execute_write(conn, "DELETE FROM households WHERE id = ?", (hh_id,))
        if existing["status"] == "ACTIVE":
            _release_apartment_if_empty(conn, apartment)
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
        kw_raw = keyword.strip()
        kw = f"%{kw_raw}%"
        cccd_hash = blind_index(kw_raw, "cccd")
        where.append("(r.full_name LIKE ? OR r.id_number_hash = ? OR h.household_code LIKE ? OR a.apartment_number LIKE ?)")
        params.extend([kw, cccd_hash or "", kw, kw])

    where_sql = " AND ".join(where)
    offset = max(0, (page - 1) * page_size)

    with db_session() as conn:
        total = household_dao.count_rows(
            conn,
            f"""
            SELECT COUNT(*) FROM residents r
            JOIN households h ON h.id = r.household_id
            JOIN apartments a ON a.id = h.apartment_id
            WHERE {where_sql}
            """,
            params,
        )
        rows = base_dao.fetch_all(
            conn,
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
        )

    items = []
    for d in rows:
        household_dao.decrypt_resident(d)
        d.pop("id_number_hash", None)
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
    id_hash = blind_index(id_number, "cccd") if id_number else None
    if id_hash:
        if household_dao.find_resident_by_id_hash(conn, id_hash, exclude_id=exclude_resident_id):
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
    if not base_dao.fetch_one(conn, "SELECT id FROM households WHERE id = ?", (hh_id,)):
        raise ValidationError("Hộ gia đình không tồn tại.", field="household_id")

    return {
        "full_name": full_name,
        "date_of_birth": dob.isoformat(),
        "gender": gender,
        "id_number": id_number,
        "id_number_enc": encrypt_field(id_number),
        "id_number_hash": id_hash,
        "relationship": relationship,
        "household_id": hh_id,
        "status": status,
    }


def create_resident_in_tx(conn: Any, actor_id: int, data: dict[str, Any]) -> dict[str, Any]:
    cleaned = _validate_resident_payload(conn, data)
    rid = base_dao.execute_insert(
        conn,
        """
        INSERT INTO residents (full_name, date_of_birth, gender, id_number, id_number_hash, relationship, household_id, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            cleaned["full_name"],
            cleaned["date_of_birth"],
            cleaned["gender"],
            cleaned["id_number_enc"],
            cleaned["id_number_hash"],
            cleaned["relationship"],
            cleaned["household_id"],
            cleaned["status"],
        ),
    )
    if cleaned["relationship"] == "Chủ hộ":
        base_dao.execute_write(
            conn,
            "UPDATE households SET head_resident_id = ? WHERE id = ? AND head_resident_id IS NULL",
            (rid, cleaned["household_id"]),
        )
    # Ghi lịch sử biến động ban đầu (CHUYEN_DEN) trong cùng giao dịch (UC005)
    household_dao.insert_residence_record(
        conn,
        resident_id=rid,
        rtype="CHUYEN_DEN",
        from_date=date.today().isoformat(),
        to_date=None,
        address=None,
        reason="Thêm mới nhân khẩu vào hộ",
        status="ACTIVE",
    )
    log_action(conn, actor_id, "RESIDENT_CREATE", f"resident:{rid}", cleaned["full_name"], is_alert=False)
    row = household_dao.find_resident_with_household(conn, rid)
    if row:
        row.pop("id_number_hash", None)
    return row  # type: ignore[return-value]


def create_resident(actor: dict[str, Any] | None, data: dict[str, Any]) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    with transaction() as conn:
        return create_resident_in_tx(conn, int(admin["id"]), data)


def _lock_resident_membership(
    conn: Any, resident_id: int, raw_destination: Any = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    existing = household_dao.find_resident_by_id(conn, resident_id)
    if not existing:
        raise NotFoundError(f"Không tìm thấy nhân khẩu #{resident_id}.")
    source_id = existing["household_id"]
    try:
        destination_id = int(str(raw_destination)) if raw_destination is not None else source_id
    except ValueError as exc:
        raise ValidationError("Vui lòng chọn hộ gia đình.", field="household_id") from exc
    # Đồng nhất thứ tự khóa với thao tác chọn chủ hộ. Khi đổi hộ, khóa cả hai hộ theo ID.
    households = {
        hh_id: household_dao.find_household_by_id(conn, hh_id, for_update=True)
        for hh_id in sorted({source_id, destination_id})
    }
    existing = household_dao.find_resident_by_id(conn, resident_id, for_update=True)
    if not existing:
        raise NotFoundError(f"Không tìm thấy nhân khẩu #{resident_id}.")
    source = households[source_id]
    if not source or existing["household_id"] != source_id:
        raise ConflictError("Hộ của nhân khẩu đã thay đổi. Vui lòng tải lại hồ sơ.", field="household_id")
    if not households[destination_id]:
        raise ValidationError("Hộ gia đình không tồn tại.", field="household_id")
    return existing, source


def update_resident_in_tx(conn: Any, actor_id: int, resident_id: int, data: dict[str, Any]) -> dict[str, Any]:
    existing, source = _lock_resident_membership(conn, resident_id, data.get("household_id"))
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
    if cleaned["household_id"] != source["id"] and source["head_resident_id"] == resident_id:
        raise ConflictError("Vui lòng chọn chủ hộ khác trước khi chuyển nhân khẩu này sang hộ khác.", field="household_id")

    base_dao.execute_write(
        conn,
        """
        UPDATE residents
        SET full_name = ?, date_of_birth = ?, gender = ?, id_number = ?, id_number_hash = ?, relationship = ?, household_id = ?, status = ?
        WHERE id = ?
        """,
        (
            cleaned["full_name"],
            cleaned["date_of_birth"],
            cleaned["gender"],
            cleaned["id_number_enc"],
            cleaned["id_number_hash"],
            cleaned["relationship"],
            cleaned["household_id"],
            cleaned["status"],
            resident_id,
        ),
    )

    # UC005: Ghi lịch sử biến động vào residence_records trong cùng giao dịch khi đổi trạng thái hoặc thông tin
    eff_date_obj = parse_date(data.get("effective_date"), field="effective_date", required=False) or date.today()
    change_reason = (data.get("change_reason") or "").strip()
    old_status = existing["status"]
    new_status = cleaned["status"]
    if old_status != new_status:
        rec_type = new_status if new_status in ("CHUYEN_DI", "TAM_TRU", "TAM_VANG") else ("CHUYEN_DEN" if new_status == "THUONG_TRU" else "THAY_DOI")
        household_dao.insert_residence_record(
            conn,
            resident_id=resident_id,
            rtype=rec_type,
            from_date=eff_date_obj.isoformat(),
            to_date=None,
            address=(data.get("address") or "").strip() or None,
            reason=change_reason or f"Chuyển trạng thái cư trú: {old_status} → {new_status}",
            status="ACTIVE",
        )
    elif (
        existing["full_name"] != cleaned["full_name"]
        or existing["date_of_birth"] != cleaned["date_of_birth"]
        or existing["relationship"] != cleaned["relationship"]
        or existing["household_id"] != cleaned["household_id"]
        or (existing.get("id_number") or "") != (cleaned["id_number"] or "")
    ):
        household_dao.insert_residence_record(
            conn,
            resident_id=resident_id,
            rtype="THAY_DOI",
            from_date=eff_date_obj.isoformat(),
            to_date=None,
            address=None,
            reason=change_reason or "Cập nhật thông tin hồ sơ nhân khẩu",
            status="ACTIVE",
        )

    log_action(conn, actor_id, "RESIDENT_UPDATE", f"resident:{resident_id}", cleaned["status"], is_alert=False)
    row = household_dao.find_resident_with_household(conn, resident_id)
    if row:
        row.pop("id_number_hash", None)
    return row  # type: ignore[return-value]


def update_resident(actor: dict[str, Any] | None, resident_id: int, data: dict[str, Any]) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    with transaction() as conn:
        return update_resident_in_tx(conn, int(admin["id"]), resident_id, data)


def deactivate_resident(actor: dict[str, Any] | None, resident_id: int) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    with transaction() as conn:
        _, source = _lock_resident_membership(conn, resident_id)
        if source["head_resident_id"] == resident_id or base_dao.fetch_one(
            conn, "SELECT id FROM households WHERE head_resident_id = ?", (resident_id,),
        ):
            raise ConflictError("Nhân khẩu này đang là Chủ hộ. Vui lòng đổi Chủ hộ khác trước khi ngừng cư trú.")
        has_records = household_dao.count_rows(conn, "SELECT COUNT(*) FROM residence_records WHERE resident_id = ?", (resident_id,)) > 0
        if has_records:
            base_dao.execute_write(conn, "UPDATE residents SET status = 'INACTIVE' WHERE id = ?", (resident_id,))
            log_action(conn, admin["id"], "RESIDENT_DISABLE", f"resident:{resident_id}", "INACTIVE", is_alert=False)
            return {"id": resident_id, "action": "INACTIVE", "message": "Nhân khẩu đã có lịch sử cư trú nên được chuyển sang Ngừng cư trú."}
        base_dao.execute_write(conn, "DELETE FROM residents WHERE id = ?", (resident_id,))
        log_action(conn, admin["id"], "RESIDENT_DELETE", f"resident:{resident_id}", "DELETED", is_alert=False)
        return {"id": resident_id, "action": "DELETED", "message": "Đã xóa hồ sơ nhân khẩu."}


def _compute_validity(rec: dict[str, Any], today_iso: str, soon_iso: str) -> str:
    if rec.get("status") == "ENDED_EARLY":
        return "ENDED_EARLY"
    to_date = rec.get("to_date")
    if not to_date:
        return "ACTIVE"
    if to_date < today_iso:
        return "EXPIRED"
    if to_date <= soon_iso:
        return "EXPIRING_SOON"
    return "ACTIVE"


def list_residence_records(
    actor: dict[str, Any] | None,
    rtype: str | None = None,
    keyword: str | None = None,
    validity: str | None = None,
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
        where.append("(r.full_name LIKE ? OR h.household_code LIKE ? OR COALESCE(rr.reason, '') LIKE ? OR COALESCE(rr.address, '') LIKE ?)")
        params.extend([kw, kw, kw, kw])

    today_iso = date.today().isoformat()
    soon_iso = (date.today() + timedelta(days=7)).isoformat()
    if validity and validity.strip():
        v = validity.strip().upper()
        if v == "ACTIVE":
            where.append("rr.status != 'ENDED_EARLY' AND (rr.to_date IS NULL OR rr.to_date >= ?)")
            params.append(today_iso)
        elif v == "EXPIRING_SOON":
            where.append("rr.status != 'ENDED_EARLY' AND rr.to_date IS NOT NULL AND rr.to_date >= ? AND rr.to_date <= ?")
            params.extend([today_iso, soon_iso])
        elif v == "EXPIRED":
            where.append("(rr.status = 'ENDED_EARLY' OR (rr.to_date IS NOT NULL AND rr.to_date < ?))")
            params.append(today_iso)

    where_sql = " AND ".join(where)
    offset = max(0, (page - 1) * page_size)

    with db_session() as conn:
        total = household_dao.count_rows(
            conn,
            f"""
            SELECT COUNT(*) FROM residence_records rr
            JOIN residents r ON r.id = rr.resident_id
            JOIN households h ON h.id = r.household_id
            WHERE {where_sql}
            """,
            params,
        )
        rows = base_dao.fetch_all(
            conn,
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
        )

    for rec in rows:
        rec["validity_state"] = _compute_validity(rec, today_iso, soon_iso)
    return {"items": rows, "total": int(total), "page": page, "page_size": page_size}


def create_residence_record_in_tx(conn: Any, actor_id: int, data: dict[str, Any]) -> dict[str, Any]:
    try:
        resident_id = int(data.get("resident_id"))
    except (TypeError, ValueError) as exc:
        raise ValidationError("Vui lòng chọn nhân khẩu.", field="resident_id") from exc
    res = household_dao.find_resident_by_id(conn, resident_id)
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

    address = (data.get("address") or "").strip() or None
    reason = (data.get("reason") or "").strip() or None

    # Kiểm tra trùng khoảng thời gian cho hồ sơ TAM_TRU / TAM_VANG (UC005)
    if rtype in ("TAM_TRU", "TAM_VANG") and not bool(data.get("allow_overlap")):
        overlap = household_dao.find_overlapping_residence_record(
            conn, resident_id, rtype, from_date.isoformat(), to_date.isoformat() if to_date else None
        )
        if overlap:
            raise ConflictError(
                f"Nhân khẩu {res['full_name']} đã có hồ sơ {rtype} trùng thời gian ({overlap['from_date']} – {overlap['to_date'] or 'không thời hạn'}). "
                "Vui lòng gia hạn hồ sơ hiện có hoặc kết thúc sớm trước khi tạo mới.",
                field="from_date",
            )

    rec_id = household_dao.insert_residence_record(
        conn,
        resident_id=resident_id,
        rtype=rtype,
        from_date=from_date.isoformat(),
        to_date=to_date.isoformat() if to_date else None,
        address=address,
        reason=reason,
        status="ACTIVE",
    )
    if rtype in ("TAM_TRU", "TAM_VANG", "CHUYEN_DI"):
        base_dao.execute_write(conn, "UPDATE residents SET status = ? WHERE id = ?", (rtype, resident_id))
    elif rtype == "CHUYEN_DEN":
        base_dao.execute_write(conn, "UPDATE residents SET status = 'THUONG_TRU' WHERE id = ?", (resident_id,))

    log_action(conn, actor_id, "RESIDENCE_RECORD", f"resident:{resident_id}", rtype, is_alert=False)
    row = household_dao.find_residence_record_by_id(conn, rec_id)
    return row  # type: ignore[return-value]


def create_residence_record(actor: dict[str, Any] | None, data: dict[str, Any]) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    with transaction() as conn:
        return create_residence_record_in_tx(conn, int(admin["id"]), data)


def update_residence_record(actor: dict[str, Any] | None, record_id: int, data: dict[str, Any]) -> dict[str, Any]:
    """Gia hạn (EXTEND) hoặc Kết thúc sớm (END_EARLY) hồ sơ tạm trú/tạm vắng có lưu lịch sử (UC005)."""
    admin = require_role(actor, ROLE_ADMIN)
    action = (data.get("action") or "EXTEND").strip().upper()
    if action not in ("EXTEND", "END_EARLY"):
        raise ValidationError("Hành động chỉ hỗ trợ EXTEND (gia hạn) hoặc END_EARLY (kết thúc sớm).", field="action")

    with transaction() as conn:
        existing = household_dao.find_residence_record_by_id(conn, record_id)
        if not existing:
            raise NotFoundError(f"Không tìm thấy hồ sơ cư trú #{record_id}.")
        if existing.get("status") == "ENDED_EARLY":
            raise ConflictError("Hồ sơ này đã được kết thúc sớm trước đó.")

        from_date = parse_date(existing["from_date"], required=True)
        assert from_date is not None
        new_to = parse_date(data.get("to_date"), field="to_date", required=(action == "EXTEND"))
        if action == "END_EARLY":
            end_dt = new_to or date.today()
            if end_dt < from_date:
                raise ValidationError("Ngày kết thúc sớm không được trước ngày bắt đầu.", field="to_date")
            reason_note = (data.get("reason") or "").strip()
            combined_reason = f"{existing.get('reason') or ''} | Kết thúc sớm ({end_dt.isoformat()}): {reason_note}".strip(" |")
            household_dao.update_residence_record(
                conn,
                record_id,
                to_date=end_dt.isoformat(),
                address=(data.get("address") if "address" in data else existing.get("address")),
                reason=combined_reason,
                status="ENDED_EARLY",
            )
            if existing["type"] == "TAM_VANG":
                base_dao.execute_write(conn, "UPDATE residents SET status = 'THUONG_TRU' WHERE id = ?", (existing["resident_id"],))
            log_action(conn, admin["id"], "RESIDENCE_END_EARLY", f"record:{record_id}", end_dt.isoformat(), is_alert=False)
        else:
            assert new_to is not None
            if new_to < from_date:
                raise ValidationError("Ngày gia hạn mới không được trước ngày bắt đầu.", field="to_date")
            overlap = household_dao.find_overlapping_residence_record(
                conn,
                int(existing["resident_id"]),
                existing["type"],
                existing["from_date"],
                new_to.isoformat(),
                exclude_record_id=record_id,
            )
            if overlap:
                raise ConflictError("Ngày gia hạn mới bị chồng lấn với một hồ sơ cư trú khác của nhân khẩu này.", field="to_date")
            reason_note = (data.get("reason") or "").strip()
            combined_reason = (
                f"{existing.get('reason') or ''} | Gia hạn đến {new_to.isoformat()}" + (f": {reason_note}" if reason_note else "")
            ).strip(" |")
            household_dao.update_residence_record(
                conn,
                record_id,
                to_date=new_to.isoformat(),
                address=(data.get("address") if "address" in data else existing.get("address")),
                reason=combined_reason,
                status="EXTENDED",
            )
            log_action(conn, admin["id"], "RESIDENCE_EXTEND", f"record:{record_id}", new_to.isoformat(), is_alert=False)

        updated = household_dao.find_residence_record_by_id(conn, record_id)
    return updated  # type: ignore[return-value]


# ============================================================================
# 4. NHẬP DỮ LIỆU TỪ BIỂU MẪU CSV & EXCEL (.xlsx) CHUẨN HÓA (UC007)
# ============================================================================

IMPORT_TEMPLATES: dict[str, tuple[list[str], list[list[str]]]] = {
    "APARTMENT": (
        ["apartment_number", "floor", "area", "status"],
        [
            ["apartment_number", "floor", "area", "status"],
            ["1701", "17", "82.50", "VACANT"],
            ["1702", "17", "95.00", "VACANT"],
        ],
    ),
    "HOUSEHOLD": (
        ["household_code", "apartment_number", "phone", "status"],
        [
            ["household_code", "apartment_number", "phone", "status"],
            ["H1701", "1701", "0912334455", "ACTIVE"],
        ],
    ),
    "RESIDENT": (
        ["household_code", "full_name", "date_of_birth", "gender", "id_number", "relationship", "status"],
        [
            ["household_code", "full_name", "date_of_birth", "gender", "id_number", "relationship", "status"],
            ["H1201", "Nguyễn Văn Bình", "1992-05-10", "Nam", "001092008899", "Em trai", "THUONG_TRU"],
        ],
    ),
}


def get_import_template(actor: dict[str, Any] | None, data_type: str, fmt: str = "csv") -> tuple[str, bytes, str]:
    require_role(actor, ROLE_ADMIN)
    dt = (data_type or "").strip().upper()
    if dt not in IMPORT_TEMPLATES:
        raise ValidationError("Loại biểu mẫu import chỉ hỗ trợ APARTMENT, HOUSEHOLD hoặc RESIDENT.")
    _, rows = IMPORT_TEMPLATES[dt]
    if (fmt or "csv").strip().lower() == "xlsx":
        return (
            f"mau_nhap_{dt.lower()}.xlsx",
            rows_to_xlsx_bytes(rows, sheet_name=dt),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerows(rows)
    return (
        f"mau_nhap_{dt.lower()}.csv",
        ("\ufeff" + buf.getvalue()).encode("utf-8"),
        "text/csv; charset=utf-8",
    )


def _extract_csv_source(csv_text: str | None, xlsx_base64: str | None) -> str:
    if xlsx_base64 and str(xlsx_base64).strip():
        try:
            return xlsx_base64_to_csv_text(str(xlsx_base64))
        except Exception as exc:
            raise ValidationError(f"Không thể đọc tệp Excel (.xlsx): {exc}", field="xlsx_base64") from exc
    return csv_text or ""


def _parse_and_validate_csv(conn: Any, data_type: str, csv_text: str) -> dict[str, Any]:
    dt = (data_type or "").strip().upper()
    if dt not in IMPORT_TEMPLATES:
        raise ValidationError("Loại dữ liệu import không hợp lệ.", field="data_type")
    expected_cols, _ = IMPORT_TEMPLATES[dt]
    text = (csv_text or "").lstrip("\ufeff").strip()
    if not text:
        raise ValidationError("Nội dung tệp nhập liệu rỗng.", field="csv_text")

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValidationError("Tệp thiếu dòng tiêu đề cột.", field="csv_text")
    actual_cols = [c.strip() for c in reader.fieldnames]
    missing = [c for c in expected_cols if c not in actual_cols]
    if missing:
        raise ValidationError(
            f"Tệp thiếu cột bắt buộc: {', '.join(missing)}.",
            field="csv_text",
        )

    valid_rows: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    seen_keys: set[str] = set()
    active_apartments: set[int] = set()

    for idx, raw_row in enumerate(reader, start=2):
        row = {k.strip(): (v.strip() if v is not None else "") for k, v in raw_row.items() if k}
        try:
            if dt == "APARTMENT":
                apt_num = row["apartment_number"].upper()
                if not apt_num:
                    raise ValueError("Thiếu apartment_number")
                if apt_num in seen_keys or household_dao.find_apartment_by_number(conn, apt_num):
                    raise ValueError(f"Trùng mã căn hộ {apt_num}")
                floor, area = _validate_apartment_dimensions(row["floor"], row["area"])
                status = (row.get("status") or "VACANT").upper()
                if status not in VALID_APT_STATUS:
                    raise ValueError(f"Trạng thái không hợp lệ: {status}")
                seen_keys.add(apt_num)
                valid_rows.append({"line": idx, "apartment_number": apt_num, "floor": floor, "area": area, "status": status})

            elif dt == "HOUSEHOLD":
                hh_code = row["household_code"].upper()
                apt_num = row["apartment_number"].upper()
                if not hh_code or not apt_num:
                    raise ValueError("Thiếu household_code hoặc apartment_number")
                if hh_code in seen_keys or base_dao.fetch_one(conn, "SELECT id FROM households WHERE UPPER(household_code) = ?", (hh_code,)):
                    raise ValueError(f"Trùng mã hộ {hh_code}")
                apt = household_dao.find_apartment_by_number(conn, apt_num)
                if not apt:
                    raise ValueError(f"Không tìm thấy căn hộ {apt_num}")
                phone = validate_phone(row.get("phone"))
                status = (row.get("status") or "ACTIVE").upper()
                if status not in VALID_HH_STATUS:
                    raise ValueError(f"Trạng thái không hợp lệ: {status}")
                if status == "ACTIVE":
                    _validate_active_household_apartment(conn, apt)
                    if apt["id"] in active_apartments:
                        raise ValueError(f"Tệp có nhiều hộ hoạt động ở căn {apt_num}")
                    active_apartments.add(apt["id"])
                seen_keys.add(hh_code)
                valid_rows.append({"line": idx, "household_code": hh_code, "apartment_id": int(apt["id"]), "apartment_number": apt_num, "phone": phone, "status": status})

            elif dt == "RESIDENT":
                hh_code = row["household_code"].upper()
                hh = base_dao.fetch_one(conn, "SELECT id FROM households WHERE UPPER(household_code) = ?", (hh_code,))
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
                cccd_hash = blind_index(cccd, "cccd") if cccd else None
                if cccd_hash:
                    if cccd_hash in seen_keys or household_dao.find_resident_by_id_hash(conn, cccd_hash):
                        raise ValueError(f"Trùng số CCCD {cccd}")
                    seen_keys.add(cccd_hash)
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
                        "id_number_hash": cccd_hash,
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


def preview_import(
    actor: dict[str, Any] | None,
    data_type: str,
    csv_text: str = "",
    xlsx_base64: str | None = None,
) -> dict[str, Any]:
    require_role(actor, ROLE_ADMIN)
    source = _extract_csv_source(csv_text, xlsx_base64)
    with db_session() as conn:
        return _parse_and_validate_csv(conn, data_type, source)


def confirm_import(
    actor: dict[str, Any] | None,
    data_type: str,
    file_name: str,
    csv_text: str = "",
    xlsx_base64: str | None = None,
) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    fname = (file_name or "import.csv").strip()
    source = _extract_csv_source(csv_text, xlsx_base64)
    with transaction() as conn:
        parsed = _parse_and_validate_csv(conn, data_type, source)
        if parsed["valid_count"] == 0:
            raise ValidationError("Không có dòng hợp lệ nào để nhập vào hệ thống.", details=parsed)

        dt = parsed["data_type"]
        for r in parsed["valid_rows"]:
            if dt == "APARTMENT":
                base_dao.execute_insert(
                    conn,
                    "INSERT INTO apartments (apartment_number, floor, area, status) VALUES (?, ?, ?, ?)",
                    (r["apartment_number"], r["floor"], r["area"], r["status"]),
                )
            elif dt == "HOUSEHOLD":
                _insert_household(conn, r["apartment_id"], r["household_code"], r["phone"], r["status"])
            elif dt == "RESIDENT":
                rid = base_dao.execute_insert(
                    conn,
                    "INSERT INTO residents (full_name, date_of_birth, gender, id_number, id_number_hash, relationship, household_id, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (r["full_name"], r["date_of_birth"], r["gender"], encrypt_field(r["id_number"]), r["id_number_hash"], r["relationship"], r["household_id"], r["status"]),
                )
                if r["relationship"] == "Chủ hộ":
                    base_dao.execute_write(
                        conn,
                        "UPDATE households SET head_resident_id = ? WHERE id = ? AND head_resident_id IS NULL",
                        (rid, r["household_id"]),
                    )

        household_dao.insert_import_history(
            conn, dt, fname, parsed["valid_count"], parsed["error_count"], int(admin["id"]), local_now_iso()
        )
        log_action(
            conn,
            admin["id"],
            "DATA_IMPORT",
            f"import:{dt}:{fname}",
            f"VALID={parsed['valid_count']},ERROR={parsed['error_count']}",
            is_alert=False,
        )
    return parsed


def list_import_histories(actor: dict[str, Any] | None) -> list[dict[str, Any]]:
    require_role(actor, ROLE_ADMIN)
    with db_session() as conn:
        return household_dao.list_import_histories(conn, limit=50)
