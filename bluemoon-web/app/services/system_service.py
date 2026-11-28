"""Tầng Service xử lý Nhật ký hoạt động, Cảnh báo & Sao lưu/Phục hồi (UC019 - UC020)."""

from __future__ import annotations

import hashlib
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from app.core.config import ROLE_ADMIN, get_backup_dir, get_db_path
from app.core.formatting import local_now_iso
from app.core.security import ForbiddenError, NotFoundError, ValidationError, require_role
from app.db.database import db_session, get_connection, transaction


def log_action(
    conn: sqlite3.Connection,
    user_id: int | None,
    action: str,
    target: str,
    result: str,
    is_alert: bool = False,
) -> int:
    """Ghi nhật ký kiểm vết trong giao dịch hiện hành (UC019 1a)."""
    cur = conn.execute(
        """
        INSERT INTO audit_logs (user_id, action, target, result, is_alert, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (user_id, action[:50], target[:120], result[:255], 1 if is_alert else 0, local_now_iso()),
    )
    return int(cur.lastrowid)


def log_action_safe(
    user_id: int | None,
    action: str,
    target: str,
    result: str,
    is_alert: bool = False,
) -> None:
    """Ghi nhật ký độc lập cho các sự kiện bảo mật (đăng nhập sai, từ chối truy cập)."""
    try:
        with transaction() as conn:
            log_action(conn, user_id, action, target, result, is_alert=is_alert)
    except Exception:
        pass


def list_audit_logs(
    actor: dict[str, Any] | None,
    keyword: str | None = None,
    action: str | None = None,
    is_alert: str | None = None,
    from_date: str | None = None,
    to_date: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    if not actor or actor.get("role") != ROLE_ADMIN:
        if actor:
            log_action_safe(actor.get("id"), "ACCESS_DENIED", "audit_logs", f"ROLE:{actor.get('role')}", is_alert=True)
        require_role(actor, ROLE_ADMIN)

    where = ["1=1"]
    params: list[Any] = []
    if keyword and keyword.strip():
        kw = f"%{keyword.strip()}%"
        where.append("(a.action LIKE ? OR a.target LIKE ? OR a.result LIKE ? OR COALESCE(u.username, '') LIKE ? OR COALESCE(u.full_name, '') LIKE ?)")
        params.extend([kw, kw, kw, kw, kw])
    if action and action.strip():
        where.append("a.action = ?")
        params.append(action.strip())
    if is_alert in ("1", "true", "TRUE"):
        where.append("a.is_alert = 1")
    elif is_alert in ("0", "false", "FALSE"):
        where.append("a.is_alert = 0")
    if from_date and from_date.strip():
        where.append("substr(a.created_at, 1, 10) >= ?")
        params.append(from_date.strip()[:10])
    if to_date and to_date.strip():
        where.append("substr(a.created_at, 1, 10) <= ?")
        params.append(to_date.strip()[:10])

    where_sql = " AND ".join(where)
    offset = max(0, (page - 1) * page_size)

    with db_session() as conn:
        total = conn.execute(
            f"SELECT COUNT(*) FROM audit_logs a LEFT JOIN users u ON u.id = a.user_id WHERE {where_sql}",
            params,
        ).fetchone()[0]
        alert_count = conn.execute(
            "SELECT COUNT(*) FROM audit_logs WHERE is_alert = 1"
        ).fetchone()[0]
        rows = conn.execute(
            f"""
            SELECT a.id, a.user_id, u.username, u.full_name, a.action, a.target, a.result, a.is_alert, a.created_at
            FROM audit_logs a
            LEFT JOIN users u ON u.id = a.user_id
            WHERE {where_sql}
            ORDER BY a.id DESC
            LIMIT ? OFFSET ?
            """,
            [*params, page_size, offset],
        ).fetchall()
        actions_list = [
            r[0] for r in conn.execute("SELECT DISTINCT action FROM audit_logs ORDER BY action").fetchall()
        ]
    return {
        "items": [dict(r) for r in rows],
        "total": int(total),
        "alert_count": int(alert_count),
        "actions": actions_list,
        "page": page,
        "page_size": page_size,
    }


def acknowledge_alert(actor: dict[str, Any] | None, log_id: int, note: str | None) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    if not note or not note.strip():
        raise ValidationError("Vui lòng nhập ghi chú xử lý cảnh báo.", field="note")
    with db_session() as conn:
        target = conn.execute("SELECT id, action, is_alert FROM audit_logs WHERE id = ?", (log_id,)).fetchone()
        if not target:
            raise NotFoundError(f"Không tìm thấy bản ghi nhật ký #{log_id}.")
    # UC019 4a: Không sửa/xóa bản ghi log gốc; ghi thêm bản ghi xác nhận xử lý mới
    with transaction() as conn:
        new_id = log_action(
            conn,
            admin["id"],
            "ALERT_HANDLED",
            f"audit:{log_id}",
            note.strip(),
            is_alert=False,
        )
        row = conn.execute(
            """
            SELECT a.*, u.username, u.full_name
            FROM audit_logs a LEFT JOIN users u ON u.id = a.user_id
            WHERE a.id = ?
            """,
            (new_id,),
        ).fetchone()
    return dict(row)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _check_sqlite_integrity(path: Path) -> bool:
    if not path.exists() or path.stat().st_size == 0:
        return False
    try:
        c = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True, timeout=5.0)
        try:
            res = c.execute("PRAGMA integrity_check;").fetchone()
            tables = c.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='users'"
            ).fetchone()[0]
            return bool(res and res[0] == "ok" and tables == 1)
        finally:
            c.close()
    except Exception:
        return False


def list_backups(actor: dict[str, Any] | None) -> list[dict[str, Any]]:
    require_role(actor, ROLE_ADMIN)
    backup_dir = get_backup_dir()
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT b.*, u.username AS created_by_username, u.full_name AS created_by_name
            FROM backups b
            LEFT JOIN users u ON u.id = b.created_by
            ORDER BY b.id DESC
            """
        ).fetchall()
    result = []
    for r in rows:
        item = dict(r)
        fp = backup_dir / item["file_name"]
        item["exists_on_disk"] = fp.exists()
        item["size_bytes"] = fp.stat().st_size if fp.exists() else 0
        result.append(item)
    return result


def create_backup(actor: dict[str, Any] | None, backup_type: str = "MANUAL") -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    btype = backup_type.strip().upper() if backup_type else "MANUAL"
    if btype not in ("MANUAL", "AUTO"):
        btype = "MANUAL"

    backup_dir = get_backup_dir()
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    file_name = f"bluemoon_backup_{ts}.db"
    dest_path = backup_dir / file_name
    counter = 1
    while dest_path.exists():
        file_name = f"bluemoon_backup_{ts}_{counter}.db"
        dest_path = backup_dir / file_name
        counter += 1

    src_conn = get_connection()
    dst_conn = sqlite3.connect(str(dest_path))
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()

    ok = _check_sqlite_integrity(dest_path)
    status = "VERIFIED" if ok else "CORRUPTED"
    if ok:
        (backup_dir / f"{file_name}.sha256").write_text(_sha256_file(dest_path), encoding="utf-8")

    with transaction() as conn:
        cur = conn.execute(
            "INSERT INTO backups (file_name, type, status, created_by, created_at) VALUES (?, ?, ?, ?, ?)",
            (file_name, btype, status, admin["id"], local_now_iso()),
        )
        bid = cur.lastrowid
        log_action(conn, admin["id"], "DB_BACKUP", f"backup:{file_name}", status, is_alert=(not ok))
        row = conn.execute(
            """
            SELECT b.*, u.username AS created_by_username, u.full_name AS created_by_name
            FROM backups b LEFT JOIN users u ON u.id = b.created_by WHERE b.id = ?
            """,
            (bid,),
        ).fetchone()
    item = dict(row)
    item["exists_on_disk"] = dest_path.exists()
    item["size_bytes"] = dest_path.stat().st_size if dest_path.exists() else 0
    return item


def verify_backup(actor: dict[str, Any] | None, backup_id: int) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    backup_dir = get_backup_dir()
    with db_session() as conn:
        row = conn.execute("SELECT * FROM backups WHERE id = ?", (backup_id,)).fetchone()
    if not row:
        raise NotFoundError(f"Không tìm thấy bản sao lưu #{backup_id}.")
    fp = backup_dir / row["file_name"]
    ok = _check_sqlite_integrity(fp)
    sha_file = backup_dir / f"{row['file_name']}.sha256"
    if ok and sha_file.exists():
        expected = sha_file.read_text(encoding="utf-8").strip()
        if expected and expected != _sha256_file(fp):
            ok = False

    new_status = "VERIFIED" if ok else "CORRUPTED"
    with transaction() as conn:
        conn.execute("UPDATE backups SET status = ? WHERE id = ?", (new_status, backup_id))
        log_action(conn, admin["id"], "BACKUP_VERIFY", f"backup:{row['file_name']}", new_status, is_alert=(not ok))
        updated = conn.execute(
            """
            SELECT b.*, u.username AS created_by_username, u.full_name AS created_by_name
            FROM backups b LEFT JOIN users u ON u.id = b.created_by WHERE b.id = ?
            """,
            (backup_id,),
        ).fetchone()
    item = dict(updated)
    item["exists_on_disk"] = fp.exists()
    item["size_bytes"] = fp.stat().st_size if fp.exists() else 0
    return item


def restore_backup(actor: dict[str, Any] | None, backup_id: int) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    backup_dir = get_backup_dir()
    with db_session() as conn:
        row = conn.execute("SELECT * FROM backups WHERE id = ?", (backup_id,)).fetchone()
    if not row:
        raise NotFoundError(f"Không tìm thấy bản sao lưu #{backup_id}.")

    src_path = backup_dir / row["file_name"]
    if not _check_sqlite_integrity(src_path):
        with transaction() as conn:
            conn.execute("UPDATE backups SET status = 'CORRUPTED' WHERE id = ?", (backup_id,))
            log_action(conn, admin["id"], "DB_RESTORE_FAIL", f"backup:{row['file_name']}", "CORRUPTED", is_alert=True)
        raise ValidationError("Bản sao lưu không tồn tại hoặc bị hỏng, từ chối phục hồi để đảm bảo an toàn dữ liệu.")

    # Tạo bản sao an toàn trước khi ghi đè phục hồi
    safety_name = f"pre_restore_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
    safety_path = backup_dir / safety_name
    live_path = get_db_path()
    live_conn = get_connection()
    safety_conn = sqlite3.connect(str(safety_path))
    try:
        live_conn.backup(safety_conn)
    finally:
        safety_conn.close()
        live_conn.close()

    # Thực hiện phục hồi bằng SQLite online backup API từ bản sao vào CSDL chính
    src_conn = sqlite3.connect(str(src_path))
    dst_conn = sqlite3.connect(str(live_path), timeout=15.0)
    try:
        src_conn.backup(dst_conn)
    finally:
        src_conn.close()
        dst_conn.close()

    if not _check_sqlite_integrity(live_path):
        # Khôi phục lại từ bản an toàn nếu lỗi kiểm tra sau restore
        shutil.copy2(safety_path, live_path)
        raise ValidationError("Kiểm tra toàn vẹn sau phục hồi thất bại; hệ thống đã giữ nguyên dữ liệu trước đó.")

    with transaction() as conn:
        log_action(conn, admin["id"], "DB_RESTORE", f"backup:{row['file_name']}", "RESTORED_AND_VERIFIED", is_alert=False)
    return {
        "restored_from": row["file_name"],
        "safety_snapshot": safety_name,
        "status": "RESTORED_AND_VERIFIED",
        "message": f"Đã phục hồi dữ liệu thành công từ bản sao lưu {row['file_name']} và xác minh toàn vẹn.",
    }


def get_backup_file_path(actor: dict[str, Any] | None, backup_id: int) -> Path:
    require_role(actor, ROLE_ADMIN)
    with db_session() as conn:
        row = conn.execute("SELECT file_name FROM backups WHERE id = ?", (backup_id,)).fetchone()
    if not row:
        raise NotFoundError(f"Không tìm thấy bản sao lưu #{backup_id}.")
    fp = get_backup_dir() / row["file_name"]
    if not fp.exists():
        raise NotFoundError("Tệp sao lưu không tồn tại trên đĩa.")
    return fp
