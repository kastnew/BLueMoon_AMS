# Triển khai cục bộ với HTTPS và MySQL 8.4

Tài liệu này hướng dẫn dựng môi trường `staging` trên một máy Windows 10 trở lên, dùng HTTPS với chứng thư do `mkcert` cấp và MySQL 8.4 có kết nối mã hóa. Nếu chỉ cần chạy thử, dùng cách chạy nhanh trong [README của repository](../../README.md).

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

## 4. Kiểm tra sau khi triển khai

1. Mở trình duyệt truy cập `https://localhost:8443` — ổ khóa HTTPS hợp lệ (không cảnh báo đỏ), cookie `bluemoon_session` có đủ `Secure`, `HttpOnly`, `SameSite=Lax`.
2. Chạy probe kiểm tra khả dụng với Local CA của `mkcert`:
   ```powershell
   .\.venv\Scripts\python.exe scripts\availability_probe.py --base-url https://localhost:8443 --ca-bundle "<CAROOT>\rootCA.pem" --count 3 --interval 2 --strict
   ```

---

## 5. Lịch sao lưu tự động

- Chạy một tiến trình Web qua `run.py` cho bản demo. Khi lịch được bật, ứng dụng kiểm tra bản sao đã xác minh lúc khởi động và mỗi 6 giờ khi đang chạy. Lịch tạo bản tự động nếu bản gần nhất đã qua 24 giờ hoặc tệp bản sao không còn. Dùng `BLUEMOON_DISABLE_SCHEDULER=1` khi cần tắt riêng lịch tự động trong lượt kiểm thử.
- Lịch dùng khóa luồng và tệp `.scheduled_backup.lock` trong thư mục sao lưu để các lần kiểm tra dùng chung thư mục tránh tạo gói trùng. Lượt tiếp theo vẫn có thể thử lại sau lỗi ghi hoặc lỗi mở thư mục sao lưu.
- Xem thời điểm và trạng thái xác minh ở danh sách sao lưu. Lỗi lịch có thời gian UTC trong log `bluemoon.backup` hoặc `bluemoon.scheduler`. Ứng dụng ghi cảnh báo vào nhật ký khi cơ sở dữ liệu còn tiếp nhận bản ghi.

---

## 6. Kiểm tra cài mới, khởi động lại và quay về dữ liệu mẫu

1. Khởi chạy trên thư mục dữ liệu cô lập (SQLite) hoặc schema sạch (MySQL) với `BLUEMOON_HOST=127.0.0.1`:
   - Kiểm tra `GET /api/health` trả `{"status":"ok",...}`.
   - Đăng nhập bằng tài khoản mẫu, tạo dữ liệu thử, dừng server (`Ctrl+C`) rồi chạy lại `run.py` với cùng đường dẫn để xác nhận dữ liệu vẫn tồn tại.
2. **Quay về trạng thái đã kiểm / dữ liệu mẫu sạch:**
   - Với SQLite demo: dừng server, khôi phục cặp `.db` + `.db.attachments.zip` từ thư mục backup (hoặc xóa file `.db` thử để `run.py` seed lại dữ liệu mẫu mới).
   - Với MySQL, phục hồi gói `.mysql.zip` đã xác minh vào một schema và kho tệp trống. Các biến `BLUEMOON_MYSQL_RESTORE_*` trong `.env.example` khai báo nơi phục hồi. Nếu phải quay về phiên bản cũ, dùng đúng mã nguồn, CSDL, kho tệp và khóa cùng mốc. Đổi mã nguồn không hoàn tác DDL.

---

## 7. Cấu hình và dữ liệu giả lập khi chạy cục bộ

- **Ràng buộc mặc định:** `BLUEMOON_HOST=127.0.0.1` (chỉ lắng nghe loopback cục bộ), dùng dữ liệu giả lập khởi tạo một lần khi DB trống (`admin_bqt`, `thuquy`, `cudan1201`, `cudan1202`, mật khẩu `BlueMoon@2026`).
- **Chọn hồ sơ (`BLUEMOON_APP_PROFILE`):**
  - `dev` (mặc định trong `.env.example`): chạy nhanh với `BLUEMOON_DB_BACKEND=sqlite` (`data/bluemoon_demo_20.db`) qua HTTP `http://127.0.0.1:8000`.
  - `staging`: bắt buộc `BLUEMOON_DB_BACKEND=mysql` + `BLUEMOON_MYSQL_SSL=1` + `BLUEMOON_MYSQL_SSL_CA` và HTTPS (`mkcert` trên `127.0.0.1:8443`).
- **Giữ dữ liệu qua các lần khởi động lại:** Giữ nguyên `BLUEMOON_DB_PATH` (hoặc schema MySQL), `BLUEMOON_UPLOAD_DIR`, `BLUEMOON_BACKUP_DIR` và `BLUEMOON_SECRET_KEY` trong `.env`.

## 8. Trước khi nâng cấp cơ sở dữ liệu cũ

1. Dừng máy chủ. Giữ một bản sao lưu đã kiểm tra, cùng chứng từ, tệp khóa và đúng phiên bản mã nguồn. Với MySQL, trỏ `BLUEMOON_MYSQLDUMP` và `BLUEMOON_MYSQL_CLIENT` đến bộ Client 8.4, vì `mysqldump` 8.0 không nhận tùy chọn `--no-login-paths`. Không dùng bản sao có trạng thái `FAILED` để quay lui.
2. Thử nâng cấp trên một bản sao của cơ sở dữ liệu cũ. Trước khi chạy `run.py`, bảo đảm không có hai giao dịch chuyển khoản trùng mã tham chiếu và tài khoản có quyền tạo chỉ mục.
3. Sau khi nâng cấp, lược đồ phải có 16 bảng, 128 cột và 19 khóa ngoại. Mỗi phí bắt buộc có lịch sử đơn giá và chỉ mục `uq_payments_active_reference` đã được tạo. Đối chiếu hóa đơn, biên lai và chứng từ rồi mới chuyển sang dùng bản mới.
