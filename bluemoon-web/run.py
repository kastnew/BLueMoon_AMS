"""Điểm khởi chạy Web Application Quản lý Chung cư BlueMoon (BlueMoon AMS v1.0)."""

import os
import sys
from pathlib import Path

# Đảm bảo in tiếng Việt không lỗi trên Windows console có codepage cũ (CP1252/CP437)
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

try:
    import uvicorn
    import starlette  # noqa: F401
    import itsdangerous  # noqa: F401
except ImportError as exc:
    print(f"[LỖI] Thiếu thư viện Python cần thiết ({exc}).", file=sys.stderr)
    print("Vui lòng cài đặt phụ thuộc bằng lệnh:", file=sys.stderr)
    print("  pip install -r requirements.txt", file=sys.stderr)
    print("Hoặc chạy trực tiếp script khởi động: start_windows.bat (Windows) / bash start_unix.sh (macOS/Linux).", file=sys.stderr)
    sys.exit(1)

from app.core.config import get_app_profile, get_https_config
from app.db.database import init_db
from app.main import app


def _load_dotenv(env_path: Path) -> None:
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


def main() -> None:
    _load_dotenv(BASE_DIR / ".env")
    profile = get_app_profile()
    https_cfg = get_https_config()
    certfile = https_cfg["certfile"]
    keyfile = https_cfg["keyfile"]
    behind_proxy = os.environ.get("BLUEMOON_BEHIND_TLS_PROXY", "").strip() in ("1", "true", "TRUE")

    if profile in ("staging", "production") and not (certfile and keyfile) and not behind_proxy:
        print(
            "[LỖI] Hồ sơ staging/production yêu cầu BLUEMOON_SSL_CERTFILE và BLUEMOON_SSL_KEYFILE (hoặc BLUEMOON_BEHIND_TLS_PROXY=1).",
            file=sys.stderr,
        )
        sys.exit(1)

    if (certfile and not keyfile) or (keyfile and not certfile):
        print("[LỖI] Cần khai báo đồng thời cả BLUEMOON_SSL_CERTFILE và BLUEMOON_SSL_KEYFILE.", file=sys.stderr)
        sys.exit(1)

    init_db(seed_data=True)
    host = os.environ.get("BLUEMOON_HOST", "127.0.0.1")
    port = int(os.environ.get("BLUEMOON_PORT", "8000"))
    scheme = "https" if (certfile and keyfile) else "http"
    print("=" * 72, flush=True)
    print("  HỆ THỐNG QUẢN LÝ THU PHÍ & NHÂN KHẨU CHUNG CƯ BLUEMOON (v1.0)", flush=True)
    print(f"  Hồ sơ vận hành   : {profile}", flush=True)
    print(f"  Địa chỉ truy cập : {scheme}://{host}:{port}", flush=True)
    print("  Tài khoản mẫu (Mật khẩu chung: BlueMoon@2026):", flush=True)
    print("    - Ban Quản trị (Admin) : admin_bqt", flush=True)
    print("    - Thủ quỹ / Kế toán    : thuquy", flush=True)
    print("    - Cư dân (Căn 1201)    : cudan1201", flush=True)
    print("    - Cư dân (Căn 1202)    : cudan1202", flush=True)
    print("=" * 72, flush=True)

    run_kwargs: dict[str, object] = {"host": host, "port": port, "log_level": "info"}
    if certfile and keyfile:
        run_kwargs["ssl_certfile"] = certfile
        run_kwargs["ssl_keyfile"] = keyfile
    uvicorn.run(app, **run_kwargs)  # type: ignore[arg-type]


if __name__ == "__main__":
    main()
