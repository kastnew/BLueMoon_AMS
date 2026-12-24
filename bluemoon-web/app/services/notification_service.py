"""Tầng Service xử lý Thông báo điện tử & Nội quy chung cư (UC017 - UC018)."""

from __future__ import annotations

from datetime import date
from typing import Any

from app.core.config import ROLE_ADMIN, ROLE_RESIDENT, ROLE_TREASURER
from app.core.formatting import local_now_iso, parse_date
from app.core.security import NotFoundError, ValidationError, require_active_user, require_role
from app.dao import notification_dao
from app.db.database import MySQLConnectionAdapter, db_session, transaction
from app.services.system_service import log_action

VALID_TYPES = {
    "THONG_BAO",
    "NOI_QUY",
    "PHAT_HANH_PHI",
    "XAC_NHAN_THANH_TOAN",
    "NHAC_NO",
    "KET_QUA_TICKET",
    "CANH_BAO",
}
VALID_STATUSES = {"DRAFT", "PUBLISHED", "REVOKED"}


def _validate_target_group(target_group: str) -> str:
    tg = (target_group or "").strip()
    if tg in ("ALL", ROLE_ADMIN, ROLE_TREASURER, ROLE_RESIDENT):
        return tg
    if tg.startswith("HOUSEHOLD:") and tg.split(":", 1)[1].isdigit():
        return tg
    if tg.startswith("USER:") and tg.split(":", 1)[1].isdigit():
        return tg
    raise ValidationError(
        "Nhóm đối tượng nhận thông báo không hợp lệ (chấp nhận ALL, ADMIN_BQT, THU_QUY, CU_DAN, HOUSEHOLD:<id>, USER:<id>).",
        field="target_group",
    )


def _validate_effective_range(effective_from: Any, effective_to: Any) -> tuple[str | None, str | None]:
    fdate = parse_date(effective_from, field="effective_from", required=False)
    tdate = parse_date(effective_to, field="effective_to", required=False)
    if fdate and tdate and fdate > tdate:
        raise ValidationError("Ngày bắt đầu hiệu lực không được sau ngày hết hiệu lực.", field="effective_to")
    return (fdate.isoformat() if fdate else None), (tdate.isoformat() if tdate else None)


def publish_event_notification(
    conn: Any,
    title: str,
    content: str,
    ntype: str,
    target_group: str,
    related_entity_id: int | None = None,
    publisher_id: int | None = None,
) -> int | None:
    """Phát hành thông báo tự động theo sự kiện nghiệp vụ, chống trùng lặp (UC017 4a)."""
    title, content = title.strip(), content.strip()
    if related_entity_id is not None:
        # So cả tiêu đề và nội dung: một ticket có nhiều lần phản hồi, và ID của các bảng khác nhau có thể trùng số.
        dup = notification_dao.find_duplicate_event_notification(
            conn, ntype, target_group, related_entity_id, title, content,
        )
        if dup:
            return int(dup["id"])
    return notification_dao.insert_notification(
        conn,
        title=title,
        content=content,
        ntype=ntype,
        target_group=target_group,
        related_entity_id=related_entity_id,
        publisher_id=publisher_id,
        effective_from=None,
        effective_to=None,
        status="PUBLISHED",
        created_at=local_now_iso(),
    )


def list_notifications(
    actor: dict[str, Any] | None,
    ntype: str | None = None,
    status: str | None = None,
    keyword: str | None = None,
    scope: str = "inbox",
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    user = require_active_user(actor)
    where = ["1=1"]
    params: list[Any] = []

    is_admin_manage = (user["role"] == ROLE_ADMIN and scope == "manage")
    if not is_admin_manage:
        # UC018: Chỉ hiển thị thông báo PUBLISHED còn trong khoảng hiệu lực thuộc đối tượng nhận của người dùng
        today_iso = date.today().isoformat()
        where.append("n.status = 'PUBLISHED'")
        where.append("__EFF_FROM_FILTER__")
        where.append("__EFF_TO_FILTER__")
        params.extend([today_iso, today_iso])

        allowed_targets = ["ALL", user["role"], f"USER:{user['id']}"]
        if user.get("household_id"):
            allowed_targets.append(f"HOUSEHOLD:{user['household_id']}")
        placeholders = ",".join("?" for _ in allowed_targets)
        where.append(f"n.target_group IN ({placeholders})")
        params.extend(allowed_targets)
    elif status and status.strip():
        where.append("n.status = ?")
        params.append(status.strip().upper())

    if ntype and ntype.strip():
        if ntype.strip().upper() == "NOI_QUY":
            where.append("n.type = 'NOI_QUY'")
        elif ntype.strip().upper() == "OTHER":
            where.append("n.type != 'NOI_QUY'")
        else:
            where.append("n.type = ?")
            params.append(ntype.strip().upper())

    if keyword and keyword.strip():
        kw = f"%{keyword.strip()}%"
        where.append("(n.title LIKE ? OR n.content LIKE ?)")
        params.extend([kw, kw])

    offset = max(0, (page - 1) * page_size)

    with db_session() as conn:
        is_mysql = isinstance(conn, MySQLConnectionAdapter)
        eff_from_sql = (
            "(n.effective_from IS NULL OR n.effective_from <= ?)"
            if is_mysql
            else "(n.effective_from IS NULL OR n.effective_from = '' OR n.effective_from <= ?)"
        )
        eff_to_sql = (
            "(n.effective_to IS NULL OR n.effective_to >= ?)"
            if is_mysql
            else "(n.effective_to IS NULL OR n.effective_to = '' OR n.effective_to >= ?)"
        )
        resolved_where = [
            eff_from_sql if part == "__EFF_FROM_FILTER__" else (eff_to_sql if part == "__EFF_TO_FILTER__" else part)
            for part in where
        ]
        where_sql = " AND ".join(resolved_where)
        total, items = notification_dao.list_notifications_paginated(conn, where_sql, params, page_size, offset)

    return {
        "items": items,
        "total": int(total),
        "page": page,
        "page_size": page_size,
    }


def create_notification(actor: dict[str, Any] | None, data: dict[str, Any]) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    title = (data.get("title") or "").strip()
    content = (data.get("content") or "").strip()
    ntype = (data.get("type") or "THONG_BAO").strip().upper()
    target_group = _validate_target_group(data.get("target_group") or "ALL")
    status = (data.get("status") or "PUBLISHED").strip().upper()
    eff_from, eff_to = _validate_effective_range(data.get("effective_from"), data.get("effective_to"))

    if not title:
        raise ValidationError("Tiêu đề thông báo/nội quy không được để trống.", field="title")
    if not content:
        raise ValidationError("Nội dung thông báo/nội quy không được để trống.", field="content")
    if ntype not in VALID_TYPES:
        raise ValidationError("Loại thông báo không hợp lệ.", field="type")
    if status not in ("DRAFT", "PUBLISHED"):
        raise ValidationError("Trạng thái khởi tạo chỉ chấp nhận Bản nháp (DRAFT) hoặc Phát hành (PUBLISHED).", field="status")

    with transaction() as conn:
        nid = notification_dao.insert_notification(
            conn,
            title=title,
            content=content,
            ntype=ntype,
            target_group=target_group,
            related_entity_id=None,
            publisher_id=int(admin["id"]),
            effective_from=eff_from,
            effective_to=eff_to,
            status=status,
            created_at=local_now_iso(),
        )
        log_action(conn, admin["id"], "NOTIFICATION_CREATE", f"notification:{nid}", f"{ntype}:{status}", is_alert=False)
        row = notification_dao.find_notification_by_id(conn, nid)
    return row  # type: ignore[return-value]


def update_notification(actor: dict[str, Any] | None, noti_id: int, data: dict[str, Any]) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    with db_session() as conn:
        existing = notification_dao.find_notification_by_id(conn, noti_id)
    if not existing:
        raise NotFoundError(f"Không tìm thấy thông báo #{noti_id}.")

    title = (data.get("title") if data.get("title") is not None else existing["title"]).strip()
    content = (data.get("content") if data.get("content") is not None else existing["content"]).strip()
    ntype = (data.get("type") or existing["type"]).strip().upper()
    target_group = _validate_target_group(data.get("target_group") or existing["target_group"])
    status = (data.get("status") or existing["status"]).strip().upper()
    raw_from = data.get("effective_from") if "effective_from" in data else existing.get("effective_from")
    raw_to = data.get("effective_to") if "effective_to" in data else existing.get("effective_to")
    eff_from, eff_to = _validate_effective_range(raw_from, raw_to)

    if not title:
        raise ValidationError("Tiêu đề thông báo không được để trống.", field="title")
    if not content:
        raise ValidationError("Nội dung thông báo không được để trống.", field="content")
    if ntype not in VALID_TYPES:
        raise ValidationError("Loại thông báo không hợp lệ.", field="type")
    if status not in VALID_STATUSES:
        raise ValidationError("Trạng thái thông báo không hợp lệ.", field="status")

    with transaction() as conn:
        notification_dao.update_notification(
            conn, noti_id, title, content, ntype, target_group, eff_from, eff_to, status
        )
        log_action(conn, admin["id"], "NOTIFICATION_UPDATE", f"notification:{noti_id}", status, is_alert=False)
        row = notification_dao.find_notification_by_id(conn, noti_id)
    return row  # type: ignore[return-value]


def revoke_notification(actor: dict[str, Any] | None, noti_id: int) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    with db_session() as conn:
        existing = notification_dao.find_notification_by_id(conn, noti_id)
    if not existing:
        raise NotFoundError(f"Không tìm thấy thông báo #{noti_id}.")
    with transaction() as conn:
        notification_dao.revoke_notification(conn, noti_id)
        log_action(conn, admin["id"], "NOTIFICATION_REVOKE", f"notification:{noti_id}", "REVOKED", is_alert=False)
        row = notification_dao.find_notification_by_id(conn, noti_id)
    return row  # type: ignore[return-value]
