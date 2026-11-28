"""Cấu hình trung tâm cho ứng dụng BlueMoon AMS v1.0."""

import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
APP_DIR = BASE_DIR / "app"
STATIC_DIR = APP_DIR / "static"
SCHEMA_PATH = APP_DIR / "db" / "schema.sql"
DEFAULT_DATA_DIR = BASE_DIR / "data"

ROLE_ADMIN = "ADMIN_BQT"
ROLE_TREASURER = "THU_QUY"
ROLE_RESIDENT = "CU_DAN"

ROLE_LABELS = {
    ROLE_ADMIN: "Ban Quản trị",
    ROLE_TREASURER: "Thủ quỹ / Kế toán",
    ROLE_RESIDENT: "Cư dân / Chủ hộ",
}

MAX_FAILED_LOGIN = 5
SESSION_COOKIE_NAME = "bluemoon_session"
SESSION_MAX_AGE_SECONDS = 12 * 60 * 60  # 12 giờ


def get_data_dir() -> Path:
    custom_db = os.environ.get("BLUEMOON_DB_PATH")
    if custom_db:
        data_dir = Path(custom_db).resolve().parent
    else:
        data_dir = DEFAULT_DATA_DIR
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


def get_db_path() -> Path:
    custom_db = os.environ.get("BLUEMOON_DB_PATH")
    if custom_db:
        p = Path(custom_db).resolve()
        p.parent.mkdir(parents=True, exist_ok=True)
        return p
    DEFAULT_DATA_DIR.mkdir(parents=True, exist_ok=True)
    return DEFAULT_DATA_DIR / "bluemoon.db"


def get_backup_dir() -> Path:
    custom_backup = os.environ.get("BLUEMOON_BACKUP_DIR")
    if custom_backup:
        p = Path(custom_backup).resolve()
    else:
        p = get_data_dir() / "backups"
    p.mkdir(parents=True, exist_ok=True)
    return p


def get_secret_key() -> str:
    env_key = os.environ.get("BLUEMOON_SECRET_KEY")
    if env_key:
        return env_key
    key_file = get_data_dir() / ".secret_key"
    if key_file.exists():
        content = key_file.read_text(encoding="utf-8").strip()
        if content:
            return content
    generated = secrets.token_urlsafe(48)
    key_file.write_text(generated, encoding="utf-8")
    return generated
