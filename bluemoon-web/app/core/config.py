"""Cấu hình trung tâm cho ứng dụng BlueMoon AMS v1.0."""

import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
APP_DIR = BASE_DIR / "app"
STATIC_DIR = APP_DIR / "static"
SCHEMA_PATH = APP_DIR / "db" / "schema.sql"
SCHEMA_MYSQL_PATH = APP_DIR / "db" / "schema_mysql.sql"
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
MAX_ATTACHMENT_BYTES = 5 * 1024 * 1024  # 5 MB
ALLOWED_ATTACHMENT_EXTS = {".jpg", ".jpeg", ".png", ".pdf"}


def get_app_profile() -> str:
    """Trả về hồ sơ vận hành: 'dev' (mặc định), 'staging' hoặc 'production'."""
    return (os.environ.get("BLUEMOON_APP_PROFILE") or "dev").strip().lower()


def get_https_config() -> dict[str, str | None]:
    """Đọc đường dẫn chứng thư HTTPS (mkcert / CA nội bộ) cho máy chủ Web."""
    return {
        "certfile": os.environ.get("BLUEMOON_SSL_CERTFILE", "").strip() or None,
        "keyfile": os.environ.get("BLUEMOON_SSL_KEYFILE", "").strip() or None,
    }


def get_db_backend() -> str:
    """Trả về 'sqlite' (mặc định không cần cài đặt) hoặc 'mysql' (MySQL Server + TLS)."""
    return (os.environ.get("BLUEMOON_DB_BACKEND") or "sqlite").strip().lower()


def get_mysql_config() -> dict[str, object]:
    """Đọc cấu hình kết nối MySQL Server tập trung kèm TLS (NFR-005)."""
    profile = get_app_profile()
    ssl_ca = os.environ.get("BLUEMOON_MYSQL_SSL_CA", "").strip() or None
    ssl_enabled = os.environ.get("BLUEMOON_MYSQL_SSL", "1").strip() not in ("0", "false", "FALSE")
    verify_env = os.environ.get("BLUEMOON_MYSQL_SSL_VERIFY", "").strip().lower()
    if profile in ("staging", "production"):
        # Hồ sơ bàn giao bắt buộc xác minh chứng thư CA & hostname
        ssl_verify = True
    elif verify_env in ("0", "false"):
        ssl_verify = False
    elif verify_env in ("1", "true"):
        ssl_verify = True
    else:
        ssl_verify = bool(ssl_ca)

    return {
        "host": os.environ.get("BLUEMOON_MYSQL_HOST", "127.0.0.1"),
        "port": int(os.environ.get("BLUEMOON_MYSQL_PORT", "3306")),
        "user": os.environ.get("BLUEMOON_MYSQL_USER", "bluemoon"),
        "password": os.environ.get("BLUEMOON_MYSQL_PASSWORD", ""),
        "database": os.environ.get("BLUEMOON_MYSQL_DATABASE", "bluemoon_ams"),
        "ssl_ca": ssl_ca,
        "ssl_enabled": ssl_enabled,
        "ssl_verify": ssl_verify,
        "ssl_check_hostname": os.environ.get("BLUEMOON_MYSQL_SSL_CHECK_HOSTNAME", "1").strip()
        not in ("0", "false", "FALSE"),
    }


def get_mysqldump_command() -> str:
    return os.environ.get("BLUEMOON_MYSQLDUMP", "mysqldump").strip() or "mysqldump"


def get_mysql_restore_settings() -> tuple[dict[str, object], Path]:
    config = get_mysql_config()
    database = os.environ.get("BLUEMOON_MYSQL_RESTORE_DATABASE", "").strip()
    user = os.environ.get("BLUEMOON_MYSQL_RESTORE_USER", "").strip()
    upload_dir = os.environ.get("BLUEMOON_MYSQL_RESTORE_UPLOAD_DIR", "").strip()
    if not database or not user or not upload_dir:
        raise ValueError("Cần cấu hình lược đồ, tài khoản và kho chứng từ phục hồi MySQL riêng.")
    if database.casefold() == str(config["database"]).casefold() or user == config["user"]:
        raise ValueError("Lược đồ và tài khoản phục hồi phải khác cấu hình đang phục vụ.")
    config.update(database=database, user=user, password=os.environ.get("BLUEMOON_MYSQL_RESTORE_PASSWORD", ""))
    return config, Path(upload_dir).resolve()


def get_mysql_client_command() -> str:
    return os.environ.get("BLUEMOON_MYSQL_CLIENT", "mysql").strip() or "mysql"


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


def get_upload_dir() -> Path:
    custom_up = os.environ.get("BLUEMOON_UPLOAD_DIR")
    if custom_up:
        p = Path(custom_up).resolve()
    else:
        p = get_data_dir() / "uploads"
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
