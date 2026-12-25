"""Tầng Service xử lý Yêu cầu / Phản ánh Ticket, Maker-Checker đối chiếu cũ/mới & Chứng từ (UC008 - UC009)."""

from __future__ import annotations

import base64
import json
import uuid
from datetime import date
from pathlib import Path
from typing import Any

from app.core.config import (
    ALLOWED_ATTACHMENT_EXTS,
    MAX_ATTACHMENT_BYTES,
    ROLE_ADMIN,
    ROLE_RESIDENT,
    get_upload_dir,
)
from app.core.formatting import (
    calculate_age_on,
    format_datetime_vn,
    local_now_iso,
    parse_date,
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
from app.dao import base_dao, billing_dao, household_dao, ticket_dao
from app.db.database import db_session, transaction
from app.services.household_service import (
    _lock_household_and_apartment,
    create_residence_record_in_tx,
    create_resident_in_tx,
    update_household_in_tx,
    update_resident_in_tx,
)
from app.services.notification_service import publish_event_notification
from app.services.system_service import log_action, log_action_safe

VALID_TICKET_TYPES = {"SAI_PHI", "NHAN_KHAU", "HO_CAN_HO", "TAM_TRU_TAM_VANG", "KHAC"}
VALID_DECISIONS = {"APPROVED", "REJECTED", "NEED_INFO"}
PROPOSAL_TYPES = {
    "ADD_RESIDENT": "NHAN_KHAU",
    "UPDATE_RESIDENT": "NHAN_KHAU",
    "UPDATE_HOUSEHOLD": "HO_CAN_HO",
    "REGISTER_RESIDENCE": "TAM_TRU_TAM_VANG",
}

FIELD_LABELS = {
    "full_name": "Họ và tên",
    "date_of_birth": "Ngày sinh",
    "gender": "Giới tính",
    "id_number": "Số CCCD",
    "relationship": "Quan hệ với chủ hộ",
    "status": "Trạng thái cư trú",
    "phone": "Số điện thoại hộ",
    "head_resident_id": "Chủ hộ (ID)",
}


def _save_attachment(name: str | None, b64_data: str | None) -> tuple[str | None, str | None]:
    if not b64_data or not str(b64_data).strip():
        return None, None
    safe_name = Path((name or "chung_tu.pdf").strip()).name
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_ATTACHMENT_EXTS:
        raise ValidationError(
            "Chứng từ đính kèm chỉ hỗ trợ định dạng JPG, JPEG, PNG hoặc PDF.",
            field="attachment",
        )
    cleaned = str(b64_data).strip()
    if "," in cleaned and cleaned.startswith("data:"):
        cleaned = cleaned.split(",", 1)[1]
    try:
        raw = base64.b64decode(cleaned)
    except Exception as exc:
        raise ValidationError("Dữ liệu tệp đính kèm không hợp lệ.", field="attachment") from exc
    if len(raw) == 0:
        raise ValidationError("Tệp đính kèm rỗng.", field="attachment")
    if len(raw) > MAX_ATTACHMENT_BYTES:
        raise ValidationError("Dung lượng chứng từ không được vượt quá 5 MB.", field="attachment")

    stored_name = f"tk_{uuid.uuid4().hex[:12]}{ext}"
    dest = get_upload_dir() / stored_name
    dest.write_bytes(raw)
    return safe_name, stored_name


def _build_comparison(
    conn: Any, proposed: dict[str, Any] | None, *, current_record: dict[str, Any] | None = None,
) -> tuple[list[dict[str, Any]], bool]:
    """So sánh dữ liệu cũ (lúc gửi), đề xuất mới và giá trị hiện tại trong CSDL (UC009 luồng 1 & 2b)."""
    if not isinstance(proposed, dict):
        return [], False
    action = (proposed.get("action") or "").upper()
    orig = proposed.get("original_data")
    if not isinstance(orig, dict):
        return [], False

    compare_keys: list[str] = []
    if action == "UPDATE_RESIDENT" and proposed.get("resident_id"):
        current_record = current_record or household_dao.find_resident_by_id(conn, int(proposed["resident_id"]))
        compare_keys = ["full_name", "date_of_birth", "gender", "id_number", "relationship", "status"]
    elif action == "UPDATE_HOUSEHOLD" and proposed.get("household_id"):
        current_record = current_record or household_dao.find_household_by_id(conn, int(proposed["household_id"]))
        compare_keys = ["phone", "head_resident_id"]
    else:
        return [], False

    diffs: list[dict[str, Any]] = []
    has_conflict = False
    for k in compare_keys:
        if k not in proposed and k not in orig:
            continue
        old_val = orig.get(k)
        new_val = proposed.get(k, old_val)
        cur_val = current_record.get(k) if current_record else None
        old_s = "" if old_val is None else str(old_val)
        new_s = "" if new_val is None else str(new_val)
        cur_s = "" if cur_val is None else str(cur_val)
        changed_since_submit = current_record is not None and cur_s != old_s
        if changed_since_submit:
            has_conflict = True
        if old_s != new_s or changed_since_submit:
            diffs.append(
                {
                    "field": k,
                    "label": FIELD_LABELS.get(k, k),
                    "old_value": old_s,
                    "new_value": new_s,
                    "current_value": cur_s,
                    "changed_since_submit": changed_since_submit,
                }
            )
    return diffs, has_conflict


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
    pending_where = "SELECT COUNT(*) FROM tickets WHERE status IN ('PENDING', 'NEED_INFO')" + (
        " AND household_id = ?" if user["role"] == ROLE_RESIDENT else ""
    )
    pending_params = [user["household_id"]] if user["role"] == ROLE_RESIDENT else []

    with db_session() as conn:
        total, pending_count, rows = ticket_dao.list_tickets_paginated(
            conn, where_sql, params, pending_where, pending_params, page_size, offset
        )

    items = []
    for d in rows:
        if d.get("proposed_data"):
            try:
                d["proposed_json"] = json.loads(d["proposed_data"])
            except Exception:
                d["proposed_json"] = None
        else:
            d["proposed_json"] = None
        d["has_attachment"] = bool(d.get("attachment_path"))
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
        row = ticket_dao.find_ticket_detail(conn, ticket_id)
        if not row:
            raise NotFoundError(f"Không tìm thấy yêu cầu #{ticket_id}.")
        if user["role"] == ROLE_RESIDENT and int(row["household_id"]) != int(user.get("household_id") or -1):
            log_action_safe(user["id"], "ACCESS_DENIED", f"ticket:{ticket_id}", "CROSS_HOUSEHOLD_TICKET", is_alert=True)
            raise ForbiddenError("Cư dân chỉ được xem phản ánh của hộ gia đình mình.")
        if user["role"] not in (ROLE_ADMIN, ROLE_RESIDENT):
            raise ForbiddenError("Bạn không có quyền xem chi tiết yêu cầu này.")

        if row.get("proposed_data"):
            try:
                row["proposed_json"] = json.loads(row["proposed_data"])
            except Exception:
                row["proposed_json"] = None
        else:
            row["proposed_json"] = None

        diffs, has_conflict = _build_comparison(conn, row["proposed_json"])
        row["diff_fields"] = diffs
        row["has_conflict"] = has_conflict
        row["has_attachment"] = bool(row.get("attachment_path"))
    return row


def get_ticket_attachment(actor: dict[str, Any] | None, ticket_id: int) -> tuple[str, Path]:
    user = require_active_user(actor)
    with db_session() as conn:
        row = ticket_dao.find_ticket_by_id(conn, ticket_id)
    if not row:
        raise NotFoundError(f"Không tìm thấy yêu cầu #{ticket_id}.")
    if user["role"] == ROLE_RESIDENT and int(row["household_id"]) != int(user.get("household_id") or -1):
        log_action_safe(user["id"], "ACCESS_DENIED", f"ticket_attachment:{ticket_id}", "CROSS_HOUSEHOLD", is_alert=True)
        raise ForbiddenError("Bạn không có quyền xem chứng từ của hộ gia đình khác.")
    if user["role"] not in (ROLE_ADMIN, ROLE_RESIDENT):
        raise ForbiddenError("Bạn không có quyền tải chứng từ này.")
    if not row.get("attachment_path"):
        raise NotFoundError("Yêu cầu này không có chứng từ đính kèm.")
    upload_dir = get_upload_dir()
    stored_name = row["attachment_path"]
    fp = upload_dir / stored_name
    if Path(stored_name).name != stored_name or fp.is_symlink() or fp.resolve().parent != upload_dir or not fp.is_file():
        raise NotFoundError("Tệp chứng từ không còn tồn tại trên máy chủ.")
    return (row.get("attachment_name") or fp.name), fp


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
        action = (proposed_raw.get("action") or "").strip().upper()
        if action in PROPOSAL_TYPES and PROPOSAL_TYPES[action] != ttype:
            raise ValidationError("Nội dung đề xuất không khớp loại yêu cầu.", field="proposed_data")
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

        elif ttype == "NHAN_KHAU" and action == "UPDATE_RESIDENT":
            try:
                res_id = int(proposed_raw.get("resident_id"))
            except (TypeError, ValueError) as exc:
                raise ValidationError("Vui lòng chọn nhân khẩu cần sửa.", field="proposed_resident_id") from exc
            with db_session() as conn:
                cur_res = household_dao.find_resident_by_id(conn, res_id)
                if not cur_res or int(cur_res["household_id"]) != int(hh_id):
                    raise ForbiddenError("Nhân khẩu được chọn không thuộc hộ gia đình của bạn.")
            p_name = (proposed_raw.get("full_name") or cur_res["full_name"]).strip()
            if len(p_name) < 2:
                raise ValidationError("Họ và tên nhân khẩu đề xuất không hợp lệ.", field="proposed_full_name")
            dob = parse_date(
                proposed_raw.get("date_of_birth") or cur_res["date_of_birth"],
                field="proposed_date_of_birth",
                required=True,
            )
            assert dob is not None
            if dob > date.today():
                raise ValidationError("Ngày sinh không được ở tương lai.", field="proposed_date_of_birth")
            age = calculate_age_on(dob, date.today())
            raw_cccd = proposed_raw.get("id_number") if "id_number" in proposed_raw else cur_res.get("id_number")
            cccd = validate_cccd(raw_cccd, required=(age >= 14), field="proposed_id_number")
            proposed_clean = {
                "action": "UPDATE_RESIDENT",
                "resident_id": res_id,
                "full_name": p_name,
                "date_of_birth": dob.isoformat(),
                "gender": (proposed_raw.get("gender") or cur_res.get("gender") or "Nam").strip(),
                "id_number": cccd,
                "relationship": (proposed_raw.get("relationship") or cur_res.get("relationship") or "Thành viên").strip(),
                "status": (proposed_raw.get("status") or cur_res.get("status") or "THUONG_TRU").strip().upper(),
                "original_data": {
                    "full_name": cur_res["full_name"],
                    "date_of_birth": cur_res.get("date_of_birth") or "",
                    "gender": cur_res.get("gender") or "",
                    "id_number": cur_res.get("id_number") or "",
                    "relationship": cur_res.get("relationship") or "",
                    "status": cur_res.get("status") or "",
                },
            }
            proposed_str = json.dumps(proposed_clean, ensure_ascii=False)

        elif ttype == "HO_CAN_HO" and action == "UPDATE_HOUSEHOLD":
            with db_session() as conn:
                cur_hh = household_dao.find_household_by_id(conn, int(hh_id))
                if not cur_hh:
                    raise NotFoundError("Không tìm thấy hộ gia đình.")
                new_phone = validate_phone(
                    proposed_raw.get("phone") if "phone" in proposed_raw else cur_hh.get("phone"),
                    field="proposed_phone",
                )
                new_head = cur_hh.get("head_resident_id")
                if proposed_raw.get("head_resident_id") not in (None, ""):
                    new_head = int(proposed_raw["head_resident_id"])
                    head_res = household_dao.find_resident_by_id(conn, new_head)
                    if not head_res or int(head_res["household_id"]) != int(hh_id):
                        raise ForbiddenError("Chủ hộ đề xuất không thuộc hộ gia đình của bạn.")
            proposed_clean = {
                "action": "UPDATE_HOUSEHOLD",
                "household_id": int(hh_id),
                "phone": new_phone,
                "head_resident_id": new_head,
                "original_data": {
                    "phone": cur_hh.get("phone") or "",
                    "head_resident_id": cur_hh.get("head_resident_id"),
                },
            }
            proposed_str = json.dumps(proposed_clean, ensure_ascii=False)

        elif ttype == "TAM_TRU_TAM_VANG" and action == "REGISTER_RESIDENCE":
            try:
                res_id = int(proposed_raw.get("resident_id"))
            except (TypeError, ValueError) as exc:
                raise ValidationError("Vui lòng chọn nhân khẩu thuộc hộ.", field="proposed_resident_id") from exc
            with db_session() as conn:
                res_row = household_dao.find_resident_by_id(conn, res_id)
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
                "resident_name": res_row["full_name"],
                "type": rtype,
                "from_date": fdate.isoformat(),
                "to_date": tdate.isoformat(),
                "address": (proposed_raw.get("address") or "").strip() or None,
                "reason": (proposed_raw.get("reason") or content).strip(),
            }
            proposed_str = json.dumps(proposed_clean, ensure_ascii=False)

        elif ttype == "SAI_PHI" and proposed_raw.get("invoice_id") not in (None, ""):
            inv_id = int(proposed_raw["invoice_id"])
            with db_session() as conn:
                inv = base_dao.fetch_one(
                    conn,
                    """
                    SELECT i.*, fc.name AS fee_name
                    FROM invoices i JOIN fee_categories fc ON fc.id = i.fee_category_id
                    WHERE i.id = ?
                    """,
                    (inv_id,),
                )
                if not inv or int(inv["household_id"]) != int(hh_id):
                    raise ForbiddenError("Khoản phí phản ánh không thuộc hộ gia đình của bạn.")
            proposed_clean = {
                "action": "DISPUTE_FEE",
                "invoice_id": inv_id,
                "billing_month": inv["billing_month"],
                "fee_name": inv["fee_name"],
                "amount": inv["amount"],
                "paid_amount": inv["paid_amount"],
            }
            proposed_str = json.dumps(proposed_clean, ensure_ascii=False)
        else:
            proposed_str = json.dumps(proposed_raw, ensure_ascii=False)

    with db_session() as conn:
        duplicate = ticket_dao.find_duplicate_open_ticket(conn, int(hh_id), ttype, title)
        if duplicate and duplicate["status"] == "NEED_INFO":
            raise ConflictError(
                f"Yêu cầu #{duplicate['id']} cùng nội dung đang chờ bạn bổ sung thông tin. "
                "Hãy mở yêu cầu đó và chọn Gửi bổ sung.",
                field="title",
            )
        if duplicate:
            raise ConflictError("Đã tồn tại yêu cầu tương tự đang chờ Ban Quản trị xử lý.", field="title")

    with transaction() as conn:
        att_name, att_path = _save_attachment(data.get("attachment_name"), data.get("attachment_data_b64"))
        tid = ticket_dao.insert_ticket(
            conn,
            ttype=ttype,
            title=title,
            content=content,
            household_id=int(hh_id),
            author_id=int(resident["id"]),
            proposed_data=proposed_str,
            attachment_name=att_name,
            attachment_path=att_path,
            created_at=local_now_iso(),
        )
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


def supplement_ticket(actor: dict[str, Any] | None, ticket_id: int, data: dict[str, Any]) -> dict[str, Any]:
    """Cư dân bổ sung thông tin khi BQT yêu cầu; phiếu quay lại Chờ duyệt (UC008, UC009)."""
    resident = require_role(actor, ROLE_RESIDENT)
    text = str(data.get("content") or "").strip()
    if not text:
        raise ValidationError("Vui lòng nhập nội dung bổ sung.", field="content")

    with transaction() as conn:
        ticket = ticket_dao.find_ticket_by_id(conn, ticket_id, for_update=True)
        if not ticket:
            raise NotFoundError(f"Không tìm thấy yêu cầu #{ticket_id}.")
        if int(ticket["household_id"]) != int(resident.get("household_id") or -1):
            raise ForbiddenError("Cư dân chỉ được bổ sung yêu cầu của hộ gia đình mình.")
        if ticket["status"] != "NEED_INFO":
            raise ConflictError("Yêu cầu này không ở trạng thái Cần bổ sung.")

        sent_at = local_now_iso()
        att_name, att_path = _save_attachment(data.get("attachment_name"), data.get("attachment_data_b64"))
        ticket_dao.update_ticket_supplement(
            conn, ticket_id, f"{ticket['content']}\n\n[Bổ sung lúc {format_datetime_vn(sent_at)}]\n{text}",
            att_name or ticket["attachment_name"], att_path or ticket["attachment_path"],
        )
        replaced = f"NEW_ATTACHMENT,OLD:{ticket['attachment_path'] or '-'}" if att_path else "TEXT"
        log_action(conn, resident["id"], "TICKET_SUPPLEMENT", f"ticket:{ticket_id}", replaced, is_alert=False)
        publish_event_notification(
            conn,
            f"Cư dân bổ sung yêu cầu #{ticket_id}: {ticket['title']}",
            f"Hộ gia đình {resident.get('household_code') or ticket['household_id']} bổ sung lúc {format_datetime_vn(sent_at)}: {text}",
            "THONG_BAO",
            ROLE_ADMIN,
            related_entity_id=ticket_id,
            publisher_id=resident["id"],
        )
    return get_ticket_detail(resident, ticket_id)


def _lock_proposal_target(conn: Any, household_id: int, action: str, proposed: dict[str, Any]) -> dict[str, Any] | None:
    if action == "UPDATE_HOUSEHOLD":
        return _lock_household_and_apartment(conn, household_id)[0]
    if action in ("UPDATE_RESIDENT", "REGISTER_RESIDENCE"):
        if action == "UPDATE_RESIDENT":
            # Cùng thứ tự khóa hộ rồi nhân khẩu như cập nhật trực tiếp.
            household_dao.find_household_by_id(conn, household_id, for_update=True)
        current = household_dao.find_resident_by_id(conn, int(proposed["resident_id"]), for_update=True)
        if not current or current["household_id"] != household_id:
            raise ConflictError("Nhân khẩu đề xuất đã thay đổi hộ hoặc không còn tồn tại.")
        return current
    return None


# --- UC009: BQT xử lý, phê duyệt & áp dụng thay đổi (Checker) ---
def process_ticket(
    actor: dict[str, Any] | None,
    ticket_id: int,
    decision: str | None,
    response_text: str | None,
    apply_changes: bool = True,
    force_overwrite: bool = False,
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
        ticket = ticket_dao.find_ticket_by_id(conn, ticket_id, for_update=True)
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
                action = (pdata.get("action") or "").strip().upper()
                if action in PROPOSAL_TYPES and PROPOSAL_TYPES[action] != ticket["type"]:
                    raise ConflictError("Loại đề xuất không khớp yêu cầu đang được xử lý.")
                current = _lock_proposal_target(conn, ticket["household_id"], action, pdata)
                _, has_conflict = _build_comparison(conn, pdata, current_record=current)
                if has_conflict and not force_overwrite:
                    raise ConflictError(
                        "Hồ sơ gốc đã thay đổi kể từ lúc cư dân gửi yêu cầu (UC009 luồng 2b). "
                        "Vui lòng đối chiếu lại dữ liệu hiện tại trước khi xác nhận ghi đè."
                    )

                if action == "ADD_RESIDENT":
                    pdata_copy = dict(pdata)
                    pdata_copy["household_id"] = ticket["household_id"]
                    created_res = create_resident_in_tx(conn, int(admin["id"]), pdata_copy)
                    applied_note = f" (Đã tự động thêm nhân khẩu: {created_res['full_name']})"
                elif action == "UPDATE_RESIDENT":
                    pdata_copy = dict(pdata)
                    pdata_copy["household_id"] = ticket["household_id"]
                    pdata_copy["change_reason"] = f"Phê duyệt yêu cầu #{ticket_id}: {ticket['title']}"
                    updated_res = update_resident_in_tx(conn, int(admin["id"]), int(pdata["resident_id"]), pdata_copy)
                    applied_note = f" (Đã tự động cập nhật nhân khẩu: {updated_res['full_name']})"
                elif action == "UPDATE_HOUSEHOLD":
                    updated_hh = update_household_in_tx(conn, int(admin["id"]), int(ticket["household_id"]), pdata)
                    applied_note = f" (Đã tự động cập nhật thông tin hộ: {updated_hh['household_code']})"
                elif action == "REGISTER_RESIDENCE":
                    created_rec = create_residence_record_in_tx(conn, int(admin["id"]), pdata)
                    applied_note = f" (Đã tự động cập nhật hồ sơ {created_rec['type']})"

        ticket_dao.update_ticket_decision(
            conn, ticket_id, dec, resp + applied_note, int(admin["id"]), local_now_iso()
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
