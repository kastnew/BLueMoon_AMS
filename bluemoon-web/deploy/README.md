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

## 5. Lịch sao lưu định kỳ (`PL-35`)

- Chạy một tiến trình Web qua `run.py` cho bản demo. Khi lịch được bật, ứng dụng kiểm tra bản sao đã xác minh lúc khởi động và mỗi 6 giờ khi đang chạy. Lịch tạo bản tự động nếu bản gần nhất đã qua 24 giờ hoặc tệp bản sao không còn. Dùng `BLUEMOON_DISABLE_SCHEDULER=1` khi cần tắt riêng lịch tự động trong lượt kiểm thử.
- Lịch dùng khóa luồng và tệp `.scheduled_backup.lock` trong thư mục sao lưu để các lần kiểm tra dùng chung thư mục tránh tạo gói trùng. Lượt tiếp theo vẫn có thể thử lại sau lỗi ghi hoặc lỗi mở thư mục sao lưu.
- Xem thời điểm và trạng thái xác minh ở danh sách sao lưu. Lỗi lịch có thời gian UTC trong log `bluemoon.backup` hoặc `bluemoon.scheduler`. Ứng dụng ghi cảnh báo vào nhật ký khi cơ sở dữ liệu còn tiếp nhận bản ghi.

---

## 6. Kiểm tra cài sạch, khởi động lại & quay về mốc sạch (`PL-41`)

1. Khởi chạy trên thư mục dữ liệu cô lập (SQLite) hoặc schema sạch (MySQL) với `BLUEMOON_HOST=127.0.0.1`:
   - Kiểm tra `GET /api/health` trả `{"status":"ok",...}`.
   - Đăng nhập bằng tài khoản mẫu, tạo dữ liệu thử, dừng server (`Ctrl+C`) rồi chạy lại `run.py` với cùng đường dẫn để xác nhận dữ liệu vẫn tồn tại.
2. **Quay về trạng thái đã kiểm / dữ liệu mẫu sạch:**
   - Với SQLite demo: dừng server, khôi phục cặp `.db` + `.db.attachments.zip` từ thư mục backup (hoặc xóa file `.db` thử để `run.py` seed lại dữ liệu mẫu mới).
   - Với MySQL, phục hồi gói `.mysql.zip` đã xác minh vào schema và kho tệp trống theo [05B §5.2](../../plan_and_report/report/05B-huong-dan-cai-dat.md#52-phục-hồi-csdl-và-chứng-từ). Nếu phải quay về phiên bản cũ, dùng đúng mã nguồn, CSDL, kho tệp và khóa cùng mốc. Đổi mã nguồn không hoàn tác DDL.

---

## 7. Cấu hình & dữ liệu giả lập cho demo cục bộ (`PL-45`)

- **Ràng buộc mặc định:** `BLUEMOON_HOST=127.0.0.1` (chỉ lắng nghe loopback cục bộ), dùng dữ liệu giả lập khởi tạo một lần khi DB trống (`admin_bqt`, `thuquy`, `cudan1201`, `cudan1202`, mật khẩu `BlueMoon@2026`).
- **Chọn hồ sơ (`BLUEMOON_APP_PROFILE`):**
  - `dev` (mặc định trong `.env.example`): chạy nhanh với `BLUEMOON_DB_BACKEND=sqlite` (`data/bluemoon_demo_20.db`) qua HTTP `http://127.0.0.1:8000`.
  - `staging`: bắt buộc `BLUEMOON_DB_BACKEND=mysql` + `BLUEMOON_MYSQL_SSL=1` + `BLUEMOON_MYSQL_SSL_CA` và HTTPS (`mkcert` trên `127.0.0.1:8443`).
- **Giữ dữ liệu qua các lần khởi động lại:** Giữ nguyên `BLUEMOON_DB_PATH` (hoặc schema MySQL), `BLUEMOON_UPLOAD_DIR`, `BLUEMOON_BACKUP_DIR` và `BLUEMOON_SECRET_KEY` trong `.env`.

## 8. Kiểm tra trước khi nâng cấp CSDL (PL-47)

1. Dừng ghi. Giữ bản sao đã xác minh cùng chứng từ, khóa và SHA ứng dụng. Với MySQL, trỏ `BLUEMOON_MYSQLDUMP` và `BLUEMOON_MYSQL_CLIENT` đến bộ **Client 8.4**. PL-46 ghi nhận `mysqldump` 8.0.46 từ chối `--no-login-paths`. Không dùng gói `FAILED` để quay lui.
2. Dùng bản sao riêng của lược đồ 15 bảng tại `2cc07a7`. Kiểm tra trùng mã chuyển khoản và quyền tạo chỉ mục trước khi chạy `run.py`. Xem [05B §3.4–3.5](../../plan_and_report/report/05B-huong-dan-cai-dat.md#34-nâng-cấp-cơ-sở-dữ-liệu-có-giao-dịch-chuyển-khoản) để kiểm tra điều kiện và chạy SQL trên đúng backend.
3. Xác nhận **16 bảng, 128 cột, 19 khóa ngoại**. Mỗi phí bắt buộc có lịch sử giá, chỉ mục `uq_payments_active_reference` có hiệu lực. Khởi động lại, kiểm tra các mốc giá, hóa đơn, biên lai và chứng từ trước khi chuyển cấu hình sang đích đã kiểm.
