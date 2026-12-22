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
| **Kiểm tra chạy lại (`TC-28`)** | Cài, khởi động lại và đọc dữ liệu trên máy demo | `scripts/availability_probe.py` có thể ghi một lượt smoke ngắn. Số mẫu chỉ mô tả lượt đã chạy |

---

## 2. Cấu hình công cụ kiểm tra khả dụng cục bộ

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
| 2026-12-21 | `PL-35` | `work/hieu/ops-backup-schedule` · `d51c50d` | Windows cục bộ, hồi quy scheduler với SQLite | Khóa lịch sao lưu một đầu mối (`.scheduled_backup.lock`), ghi log UTC và cảnh báo `DB_BACKUP_FAIL` khi lỗi. Hàm `get_backup_rpo_status(24)` cung cấp tuổi bản sao gần nhất để kiểm tra vận hành. |
| 2026-12-22 | `PL-34–36` | `1c8b80d` | Windows cục bộ, SQLite + MySQL 8.4.7 | 64 ca đạt, 2 ca bỏ qua. Đã chạy lại hai E2E qua HTTP/SQLite, kiểm đọc hóa đơn sau khởi động lại và kiểm lịch tự thử lại sau lỗi tệp khóa. [Kết quả tích hợp](05-kiem-thu.md#bản-tích-hợp-pl-34-đến-pl-36--22122026) |
| 2026-12-22 | `PL-41` | `work/hieu/ops-release` (từ `main@7967afa`) | Local Windows sạch (`127.0.0.1:8041`, SQLite demo cô lập) | Chạy thử cài sạch theo `05B`: `/api/health` 200 (`ok`), đăng nhập `admin_bqt` 200, tạo thông báo `PL41-PERSIST-CHECK` (`id=6`), tắt server bật lại → `cudan1201` đọc lại đúng bản ghi `PL41-PERSIST-CHECK`. |

---

## 4. Phương án lưu dữ liệu & quay về bản đã kiểm (`PL-41`)

- **SQLite demo cục bộ:** Trỏ `BLUEMOON_DB_PATH`, `BLUEMOON_BACKUP_DIR`, `BLUEMOON_UPLOAD_DIR` về thư mục riêng. Để quay về trạng thái sạch ban đầu, dừng server rồi xóa file `.db` thử và khởi động lại `run.py`; để quay về mốc đã kiểm, giữ bản sao `.db` + `.db.attachments.zip` trước khi thử.
- **MySQL cục bộ:** Dùng schema riêng (`bluemoon_ams`) với TLS; sao lưu/phục hồi theo `05B §5.1–5.2` trước khi nâng cấp hoặc thử nghiệm.
