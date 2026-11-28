"""Tầng Service xử lý Yêu cầu / Phản ánh Ticket & Maker-Checker (UC008 - UC009)."""

from __future__ import annotations

import json
from datetime import date
from typing import Any

from app.core.config import ROLE_ADMIN, ROLE_RESIDENT
from app.core.formatting import calculate_age_on, local_now_iso, parse_date, validate_cccd
from app.core.security import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ValidationError,
    require_active_user,
    require_role,
)
from app.db.database import db_session, transaction
from app.services.household_service import create_residence_record_in_tx, create_resident_in_tx
from app.services.notification_service import publish_event_notification
from app.services.system_service import log_action, log_action_safe

VALID_TICKET_TYPES = {"SAI_PHI", "NHAN_KHAU", "HO_CAN_HO", "TAM_TRU_TAM_VANG", "KHAC"}
VALID_DECISIONS = {"APPROVED", "REJECTED", "NEED_INFO"}


def list_tickets(
    actor: dict[str, Any] | None,
    status: str | None = None,
    ttype: str | None = None,
    keyword: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    user = require_active_user(actor)
    if user["role"] not in (ROLE_ADMIN, ROLE_RESIDENT):
        log_action_safe(user["id"], "ACCESS_DENIED", "tickets:list", f"ROLE:{user['role']}", is_alert=True)
        raise ForbiddenError("Chỉ Ban Quản trị và Cư dân mới có quyền truy cập mục Yêu cầu / Phản ánh.")

    where = ["1=1"]
    params: list[Any] = []
    if user["role"] == ROLE_RESIDENT:
        if not user.get("household_id"):
            raise ForbiddenError("Tài khoản chưa liên kết hộ gia đình.")
        where.append("t.household_id = ?")
        params.append(user["household_id"])

    if status and status.strip():
        where.append("t.status = ?")
        params.append(status.strip().upper())
    if ttype and ttype.strip():
        where.append("t.type = ?")
        params.append(ttype.strip().upper())
    if keyword and keyword.strip():
        kw = f"%{keyword.strip()}%"
        where.append("(t.title LIKE ? OR t.content LIKE ? OR h.household_code LIKE ? OR a.apartment_number LIKE ?)")
        params.extend([kw, kw, kw, kw])

    where_sql = " AND ".join(where)
    offset = max(0, (page - 1) * page_size)

    with db_session() as conn:
        total = conn.execute(
            f"""
            SELECT COUNT(*) FROM tickets t
            JOIN households h ON h.id = t.household_id
            JOIN apartments a ON a.id = h.apartment_id
            WHERE {where_sql}
            """,
            params,
        ).fetchone()[0]
        pending_count = conn.execute(
            "SELECT COUNT(*) FROM tickets WHERE status IN ('PENDING', 'NEED_INFO')"
            + (" AND household_id = ?" if user["role"] == ROLE_RESIDENT else ""),
            [user["household_id"]] if user["role"] == ROLE_RESIDENT else [],
        ).fetchone()[0]
        rows = conn.execute(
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
        ).fetchall()

    items = []
    for r in rows:
        d = dict(r)
        if d.get("proposed_data"):
            try:
                d["proposed_json"] = json.loads(d["proposed_data"])
            except Exception:
                d["proposed_json"] = None
        else:
            d["proposed_json"] = None
        items.append(d)

    return {
        "items": items,
        "total": int(total),
        "pending_count": int(pending_count),
        "page": page,
        "page_size": page_size,
    }


def get_ticket_detail(actor: dict[str, Any] | None, ticket_id: int) -> dict[str, Any]:
    user = require_active_user(actor)
    with db_session() as conn:
        row = conn.execute(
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
        ).fetchone()
    if not row:
        raise NotFoundError(f"Không tìm thấy yêu cầu #{ticket_id}.")
    if user["role"] == ROLE_RESIDENT and int(row["household_id"]) != int(user.get("household_id") or -1):
        log_action_safe(user["id"], "ACCESS_DENIED", f"ticket:{ticket_id}", "CROSS_HOUSEHOLD_TICKET", is_alert=True)
        raise ForbiddenError("Cư dân chỉ được xem phản ánh của hộ gia đình mình.")
    if user["role"] not in (ROLE_ADMIN, ROLE_RESIDENT):
        raise ForbiddenError("Bạn không có quyền xem chi tiết yêu cầu này.")

    d = dict(row)
    if d.get("proposed_data"):
        try:
            d["proposed_json"] = json.loads(d["proposed_data"])
        except Exception:
            d["proposed_json"] = None
    else:
        d["proposed_json"] = None
    return d


# --- UC008: Cư dân gửi yêu cầu / phản ánh (Maker) ---
def create_ticket(actor: dict[str, Any] | None, data: dict[str, Any]) -> dict[str, Any]:
    resident = require_role(actor, ROLE_RESIDENT)
    hh_id = resident.get("household_id")
    if not hh_id:
        raise ForbiddenError("Tài khoản chưa liên kết hộ gia đình hợp lệ.")

    ttype = (data.get("type") or "").strip().upper()
    title = (data.get("title") or "").strip()
    content = (data.get("content") or "").strip()
    if ttype not in VALID_TICKET_TYPES:
        raise ValidationError("Loại yêu cầu không hợp lệ.", field="type")
    if not title:
        raise ValidationError("Vui lòng nhập Tiêu đề yêu cầu.", field="title")
    if not content:
        raise ValidationError("Vui lòng nhập Nội dung chi tiết.", field="content")

    proposed_raw = data.get("proposed_data")
    proposed_str: str | None = None
    if isinstance(proposed_raw, dict) and proposed_raw:
        # Kiểm tra cấu trúc đề xuất nếu là NHAN_KHAU hoặc TAM_TRU_TAM_VANG
        action = (proposed_raw.get("action") or "").strip().upper()
        if ttype == "NHAN_KHAU" and action == "ADD_RESIDENT":
            p_name = (proposed_raw.get("full_name") or "").strip()
            if len(p_name) < 2:
                raise ValidationError("Họ và tên nhân khẩu đề xuất không hợp lệ.", field="proposed_full_name")
            dob = parse_date(proposed_raw.get("date_of_birth"), field="proposed_date_of_birth", required=True)
            assert dob is not None
            if dob > date.today():
                raise ValidationError("Ngày sinh nhân khẩu đề xuất không được ở tương lai.", field="proposed_date_of_birth")
            age = calculate_age_on(dob, date.today())
            cccd = validate_cccd(proposed_raw.get("id_number"), required=(age >= 14), field="proposed_id_number")
            proposed_clean = {
                "action": "ADD_RESIDENT",
                "full_name": p_name,
                "date_of_birth": dob.isoformat(),
                "gender": (proposed_raw.get("gender") or "Nam").strip(),
                "id_number": cccd,
                "relationship": (proposed_raw.get("relationship") or "Thành viên").strip(),
                "status": (proposed_raw.get("status") or "THUONG_TRU").strip().upper(),
            }
            proposed_str = json.dumps(proposed_clean, ensure_ascii=False)
        elif ttype == "TAM_TRU_TAM_VANG" and action == "REGISTER_RESIDENCE":
            try:
                res_id = int(proposed_raw.get("resident_id"))
            except (TypeError, ValueError) as exc:
                raise ValidationError("Vui lòng chọn nhân khẩu thuộc hộ.", field="proposed_resident_id") from exc
            with db_session() as conn:
                res_row = conn.execute(
                    "SELECT id, household_id FROM residents WHERE id = ?", (res_id,)
                ).fetchone()
                if not res_row or int(res_row["household_id"]) != int(hh_id):
                    raise ForbiddenError("Nhân khẩu được chọn không thuộc hộ gia đình của bạn.")
            rtype = (proposed_raw.get("type") or "TAM_TRU").strip().upper()
            if rtype not in ("TAM_TRU", "TAM_VANG"):
                raise ValidationError("Loại đăng ký phải là TAM_TRU hoặc TAM_VANG.", field="proposed_type")
            fdate = parse_date(proposed_raw.get("from_date"), field="proposed_from_date", required=True)
            tdate = parse_date(proposed_raw.get("to_date"), field="proposed_to_date", required=True)
            assert fdate is not None and tdate is not None
            if fdate > tdate:
                raise ValidationError("Từ ngày không được sau Đến ngày.", field="proposed_to_date")
            proposed_clean = {
                "action": "REGISTER_RESIDENCE",
                "resident_id": res_id,
                "type": rtype,
                "from_date": fdate.isoformat(),
                "to_date": tdate.isoformat(),
                "reason": (proposed_raw.get("reason") or content).strip(),
            }
            proposed_str = json.dumps(proposed_clean, ensure_ascii=False)
        else:
            proposed_str = json.dumps(proposed_raw, ensure_ascii=False)

    with db_session() as conn:
        dup = conn.execute(
            """
            SELECT id FROM tickets
            WHERE household_id = ? AND type = ? AND LOWER(title) = LOWER(?) AND status IN ('PENDING', 'NEED_INFO')
            """,
            (hh_id, ttype, title),
        ).fetchone()
        if dup:
            raise ConflictError("Đã tồn tại yêu cầu tương tự đang chờ Ban Quản trị xử lý.", field="title")

    with transaction() as conn:
        cur = conn.execute(
            """
            INSERT INTO tickets (type, title, content, household_id, author_id, proposed_data, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 'PENDING', ?)
            """,
            (ttype, title, content, hh_id, resident["id"], proposed_str, local_now_iso()),
        )
        tid = int(cur.lastrowid)
        log_action(conn, resident["id"], "TICKET_CREATE", f"ticket:{tid}", ttype, is_alert=False)
        publish_event_notification(
            conn,
            f"Yêu cầu mới #{tid}: {title}",
            f"Hộ gia đình {resident.get('household_code') or hh_id} vừa gửi yêu cầu loại {ttype}.",
            "THONG_BAO",
            ROLE_ADMIN,
            related_entity_id=tid,
            publisher_id=resident["id"],
        )
    return get_ticket_detail(resident, tid)


# --- UC009: BQT xử lý, phê duyệt & áp dụng thay đổi (Checker) ---
def process_ticket(
    actor: dict[str, Any] | None,
    ticket_id: int,
    decision: str | None,
    response_text: str | None,
    apply_changes: bool = True,
) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    dec = (decision or "").strip().upper()
    resp = (response_text or "").strip()
    if dec not in VALID_DECISIONS:
        raise ValidationError("Quyết định xử lý phải là APPROVED, REJECTED hoặc NEED_INFO.", field="decision")
    if dec in ("REJECTED", "NEED_INFO") and not resp:
        raise ValidationError("Vui lòng nhập lý do từ chối hoặc yêu cầu bổ sung thông tin.", field="response")
    if not resp and dec == "APPROVED":
        resp = "Ban Quản trị đã phê duyệt yêu cầu."

    with transaction() as conn:
        ticket = conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
        if not ticket:
            raise NotFoundError(f"Không tìm thấy yêu cầu #{ticket_id}.")
        if ticket["status"] in ("APPROVED", "REJECTED"):
            raise ConflictError("Yêu cầu này đã được xử lý dứt điểm trước đó, không thể áp dụng lại.")

        applied_note = ""
        if dec == "APPROVED" and apply_changes and ticket["proposed_data"]:
            try:
                pdata = json.loads(ticket["proposed_data"])
            except Exception:
                pdata = None
            if isinstance(pdata, dict):
                action = (pdata.get("action") or "").upper()
                if action == "ADD_RESIDENT":
                    pdata_copy = dict(pdata)
                    pdata_copy["household_id"] = ticket["household_id"]
                    created_res = create_resident_in_tx(conn, int(admin["id"]), pdata_copy)
                    applied_note = f" (Đã tự động thêm nhân khẩu: {created_res['full_name']})"
                elif action == "REGISTER_RESIDENCE":
                    created_rec = create_residence_record_in_tx(conn, int(admin["id"]), pdata)
                    applied_note = f" (Đã tự động cập nhật hồ sơ {created_rec['type']})"

        conn.execute(
            """
            UPDATE tickets
            SET status = ?, response = ?, handler_id = ?, responded_at = ?
            WHERE id = ?
            """,
            (dec, resp + applied_note, admin["id"], local_now_iso(), ticket_id),
        )
        log_action(conn, admin["id"], "TICKET_PROCESS", f"ticket:{ticket_id}", dec, is_alert=False)
        publish_event_notification(
            conn,
            f"Kết quả xử lý yêu cầu #{ticket_id}: {ticket['title']}",
            f"Trạng thái: {dec}. Phản hồi của BQT: {resp}{applied_note}",
            "KET_QUA_TICKET",
            f"HOUSEHOLD:{ticket['household_id']}",
            related_entity_id=ticket_id,
            publisher_id=admin["id"],
        )
    return get_ticket_detail(admin, ticket_id)
