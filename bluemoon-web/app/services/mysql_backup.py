"""Tạo và xác minh gói sao lưu MySQL cùng chứng từ đã ghi nhận."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tempfile
import zipfile
import zlib
from datetime import datetime, timezone
from pathlib import Path
from typing import BinaryIO

from app.core.config import get_mysql_config, get_mysqldump_command, get_upload_dir
from app.db.database import db_session

DATABASE_MEMBER = "database.sql"
MANIFEST_MEMBER = "manifest.json"
ATTACHMENTS_PREFIX = "attachments/"


class BackupPackageError(RuntimeError):
    """Không thể tạo gói sao lưu đầy đủ."""


def _digest(source: BinaryIO, destination: BinaryIO | None = None) -> str:
    digest = hashlib.sha256()
    for chunk in iter(lambda: source.read(1024 * 1024), b""):
        digest.update(chunk)
        if destination is not None:
            destination.write(chunk)
    return digest.hexdigest()


def _option_value(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\r", "\\r")
    return '"' + escaped + '"'


def _dump_mysql(output: Path) -> None:
    config = get_mysql_config()
    options = output.with_name("mysql-client.cnf")
    fd = os.open(options, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(f"[client]\npassword={_option_value(str(config['password']))}\n")

    ssl_mode = "DISABLED"
    if config["ssl_enabled"]:
        ssl_mode = "VERIFY_IDENTITY" if config["ssl_ca"] else "REQUIRED"
    command = [
        get_mysqldump_command(), f"--defaults-file={options}", "--no-login-paths", "--protocol=TCP",
        f"--host={config['host']}", f"--port={config['port']}", f"--user={config['user']}",
        f"--ssl-mode={ssl_mode}", "--single-transaction", "--skip-lock-tables", "--no-tablespaces",
        "--set-gtid-purged=OFF", "--hex-blob", "--default-character-set=utf8mb4",
    ]
    if config["ssl_enabled"] and config["ssl_ca"]:
        command.append(f"--ssl-ca={config['ssl_ca']}")
    command.extend(("--", str(config["database"])))
    try:
        with output.open("wb") as handle:
            subprocess.run(command, stdout=handle, stderr=subprocess.DEVNULL, check=True, timeout=120)
    except (OSError, subprocess.SubprocessError) as exc:
        raise BackupPackageError("Không thể xuất bản sao MySQL.") from exc
    finally:
        options.unlink(missing_ok=True)
    if output.stat().st_size == 0:
        raise BackupPackageError("Bản sao MySQL rỗng.")


def _valid_attachment_name(name: str) -> bool:
    return bool(name) and name not in (".", "..") and not any(char in name for char in "/\\:\x00")


def _add_member(archive: zipfile.ZipFile, source: Path, name: str) -> str:
    with source.open("rb") as incoming, archive.open(name, "w", force_zip64=True) as outgoing:
        return _digest(incoming, outgoing)


def _checksum_path(path: Path) -> Path:
    return path.with_suffix(path.suffix + ".sha256")


def create_mysql_package(destination: Path) -> None:
    """Chặn thay đổi phiếu từ lúc đọc danh sách chứng từ tới khi đóng gói xong."""
    with tempfile.TemporaryDirectory(prefix=".mysql-backup-", dir=destination.parent) as workdir:
        staging = Path(workdir)
        dump = staging / DATABASE_MEMBER
        package = staging / destination.name
        upload_dir = get_upload_dir()
        with db_session() as conn:
            conn.execute("SET SESSION lock_wait_timeout = 20")
            # Khóa giữ đến lúc phiên này đóng. mysqldump đọc từ phiên riêng dùng snapshot InnoDB.
            conn.execute("LOCK TABLES tickets READ")
            references = conn.execute(
                "SELECT DISTINCT attachment_path FROM tickets WHERE attachment_path IS NOT NULL AND attachment_path <> '' ORDER BY attachment_path",
            ).fetchall()
            captured_at = datetime.now(timezone.utc).isoformat()
            _dump_mysql(dump)
            with zipfile.ZipFile(package, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                files = {DATABASE_MEMBER: _add_member(archive, dump, DATABASE_MEMBER)}
                for row in references:
                    name = row["attachment_path"]
                    attachment = upload_dir / name
                    if not _valid_attachment_name(name) or attachment.is_symlink() or not attachment.is_file():
                        raise BackupPackageError("Thiếu chứng từ hoặc tên chứng từ không hợp lệ.")
                    member = ATTACHMENTS_PREFIX + name
                    files[member] = _add_member(archive, attachment, member)
                archive.writestr(MANIFEST_MEMBER, json.dumps({
                    "version": 1, "backend": "mysql", "captured_at_utc": captured_at, "sha256": files,
                }, ensure_ascii=False))

        checksum = _checksum_path(package)
        with package.open("rb") as source:
            checksum.write_text(_digest(source) + "\n", encoding="ascii")
        try:
            package.replace(destination)
            checksum.replace(_checksum_path(destination))
        except OSError:
            destination.unlink(missing_ok=True)
            raise


def verify_mysql_package(path: Path) -> bool:
    try:
        with path.open("rb") as source:
            if _digest(source) != _checksum_path(path).read_text(encoding="ascii").strip():
                return False
            source.seek(0)
            with zipfile.ZipFile(source) as archive:
                manifest = json.loads(archive.read(MANIFEST_MEMBER))
                if not isinstance(manifest, dict) or manifest.get("version") != 1 or manifest.get("backend") != "mysql":
                    return False
                captured_at = manifest.get("captured_at_utc")
                if not isinstance(captured_at, str) or datetime.fromisoformat(captured_at).tzinfo != timezone.utc:
                    return False
                entries = manifest.get("sha256")
                if not isinstance(entries, dict) or DATABASE_MEMBER not in entries or MANIFEST_MEMBER in entries:
                    return False
                members = archive.namelist()
                if len(members) != len(entries) + 1 or set(members) != {MANIFEST_MEMBER, *entries}:
                    return False
                if not archive.getinfo(DATABASE_MEMBER).file_size:
                    return False
                for name, expected in entries.items():
                    if name != DATABASE_MEMBER and (
                        not name.startswith(ATTACHMENTS_PREFIX) or not _valid_attachment_name(name[len(ATTACHMENTS_PREFIX):])
                    ):
                        return False
                    with archive.open(name) as member:
                        if _digest(member) != expected:
                            return False
        return True
    except (OSError, ValueError, KeyError, RuntimeError, zipfile.BadZipFile, zlib.error):
        return False
