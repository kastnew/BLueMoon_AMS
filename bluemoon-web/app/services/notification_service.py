"""Tầng Service xử lý Thông báo điện tử & Nội quy chung cư (UC017 - UC018)."""

from __future__ import annotations

import sqlite3
from typing import Any

from app.core.config import ROLE_ADMIN, ROLE_RESIDENT, ROLE_TREASURER
from app.core.formatting import local_now_iso
from app.core.security import NotFoundError, ValidationError, require_active_user, require_role
from app.db.database import db_session, transaction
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


def publish_event_notification(
    conn: sqlite3.Connection,
    title: str,
    content: str,
    ntype: str,
    target_group: str,
    related_entity_id: int | None = None,
    publisher_id: int | None = None,
) -> int | None:
    """Phát hành thông báo tự động theo sự kiện nghiệp vụ, chống trùng lặp (UC017 4a)."""
    if related_entity_id is not None:
        dup = conn.execute(
            """
            SELECT id FROM notifications
            WHERE type = ? AND target_group = ? AND related_entity_id = ? AND status = 'PUBLISHED'
            """,
            (ntype, target_group, related_entity_id),
        ).fetchone()
        if dup:
            return int(dup["id"])
    cur = conn.execute(
        """
        INSERT INTO notifications (title, content, type, target_group, related_entity_id, publisher_id, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, 'PUBLISHED', ?)
        """,
        (title.strip(), content.strip(), ntype, target_group, related_entity_id, publisher_id, local_now_iso()),
    )
    return int(cur.lastrowid)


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
        # UC018: Chỉ hiển thị thông báo PUBLISHED thuộc đối tượng nhận của người dùng
        where.append("n.status = 'PUBLISHED'")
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

    where_sql = " AND ".join(where)
    offset = max(0, (page - 1) * page_size)

    with db_session() as conn:
        total = conn.execute(f"SELECT COUNT(*) FROM notifications n WHERE {where_sql}", params).fetchone()[0]
        rows = conn.execute(
            f"""
            SELECT n.*, u.full_name AS publisher_name
            FROM notifications n
            LEFT JOIN users u ON u.id = n.publisher_id
            WHERE {where_sql}
            ORDER BY n.id DESC
            LIMIT ? OFFSET ?
            """,
            [*params, page_size, offset],
        ).fetchall()

    return {
        "items": [dict(r) for r in rows],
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

    if not title:
        raise ValidationError("Tiêu đề thông báo/nội quy không được để trống.", field="title")
    if not content:
        raise ValidationError("Nội dung thông báo/nội quy không được để trống.", field="content")
    if ntype not in VALID_TYPES:
        raise ValidationError("Loại thông báo không hợp lệ.", field="type")
    if status not in ("DRAFT", "PUBLISHED"):
        raise ValidationError("Trạng thái khởi tạo chỉ chấp nhận Bản nháp (DRAFT) hoặc Phát hành (PUBLISHED).", field="status")

    with transaction() as conn:
        cur = conn.execute(
            """
            INSERT INTO notifications (title, content, type, target_group, related_entity_id, publisher_id, status, created_at)
            VALUES (?, ?, ?, ?, NULL, ?, ?, ?)
            """,
            (title, content, ntype, target_group, admin["id"], status, local_now_iso()),
        )
        nid = cur.lastrowid
        log_action(conn, admin["id"], "NOTIFICATION_CREATE", f"notification:{nid}", f"{ntype}:{status}", is_alert=False)
        row = conn.execute(
            "SELECT n.*, u.full_name AS publisher_name FROM notifications n LEFT JOIN users u ON u.id = n.publisher_id WHERE n.id = ?",
            (nid,),
        ).fetchone()
    return dict(row)


def update_notification(actor: dict[str, Any] | None, noti_id: int, data: dict[str, Any]) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    with db_session() as conn:
        existing = conn.execute("SELECT * FROM notifications WHERE id = ?", (noti_id,)).fetchone()
    if not existing:
        raise NotFoundError(f"Không tìm thấy thông báo #{noti_id}.")

    title = (data.get("title") if data.get("title") is not None else existing["title"]).strip()
    content = (data.get("content") if data.get("content") is not None else existing["content"]).strip()
    ntype = (data.get("type") or existing["type"]).strip().upper()
    target_group = _validate_target_group(data.get("target_group") or existing["target_group"])
    status = (data.get("status") or existing["status"]).strip().upper()

    if not title:
        raise ValidationError("Tiêu đề thông báo không được để trống.", field="title")
    if not content:
        raise ValidationError("Nội dung thông báo không được để trống.", field="content")
    if ntype not in VALID_TYPES:
        raise ValidationError("Loại thông báo không hợp lệ.", field="type")
    if status not in VALID_STATUSES:
        raise ValidationError("Trạng thái thông báo không hợp lệ.", field="status")

    with transaction() as conn:
        conn.execute(
            """
            UPDATE notifications
            SET title = ?, content = ?, type = ?, target_group = ?, status = ?
            WHERE id = ?
            """,
            (title, content, ntype, target_group, status, noti_id),
        )
        log_action(conn, admin["id"], "NOTIFICATION_UPDATE", f"notification:{noti_id}", status, is_alert=False)
        row = conn.execute(
            "SELECT n.*, u.full_name AS publisher_name FROM notifications n LEFT JOIN users u ON u.id = n.publisher_id WHERE n.id = ?",
            (noti_id,),
        ).fetchone()
    return dict(row)


def revoke_notification(actor: dict[str, Any] | None, noti_id: int) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    with db_session() as conn:
        existing = conn.execute("SELECT * FROM notifications WHERE id = ?", (noti_id,)).fetchone()
    if not existing:
        raise NotFoundError(f"Không tìm thấy thông báo #{noti_id}.")
    with transaction() as conn:
        conn.execute("UPDATE notifications SET status = 'REVOKED' WHERE id = ?", (noti_id,))
        log_action(conn, admin["id"], "NOTIFICATION_REVOKE", f"notification:{noti_id}", "REVOKED", is_alert=False)
        row = conn.execute(
            "SELECT n.*, u.full_name AS publisher_name FROM notifications n LEFT JOIN users u ON u.id = n.publisher_id WHERE n.id = ?",
            (noti_id,),
        ).fetchone()
    return dict(row)
