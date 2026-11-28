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

from app.db.database import init_db
from app.main import app


def main() -> None:
    init_db(seed_data=True)
    host = os.environ.get("BLUEMOON_HOST", "127.0.0.1")
    port = int(os.environ.get("BLUEMOON_PORT", "8000"))
    print("=" * 72, flush=True)
    print("  HỆ THỐNG QUẢN LÝ THU PHÍ & NHÂN KHẨU CHUNG CƯ BLUEMOON (v1.0)", flush=True)
    print(f"  Địa chỉ truy cập : http://{host}:{port}", flush=True)
    print("  Tài khoản mẫu (Mật khẩu chung: BlueMoon@2026):", flush=True)
    print("    - Ban Quản trị (Admin) : admin_bqt", flush=True)
    print("    - Thủ quỹ / Kế toán    : thuquy", flush=True)
    print("    - Cư dân (Căn 1201)    : cudan1201", flush=True)
    print("    - Cư dân (Căn 1202)    : cudan1202", flush=True)
    print("=" * 72, flush=True)
    uvicorn.run(app, host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()
