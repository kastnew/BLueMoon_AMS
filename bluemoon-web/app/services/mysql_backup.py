"""Tạo và xác minh gói sao lưu MySQL cùng chứng từ đã ghi nhận."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tempfile
import zipfile
import zlib
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import BinaryIO

from app.core.config import get_mysql_client_command, get_mysql_config, get_mysqldump_command, get_upload_dir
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


@contextmanager
def _client_options(workdir: Path, config: dict[str, object]):
    options = workdir / "mysql-client.cnf"
    fd = os.open(options, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(f"[client]\npassword={_option_value(str(config['password']))}\n")

    ssl_mode = "DISABLED"
    if config["ssl_enabled"]:
        if config["ssl_verify"]:
            ssl_mode = "VERIFY_IDENTITY" if config["ssl_check_hostname"] else "VERIFY_CA"
        else:
            ssl_mode = "REQUIRED"
    arguments = [
        f"--defaults-file={options}", "--no-login-paths", "--protocol=TCP",
        f"--host={config['host']}", f"--port={config['port']}", f"--user={config['user']}",
        f"--ssl-mode={ssl_mode}", "--default-character-set=utf8mb4",
    ]
    if config["ssl_enabled"] and config["ssl_ca"]:
        arguments.append(f"--ssl-ca={config['ssl_ca']}")
    try:
        yield arguments
    finally:
        options.unlink(missing_ok=True)


def _dump_mysql(output: Path) -> None:
    config = get_mysql_config()
    try:
        with _client_options(output.parent, config) as arguments, output.open("wb") as handle:
            command = [get_mysqldump_command(), *arguments, "--single-transaction", "--skip-lock-tables",
                       "--no-tablespaces", "--set-gtid-purged=OFF", "--hex-blob", "--", str(config["database"])]
            subprocess.run(command, stdout=handle, stderr=subprocess.DEVNULL, check=True, timeout=120)
    except (OSError, subprocess.SubprocessError) as exc:
        raise BackupPackageError("Không thể xuất bản sao MySQL.") from exc
    if output.stat().st_size == 0:
        raise BackupPackageError("Bản sao MySQL rỗng.")


def load_mysql_dump(source: Path, config: dict[str, object]) -> None:
    try:
        with _client_options(source.parent, config) as arguments, source.open("rb") as handle:
            command = [get_mysql_client_command(), *arguments, "--binary-mode", "--local-infile=0",
                       "--skip-reconnect", "--", str(config["database"])]
            subprocess.run(command, stdin=handle, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           check=True, timeout=120)
    except (OSError, subprocess.SubprocessError) as exc:
        raise BackupPackageError("Không thể nạp bản sao vào lược đồ phục hồi MySQL.") from exc


def _valid_attachment_name(name: str) -> bool:
    return bool(name) and name not in (".", "..") and not any(char in name for char in "/\\:\x00")


def _add_member(archive: zipfile.ZipFile, source: Path, name: str) -> str:
    with source.open("rb") as incoming, archive.open(name, "w", force_zip64=True) as outgoing:
        return _digest(incoming, outgoing)


def _checksum_path(path: Path) -> Path:
    return path.with_suffix(path.suffix + ".sha256")


def attachment_references(conn) -> set[str]:
    rows = conn.execute(
        "SELECT DISTINCT attachment_path FROM tickets WHERE attachment_path IS NOT NULL AND attachment_path <> ''",
    ).fetchall()
    return {row[0] for row in rows}


def _write_package(package: Path, backend: str, references: set[str], database: Path, captured_at: str) -> None:
    upload_dir = get_upload_dir()
    with zipfile.ZipFile(package, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        files = {}
        manifest = {"version": 1, "backend": backend, "captured_at_utc": captured_at, "sha256": files}
        if backend == "mysql":
            files[DATABASE_MEMBER] = _add_member(archive, database, DATABASE_MEMBER)
        else:
            with database.open("rb") as source:
                manifest["database_sha256"] = _digest(source)
        for name in sorted(references):
            attachment = upload_dir / name
            if not _valid_attachment_name(name) or attachment.is_symlink() or not attachment.is_file():
                raise BackupPackageError("Thiếu chứng từ hoặc tên chứng từ không hợp lệ.")
            member = ATTACHMENTS_PREFIX + name
            files[member] = _add_member(archive, attachment, member)
        archive.writestr(MANIFEST_MEMBER, json.dumps(manifest, ensure_ascii=False))


def _publish_package(package: Path, destination: Path) -> None:
    checksum = _checksum_path(package)
    with package.open("rb") as source:
        checksum.write_text(_digest(source) + "\n", encoding="ascii")
    try:
        package.replace(destination)
        checksum.replace(_checksum_path(destination))
    except OSError:
        destination.unlink(missing_ok=True)
        raise


def sqlite_attachment_package(database: Path) -> Path:
    return database.with_suffix(database.suffix + ".attachments.zip")


def create_sqlite_attachment_package(database: Path, references: set[str]) -> None:
    destination = sqlite_attachment_package(database)
    with tempfile.TemporaryDirectory(prefix=".sqlite-backup-", dir=database.parent) as workdir:
        package = Path(workdir) / "bundle.zip"
        _write_package(package, "sqlite", references, database, datetime.now(timezone.utc).isoformat())
        _publish_package(package, destination)


def create_mysql_package(destination: Path) -> None:
    """Chặn thay đổi phiếu từ lúc đọc danh sách chứng từ tới khi đóng gói xong."""
    with tempfile.TemporaryDirectory(prefix=".mysql-backup-", dir=destination.parent) as workdir:
        staging = Path(workdir)
        dump = staging / DATABASE_MEMBER
        package = staging / "bundle.zip"
        with db_session() as conn:
            conn.execute("SET SESSION lock_wait_timeout = 20")
            # Khóa giữ đến lúc phiên này đóng. mysqldump đọc từ phiên riêng dùng snapshot InnoDB.
            conn.execute("LOCK TABLES tickets READ")
            references = attachment_references(conn)
            captured_at = datetime.now(timezone.utc).isoformat()
            _dump_mysql(dump)
            _write_package(package, "mysql", references, dump, captured_at)
        _publish_package(package, destination)


def read_verified_package(
    path: Path, backend: str, *, staging: Path | None = None, database_sha256: str | None = None,
) -> set[str]:
    attachments = set()
    try:
        with path.open("rb") as source:
            if _digest(source) != _checksum_path(path).read_text(encoding="ascii").strip():
                raise ValueError("Checksum gói không khớp.")
            source.seek(0)
            with zipfile.ZipFile(source) as archive:
                manifest = json.loads(archive.read(MANIFEST_MEMBER))
                if not isinstance(manifest, dict) or manifest.get("version") != 1 or manifest.get("backend") != backend:
                    raise ValueError("Manifest không đúng định dạng.")
                captured_at = manifest.get("captured_at_utc")
                if not isinstance(captured_at, str) or datetime.fromisoformat(captured_at).tzinfo != timezone.utc:
                    raise ValueError("Thiếu mốc dữ liệu hợp lệ.")
                entries = manifest.get("sha256")
                if not isinstance(entries, dict) or MANIFEST_MEMBER in entries:
                    raise ValueError("Danh sách tệp trong manifest không hợp lệ.")
                if backend == "mysql" and (DATABASE_MEMBER not in entries or not archive.getinfo(DATABASE_MEMBER).file_size):
                    raise ValueError("Thiếu bản dump MySQL.")
                if backend == "sqlite" and (DATABASE_MEMBER in entries or manifest.get("database_sha256") != database_sha256):
                    raise ValueError("Chứng từ SQLite không khớp với CSDL đã chọn.")
                members = archive.namelist()
                if len(members) != len(entries) + 1 or set(members) != {MANIFEST_MEMBER, *entries}:
                    raise ValueError("Gói thiếu hoặc có thừa thành phần.")
                for name, expected in entries.items():
                    target = DATABASE_MEMBER
                    if name != DATABASE_MEMBER:
                        filename = name[len(ATTACHMENTS_PREFIX):]
                        if not name.startswith(ATTACHMENTS_PREFIX) or not _valid_attachment_name(filename):
                            raise ValueError("Tên chứng từ không hợp lệ.")
                        attachments.add(filename)
                        target = name
                    with archive.open(name) as member:
                        if staging is None:
                            actual = _digest(member)
                        else:
                            destination = staging / target
                            destination.parent.mkdir(parents=True, exist_ok=True)
                            with destination.open("xb") as local:
                                actual = _digest(member, local)
                        if actual != expected:
                            raise ValueError("Checksum thành phần không khớp.")
    except (OSError, ValueError, KeyError, RuntimeError, zipfile.BadZipFile, zlib.error) as exc:
        raise BackupPackageError("Gói sao lưu thiếu dữ liệu hoặc sai mã kiểm tra.") from exc
    return attachments


def verify_mysql_package(path: Path) -> bool:
    try:
        read_verified_package(path, "mysql")
        return True
    except BackupPackageError:
        return False
