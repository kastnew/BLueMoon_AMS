#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

if command -v python3 >/dev/null 2>&1; then
  PY_CMD="python3"
elif command -v python >/dev/null 2>&1; then
  PY_CMD="python"
else
  echo "[LỖI] Không tìm thấy Python 3.10+. Vui lòng cài đặt Python 3 trước khi chạy."
  exit 1
fi

if [ ! -x ".venv/bin/python" ]; then
  echo "[1/3] Đang tạo môi trường ảo Python (.venv)..."
  "$PY_CMD" -m venv .venv
fi

echo "[2/3] Đang kiểm tra và cài đặt thư viện phụ thuộc..."
.venv/bin/python -m pip install --disable-pip-version-check -q -r requirements.txt

echo "[3/3] Khởi động ứng dụng Web BlueMoon AMS..."
exec .venv/bin/python run.py
