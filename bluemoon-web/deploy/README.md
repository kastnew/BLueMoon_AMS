# Hướng dẫn triển khai Staging Localhost (HTTPS + MySQL 8.x TLS) · `PL-21`

Tài liệu này mô tả cách dựng môi trường **staging cục bộ trên Windows 10+** (không thuê VPS ngoài) với **HTTPS tin cậy (`mkcert`)** và **MySQL 8.x bật TLS xác minh CA/hostname**.

---

## 1. Chuẩn bị chứng thư HTTPS cục bộ bằng `mkcert`

1. Cài `mkcert` trên Windows (qua `winget install FiloSottile.mkcert` hoặc tải binary từ GitHub Releases).
2. Cài Local CA vào Windows Trust Store:
   ```powershell
   mkcert -install
   ```
3. Tạo cặp chứng thư cho `localhost` và `127.0.0.1` vào `bluemoon-web/deploy/certs/` (thư mục này được `.gitignore` bỏ qua, không commit lên Git):
   ```powershell
   mkdir bluemoon-web\deploy\certs
   mkcert -cert-file bluemoon-web\deploy\certs\localhost.pem -key-file bluemoon-web\deploy\certs\localhost-key.pem localhost 127.0.0.1
   ```
   - Đường dẫn Local CA root của `mkcert` xem bằng lệnh `mkcert -CAROOT` (file `rootCA.pem`).

---

## 2. Cấu hình biến môi trường (`.env`)

1. Sao chép `bluemoon-web/.env.example` thành `bluemoon-web/.env` (không commit `.env` lên Git):
   ```powershell
   Copy-Item bluemoon-web\.env.example bluemoon-web\.env
   ```
2. Cập nhật các giá trị bí mật riêng trong `.env`:
   - `BLUEMOON_SECRET_KEY`: chuỗi ngẫu nhiên riêng biệt.
   - `BLUEMOON_MYSQL_PASSWORD` và `BLUEMOON_MYSQL_USER`: tài khoản MySQL chỉ có quyền trên schema `bluemoon_ams` (không dùng `root` cho ứng dụng).
   - `BLUEMOON_MYSQL_SSL_CA`: trỏ tới tệp CA của MySQL Server (bắt buộc ở hồ sơ `staging` / `production`).

---

## 3. Khởi chạy

### Cách A: Chạy trực tiếp trên Windows (Python `.venv` + MySQL 8.x local)
1. Đảm bảo MySQL 8.x trên máy đang bật TLS (`require_secure_transport=ON`) và đã tạo database `bluemoon_ams` + user riêng.
2. Chạy Web App từ thư mục `bluemoon-web`:
   ```powershell
   .\.venv\Scripts\python.exe run.py
   ```
   - `run.py` tự nạp `.env`, kiểm tra chứng thư HTTPS và bật `https://127.0.0.1:8443`.

### Cách B: Chạy qua Docker Compose (`deploy/compose.yaml`)
```powershell
cd bluemoon-web
docker compose -f deploy/compose.yaml up -d
```
- MySQL chỉ bind `127.0.0.1:3306` và Web chỉ bind `127.0.0.1:8443`.

---

## 4. Xác minh sau triển khai (`TC-27`, `TC-28`)

1. Mở trình duyệt truy cập `https://localhost:8443` — ổ khóa HTTPS hợp lệ (không cảnh báo đỏ), cookie `bluemoon_session` có đủ `Secure`, `HttpOnly`, `SameSite=Lax`.
2. Chạy probe kiểm tra khả dụng với Local CA của `mkcert`:
   ```powershell
   .\.venv\Scripts\python.exe scripts\availability_probe.py --base-url https://localhost:8443 --ca-bundle "<CAROOT>\rootCA.pem" --count 3 --interval 2 --strict
   ```

---

## 5. Lịch sao lưu định kỳ một đầu mối & Theo dõi RPO (`PL-35`)

- **Cơ chế khóa một đầu mối:** `system_service.run_scheduled_backup_if_due(24)` sử dụng khóa luồng + tệp khóa nguyên tử (`data/backups/.scheduled_backup.lock`) để chỉ một tiến trình thực hiện sao lưu tới hạn tại mỗi thời điểm, tránh tạo trùng gói khi chạy nhiều worker.
- **Chạy qua Windows Task Scheduler / cron (khuyên dùng cho staging nhiều worker):**
  1. Đặt `BLUEMOON_DISABLE_SCHEDULER=1` trong `.env` để tắt vòng lặp nền bên trong từng worker Uvicorn.
  2. Tạo tác vụ chạy hằng ngày (hoặc mỗi 6 giờ):
     ```powershell
     .\.venv\Scripts\python.exe -c "from app.services.system_service import run_scheduled_backup_if_due; print(run_scheduled_backup_if_due(24))"
     ```
- **Giám sát lỗi & RPO:** Mọi lỗi sao lưu tự động đều ghi log theo giờ **UTC** (`bluemoon.backup` / `bluemoon.scheduler`) và tạo cảnh báo `DB_BACKUP_FAIL` (`is_alert=1`) trong `audit_logs`. Kiểm tra nhanh RPO hiện tại bằng:
  ```powershell
  .\.venv\Scripts\python.exe -c "from app.services.system_service import get_backup_rpo_status; print(get_backup_rpo_status(24))"
  ```
