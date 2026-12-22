"""Tầng Service xử lý Nhật ký hoạt động, Cảnh báo & Sao lưu/Phục hồi tự động (UC019 - UC020)."""

from __future__ import annotations

import hashlib
import logging
import os
import sqlite3
import threading
import time
from contextlib import closing
from uuid import uuid4
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from pymysql import MySQLError

from app.core.config import ROLE_ADMIN, get_backup_dir, get_db_backend
from app.core.formatting import local_now_iso
from app.core.security import NotFoundError, ValidationError, require_role
from app.dao import base_dao, system_dao
from app.db.database import db_session, get_connection, transaction
from app.services.backup_restore import restore_mysql_pair, restore_sqlite_pair
from app.services.mysql_backup import (
    BackupPackageError, attachment_references, create_mysql_package, create_sqlite_attachment_package,
    read_verified_package, sqlite_attachment_package, verify_mysql_package,
)


def log_action(
    conn: Any,
    user_id: int | None,
    action: str,
    target: str,
    result: str,
    is_alert: bool = False,
) -> int:
    """Ghi nhật ký kiểm vết trong giao dịch hiện hành (UC019 1a)."""
    return system_dao.insert_audit_log(
        conn, user_id, action, target, result, 1 if is_alert else 0, local_now_iso()
    )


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
        total, alert_count, rows, actions_list = system_dao.list_audit_logs_paginated(
            conn, where_sql, params, page_size, offset
        )
    return {
        "items": rows,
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
        target = base_dao.fetch_one(conn, "SELECT id, action, is_alert FROM audit_logs WHERE id = ?", (log_id,))
        if not target:
            raise NotFoundError(f"Không tìm thấy bản ghi nhật ký #{log_id}.")
    # UC019 4a: Không sửa/xóa bản ghi log gốc; ghi thêm bản ghi xác nhận xử lý mới
    with transaction() as conn:
        new_id = log_action(conn, admin["id"], "ALERT_HANDLED", f"audit:{log_id}", note.strip(), is_alert=False)
        row = base_dao.fetch_one(
            conn,
            "SELECT a.*, u.username, u.full_name FROM audit_logs a LEFT JOIN users u ON u.id = a.user_id WHERE a.id = ?",
            (new_id,),
        )
    return row  # type: ignore[return-value]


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
        rows = system_dao.list_all_backups(conn)
    result = []
    for item in rows:
        fp = backup_dir / item["file_name"]
        item["exists_on_disk"] = fp.exists()
        item["size_bytes"] = fp.stat().st_size if fp.exists() else 0
        result.append(item)
    return result


def _create_mysql_backup(backup_dir: Path, prefix: str, ts: str, btype: str, actor_id: int | None) -> dict[str, Any]:
    file_name = f"{prefix}_{ts}_{uuid4().hex}.mysql.zip"
    destination = backup_dir / file_name
    try:
        create_mysql_package(destination)
        status = "VERIFIED"
    except (BackupPackageError, OSError, MySQLError):
        status = "FAILED"
    with transaction() as conn:
        bid = system_dao.insert_backup(conn, file_name, btype, status, actor_id, local_now_iso())
        action = "DB_BACKUP" if status == "VERIFIED" else "DB_BACKUP_FAIL"
        log_action(conn, actor_id, action, f"backup:{file_name}", f"{btype}:{status}", is_alert=status == "FAILED")
        row = system_dao.find_backup_by_id(conn, bid)
    item = dict(row or {})
    item["exists_on_disk"] = destination.is_file()
    item["size_bytes"] = destination.stat().st_size if item["exists_on_disk"] else 0
    return item


def create_backup(
    actor: dict[str, Any] | None,
    backup_type: str = "MANUAL",
    system_triggered: bool = False,
) -> dict[str, Any]:
    """Tạo bản sao lưu nóng SQLite, kiểm tra toàn vẹn & ghi checksum SHA-256 (UC020)."""
    actor_id: int | None = None
    if not system_triggered:
        admin = require_role(actor, ROLE_ADMIN)
        actor_id = int(admin["id"])
    btype = backup_type.strip().upper() if backup_type else "MANUAL"
    if btype not in ("MANUAL", "AUTO"):
        btype = "MANUAL"

    backup_dir = get_backup_dir()
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    prefix = "bluemoon_auto" if btype == "AUTO" else "bluemoon_backup"
    if get_db_backend() == "mysql":
        return _create_mysql_backup(backup_dir, prefix, ts, btype, actor_id)

    file_name = f"{prefix}_{ts}_{uuid4().hex}.db"
    dest_path = backup_dir / file_name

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
        try:
            with closing(sqlite3.connect(dest_path)) as snapshot:
                references = attachment_references(snapshot)
            create_sqlite_attachment_package(dest_path, references)
            (backup_dir / f"{file_name}.sha256").write_text(_sha256_file(dest_path), encoding="utf-8")
        except (BackupPackageError, OSError, sqlite3.Error):
            status = "FAILED"

    with transaction() as conn:
        bid = system_dao.insert_backup(conn, file_name, btype, status, actor_id, local_now_iso())
        action = "DB_BACKUP_FAIL" if status == "FAILED" else "DB_BACKUP"
        log_action(conn, actor_id, action, f"backup:{file_name}", f"{btype}:{status}", is_alert=status != "VERIFIED")
        row = system_dao.find_backup_by_id(conn, bid)
    item = dict(row or {})
    item["exists_on_disk"] = dest_path.exists()
    item["size_bytes"] = dest_path.stat().st_size if dest_path.exists() else 0
    return item


logger = logging.getLogger("bluemoon.backup")
_SCHEDULE_THREAD_LOCK = threading.Lock()
_LOCK_STALE_SECONDS = 2 * 60 * 60


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _acquire_schedule_file_lock(lock_path: Path) -> bool:
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    if lock_path.exists():
        try:
            age = time.time() - lock_path.stat().st_mtime
            if age > _LOCK_STALE_SECONDS:
                lock_path.unlink(missing_ok=True)
        except OSError:
            pass
    try:
        fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        return False
    try:
        try:
            os.write(fd, f"{os.getpid()} {_utc_now_iso()}\n".encode("utf-8"))
        finally:
            os.close(fd)
    except OSError:
        _release_schedule_file_lock(lock_path)
        raise
    return True


def _release_schedule_file_lock(lock_path: Path) -> None:
    try:
        lock_path.unlink(missing_ok=True)
    except OSError:
        pass


def get_backup_rpo_status(max_age_hours: int = 24) -> dict[str, Any]:
    """Đo khoảng cách thời gian từ bản sao lưu VERIFIED gần nhất (RPO)."""
    with db_session() as conn:
        latest = system_dao.find_latest_verified_backup(conn)
    if not latest or not latest.get("created_at"):
        return {"last_verified_at": None, "age_hours": None, "rpo_ok": False, "max_age_hours": max_age_hours}
    try:
        last_dt = datetime.fromisoformat(str(latest["created_at"]).strip())
        fp = get_backup_dir() / latest["file_name"]
        if not fp.exists():
            return {"last_verified_at": latest["created_at"], "age_hours": None, "rpo_ok": False, "max_age_hours": max_age_hours}
        age_hours = round((datetime.now() - last_dt).total_seconds() / 3600.0, 3)
        return {
            "last_verified_at": latest["created_at"],
            "file_name": latest["file_name"],
            "age_hours": age_hours,
            "rpo_ok": age_hours <= max_age_hours,
            "max_age_hours": max_age_hours,
        }
    except ValueError:
        return {"last_verified_at": latest.get("created_at"), "age_hours": None, "rpo_ok": False, "max_age_hours": max_age_hours}


def run_scheduled_backup_if_due(max_age_hours: int = 24) -> dict[str, Any] | None:
    """Bộ lập lịch sao lưu tự động một đầu mối, ghi log UTC và cảnh báo lỗi (UC020, PL-35)."""
    if not _SCHEDULE_THREAD_LOCK.acquire(blocking=False):
        return None
    owned_lock_path: Path | None = None
    try:
        lock_path = get_backup_dir() / ".scheduled_backup.lock"
        if not _acquire_schedule_file_lock(lock_path):
            return None
        owned_lock_path = lock_path
        with db_session() as conn:
            latest = system_dao.find_latest_verified_backup(conn)
        if latest and latest.get("created_at"):
            try:
                last_dt = datetime.fromisoformat(str(latest["created_at"]).strip())
                fp = get_backup_dir() / latest["file_name"]
                if fp.exists() and (datetime.now() - last_dt) < timedelta(hours=max_age_hours):
                    return None
            except ValueError:
                pass
        result = create_backup(actor=None, backup_type="AUTO", system_triggered=True)
        if result.get("status") != "VERIFIED":
            logger.error(
                "[%s] Sao lưu tự động không đạt trạng thái VERIFIED: file=%s status=%s",
                _utc_now_iso(),
                result.get("file_name"),
                result.get("status"),
            )
        else:
            logger.info(
                "[%s] Sao lưu tự động thành công: file=%s",
                _utc_now_iso(),
                result.get("file_name"),
            )
        return result
    except Exception as exc:
        utc_ts = _utc_now_iso()
        logger.exception("[%s] Lỗi khi chạy sao lưu tự động: %s", utc_ts, exc)
        log_action_safe(None, "DB_BACKUP_FAIL", "backup:AUTO", f"[{utc_ts}] {str(exc)[:170]}", is_alert=True)
        return None
    finally:
        if owned_lock_path is not None:
            _release_schedule_file_lock(owned_lock_path)
        _SCHEDULE_THREAD_LOCK.release()


def _verified_sqlite_digest(database: Path) -> str:
    if not _check_sqlite_integrity(database):
        raise BackupPackageError("Bản sao SQLite không qua kiểm tra toàn vẹn.")
    actual = _sha256_file(database)
    sidecar = database.with_suffix(database.suffix + ".sha256")
    if sidecar.exists() and sidecar.read_text(encoding="utf-8").strip() != actual:
        raise BackupPackageError("Checksum bản sao SQLite không khớp.")
    return actual


def verify_backup(actor: dict[str, Any] | None, backup_id: int) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    backup_dir = get_backup_dir()
    with db_session() as conn:
        row = system_dao.find_backup_by_id(conn, backup_id)
    if not row:
        raise NotFoundError(f"Không tìm thấy bản sao lưu #{backup_id}.")
    if row["status"] == "FAILED":
        return {**row, "exists_on_disk": False, "size_bytes": 0}
    fp = backup_dir / row["file_name"]
    if fp.name.endswith(".mysql.zip"):
        ok = verify_mysql_package(fp)
    else:
        try:
            digest = _verified_sqlite_digest(fp)
            with closing(sqlite3.connect(f"{fp.resolve().as_uri()}?mode=ro", uri=True)) as snapshot:
                columns = {row[1] for row in snapshot.execute("PRAGMA table_info(tickets)")}
                references = attachment_references(snapshot) if "attachment_path" in columns else set()
            package = sqlite_attachment_package(fp)
            attachments = read_verified_package(package, "sqlite", database_sha256=digest) if package.exists() else set()
            ok = attachments == references
        except (BackupPackageError, OSError, ValueError, sqlite3.Error):
            ok = False

    new_status = "VERIFIED" if ok else "CORRUPTED"
    with transaction() as conn:
        system_dao.update_backup_status(conn, backup_id, new_status)
        log_action(conn, admin["id"], "BACKUP_VERIFY", f"backup:{row['file_name']}", new_status, is_alert=(not ok))
        updated = system_dao.find_backup_by_id(conn, backup_id)
    item = dict(updated or {})
    item["exists_on_disk"] = fp.exists()
    item["size_bytes"] = fp.stat().st_size if fp.exists() else 0
    return item


def restore_backup(actor: dict[str, Any] | None, backup_id: int) -> dict[str, Any]:
    admin = require_role(actor, ROLE_ADMIN)
    backup_dir = get_backup_dir()
    with db_session() as conn:
        row = system_dao.find_backup_by_id(conn, backup_id)
    if not row:
        raise NotFoundError(f"Không tìm thấy bản sao lưu #{backup_id}.")

    src_path = backup_dir / row["file_name"]
    mysql_package = src_path.name.endswith(".mysql.zip")
    if row["status"] == "FAILED" or mysql_package != (get_db_backend() == "mysql"):
        raise ValidationError("Bản sao lưu không phù hợp với môi trường phục hồi.")
    target = f"backup:{row['file_name']}"
    try:
        if mysql_package:
            result = restore_mysql_pair(src_path)
        else:
            result = restore_sqlite_pair(src_path, _verified_sqlite_digest(src_path))
    except (BackupPackageError, OSError, ValueError, sqlite3.Error, MySQLError, ValidationError) as exc:
        log_action_safe(admin["id"], "DB_RESTORE_FAIL", target, type(exc).__name__, is_alert=True)
        if isinstance(exc, ValidationError):
            raise
        if isinstance(exc, BackupPackageError):
            raise ValidationError(str(exc)) from exc
        raise ValidationError("Không thể phục hồi CSDL và chứng từ. Kiểm tra cấu hình và nhật ký.") from exc
    log_action_safe(admin["id"], "DB_RESTORE", target, "RESTORED_AND_VERIFIED")
    return {**result, "restored_from": row["file_name"], "status": "RESTORED_AND_VERIFIED",
            "message": "Đã phục hồi và xác minh CSDL cùng chứng từ."}


def get_backup_file_path(actor: dict[str, Any] | None, backup_id: int) -> Path:
    require_role(actor, ROLE_ADMIN)
    with db_session() as conn:
        row = system_dao.find_backup_by_id(conn, backup_id)
    if not row:
        raise NotFoundError(f"Không tìm thấy bản sao lưu #{backup_id}.")
    fp = get_backup_dir() / row["file_name"]
    if not fp.exists():
        raise NotFoundError("Tệp sao lưu không tồn tại trên đĩa.")
    if fp.name.endswith(".mysql.zip") and not verify_mysql_package(fp):
        raise ValidationError("Gói sao lưu MySQL thiếu dữ liệu hoặc sai mã kiểm tra.")
    return fp
