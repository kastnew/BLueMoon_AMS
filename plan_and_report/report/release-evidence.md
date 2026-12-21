# Hồ sơ phát hành & Giám sát vận hành · BlueMoon AMS

**Nhóm 20 · IT3180 · Học kỳ 20261**  
**Phụ trách Ops/Release:** Phạm Duy Hiếu (`kastnew`)  
**Mốc nền đối chiếu:** `main@19c1219` · **Nhánh làm việc:** `work/hieu/ops-baseline`

---

## 1. Quyết định phạm vi & hạ tầng (Chốt D1 – PL-01)

| Hạng mục | Quyết định đã chốt | Ghi chú / Căn cứ |
|---|---|---|
| **Sản phẩm bàn giao** | Ứng dụng Web (`bluemoon-web/`) | Sử dụng qua trình duyệt (Chrome, Edge, Safari) trên Windows 10+ |
| **Môi trường triển khai** | **Localhost trên máy Windows 10+** (không thuê VPS/host ngoài) | Phù hợp điều kiện demo và kiểm thử của nhóm |
| **Chứng thư HTTPS / TLS** | Dùng **Local CA (`mkcert`)** cho `localhost` / `127.0.0.1` | Sẽ đóng gói profile HTTPS + MySQL 8.x TLS ở bước `PL-21` (D4) |
| **Phép đo Uptime (`TC-28`)** | Đã hoàn thiện `scripts/availability_probe.py` | Chạy kiểm tra thực tế trên local; ghi rõ giới hạn số mẫu nếu không bật máy liên tục 24/7 trong 7 ngày |

---

## 2. Cấu hình công cụ giám sát khả dụng (`TC-28` / `NFR-06`)

- **Script:** `bluemoon-web/scripts/availability_probe.py`
- **Endpoint kiểm tra mỗi chu kỳ (mặc định 60 giây, timeout 10 giây/yêu cầu):**
  1. `GET /api/health` → yêu cầu HTTP `200` và `status == "ok"`
  2. `GET /api/invoices?page=1&page_size=5` (duy trì cookie phiên qua `POST /api/auth/login`) → yêu cầu HTTP `200` và danh sách `items` hợp lệ
- **Định dạng log:** JSON Lines (`data/availability_probe.jsonl`) theo mốc thời gian **UTC**.

---

## 3. Nhật ký bằng chứng theo mốc

| Ngày (UTC) | Mã việc | SHA / Nhánh | Môi trường | Kết quả & Minh chứng |
|---|---|---|---|---|
| 2026-12-16 | `PL-01` | `work/hieu/ops-baseline` (`afc445c`) | Local Windows (`http://127.0.0.1:8000`, Python 3.12.14, SQLite dev) | Đã chốt phương án Localhost + `mkcert`; hoàn thiện `availability_probe.py` và chạy smoke **3/3 mẫu PASS** (`15:01:22Z–15:01:24Z`, `health` 2.64–16.04ms, `invoices` 13.12–24.87ms). |
| 2026-12-19 | `PL-21` | `work/hieu/ops-staging` (`89a764a`, merged) | Local Staging Profile (`staging`, HTTPS `mkcert`, MySQL 8.x TLS) | Siết `config.py`, `database.py`, `run.py` bắt buộc xác minh CA/hostname ở profile `staging`/`production`; đóng gói `.env.example`, `deploy/compose.yaml`, `deploy/README.md` và thêm `test_staging_tls_profile.py`. |
| 2026-12-21 | `PL-35` | `work/hieu/ops-backup-schedule` (từ `main@8f18bea`) | Local Windows (SQLite & MySQL backup scheduler) | Khóa lịch sao lưu một đầu mối (`.scheduled_backup.lock`), ghi log UTC & cảnh báo `DB_BACKUP_FAIL` khi lỗi, bổ sung `get_backup_rpo_status(24)` và test hồi quy `test_backup_regression.py`. |
