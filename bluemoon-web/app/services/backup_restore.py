"""Phục hồi một cặp CSDL và chứng từ đã xác minh."""

from __future__ import annotations

import hashlib
import re
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from uuid import uuid4

from app.core.config import get_backup_dir, get_db_path, get_mysql_restore_settings, get_upload_dir
from app.core.security import ValidationError
from app.db.database import init_db, open_mysql_connection
from app.services.mysql_backup import (
    DATABASE_MEMBER, BackupPackageError, attachment_references, load_mysql_dump,
    read_verified_package, sqlite_attachment_package,
)


def _sqlite_copy(source: Path, destination: Path) -> None:
    with closing(sqlite3.connect(f"{source.resolve().as_uri()}?mode=ro", uri=True)) as original:
        with closing(sqlite3.connect(destination, timeout=15)) as target:
            original.backup(target)


def _separate_upload_directory(uploads: Path, *protected: Path) -> None:
    if any(path == uploads or path.is_relative_to(uploads) for path in protected):
        raise ValidationError("Kho chứng từ phục hồi phải tách khỏi CSDL và thư mục sao lưu.")


def restore_sqlite_pair(source: Path, database_sha256: str) -> dict:
    live = get_db_path()
    uploads = get_upload_dir()
    backups = get_backup_dir()
    _separate_upload_directory(uploads, live, backups)
    recovery_id = uuid4().hex
    saved_database = backups / f"pre_restore_{recovery_id}.db"
    saved_uploads = uploads.with_name(f"{uploads.name}.pre_restore_{recovery_id}")

    with tempfile.TemporaryDirectory(prefix=".restore-", dir=uploads.parent) as temp:
        workdir = Path(temp)
        staged_database = workdir / "restore.db"
        staged_uploads = workdir / "attachments"
        # Bản sao SQLite hiện có luôn tự chứa đầy đủ dữ liệu trang, không phụ thuộc WAL nguồn.
        with source.open("rb") as incoming, staged_database.open("xb") as outgoing:
            digest = hashlib.sha256()
            for block in iter(lambda: incoming.read(1024 * 1024), b""):
                outgoing.write(block)
                digest.update(block)
        if digest.hexdigest() != database_sha256:
            raise BackupPackageError("Bản sao SQLite đã thay đổi trong lúc chuẩn bị phục hồi.")
        with closing(sqlite3.connect(staged_database)) as conn:
            if conn.execute("PRAGMA integrity_check").fetchone() != ("ok",):
                raise BackupPackageError("Bản sao SQLite không qua kiểm tra toàn vẹn.")
        init_db(seed_data=False, db_path=staged_database)
        with closing(sqlite3.connect(staged_database)) as conn:
            references = attachment_references(conn)
        package = sqlite_attachment_package(source)
        files = read_verified_package(package, "sqlite", staging=workdir, database_sha256=database_sha256) if package.exists() else set()
        if files != references:
            raise BackupPackageError("Kho chứng từ SQLite không khớp các phiếu trong bản sao.")
        staged_uploads.mkdir(exist_ok=True)

        _sqlite_copy(live, saved_database)
        uploads.rename(saved_uploads)
        attachments_switched = False
        try:
            staged_uploads.rename(uploads)
            attachments_switched = True
            _sqlite_copy(staged_database, live)
        except Exception:
            if attachments_switched:
                uploads.rename(staged_uploads)
            saved_uploads.rename(uploads)
            _sqlite_copy(saved_database, live)
            raise

    return {"safety_snapshot": saved_database.name, "safety_attachments": saved_uploads.name}


def _mysql_objects(conn) -> list:
    return conn.execute(
        "SELECT TABLE_NAME, TABLE_TYPE FROM information_schema.tables WHERE table_schema = DATABASE()",
    ).fetchall()


def _clear_mysql_restore_schema(conn) -> None:
    # Chỉ được gọi khi chính lượt phục hồi này đã xác nhận đích trống và giữ khóa độc quyền.
    conn.execute("SET SESSION foreign_key_checks = 0")
    try:
        for name, table_type in _mysql_objects(conn):
            kind = "VIEW" if table_type == "VIEW" else "TABLE"
            quoted_name = "`" + name.replace("`", "``") + "`"
            conn.execute(f"DROP {kind} {quoted_name}")
    finally:
        conn.execute("SET SESSION foreign_key_checks = 1")


def restore_mysql_pair(source: Path) -> dict:
    try:
        config, uploads = get_mysql_restore_settings()
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc
    database = str(config["database"])
    if re.fullmatch(r"[A-Za-z0-9_]{1,64}", database) is None:
        raise ValidationError("Tên lược đồ phục hồi MySQL không hợp lệ.")
    live_uploads = get_upload_dir()
    backup_dir = get_backup_dir()
    _separate_upload_directory(uploads, live_uploads, backup_dir, get_db_path())
    _separate_upload_directory(live_uploads, uploads)
    if uploads.is_relative_to(backup_dir) or not uploads.parent.is_dir():
        raise ValidationError("Kho chứng từ đích cần nằm trong thư mục thử riêng đã được chuẩn bị.")

    with tempfile.TemporaryDirectory(prefix=".mysql-restore-", dir=uploads.parent) as temp:
        workdir = Path(temp)
        references = read_verified_package(source, "mysql", staging=workdir)
        staged_uploads = workdir / "attachments"
        staged_uploads.mkdir(exist_ok=True)
        with closing(open_mysql_connection(config)) as conn:
            lock_name = "bluemoon:restore:" + hashlib.sha256(database.lower().encode()).hexdigest()[:40]
            if conn.execute("SELECT GET_LOCK(?, 0)", (lock_name,)).fetchone()[0] != 1:
                raise ValidationError("Lược đồ đích đang được dùng để phục hồi.")
            if _mysql_objects(conn) or (uploads.exists() and (not uploads.is_dir() or any(uploads.iterdir()))):
                raise ValidationError("CSDL và kho chứng từ MySQL đích phải trống trước khi phục hồi.")
            had_empty_directory = uploads.is_dir()
            try:
                load_mysql_dump(workdir / DATABASE_MEMBER, config)
                table_names = {row[0] for row in _mysql_objects(conn)}
                if not {"users", "households", "tickets", "invoices", "payments"}.issubset(table_names):
                    raise BackupPackageError("Bản dump MySQL thiếu bảng nghiệp vụ.")
                if attachment_references(conn) != references:
                    raise BackupPackageError("Chứng từ MySQL không khớp phiếu trong CSDL đã phục hồi.")
                if had_empty_directory:
                    uploads.rmdir()
                staged_uploads.rename(uploads)
            except Exception:
                if had_empty_directory:
                    uploads.mkdir(exist_ok=True)
                _clear_mysql_restore_schema(conn)
                raise

    return {"target_database": database, "target_upload_dir": str(uploads)}
