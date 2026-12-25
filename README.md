# Hệ thống Quản lý Thu phí và Nhân khẩu Chung cư BlueMoon (`bluemoon-web` v2.0)

Ứng dụng Web phục vụ bài tập lớn **Nhập môn Công nghệ Phần mềm – SoICT / HUST**.

**Mục tiêu kiến trúc** là dùng **MySQL Server tập trung** qua TLS, lưu tiền và diện tích bằng `DECIMAL`, tự động sao lưu hằng ngày và tách tầng **UI – Service – DAO** theo Tuyên ngôn, WBS và SRS. Bản Web hiện chạy bằng Python/Starlette và SQLite. Xem [checklist triển khai](#7-checklist-triển-khai-theo-đặc-tả) để theo dõi các thay đổi cần làm.

---

## 1. Phạm vi của bản Web (`UC001`–`UC020`)

| Phân hệ | Use Case | Chức năng chính trên Web App |
|---|---|---|
| **Tài khoản & Phân quyền (RBAC)** | `UC001`–`UC004` | Đăng ký tài khoản chờ duyệt, Đăng nhập/Đăng xuất (tự khóa sau 5 lần sai + cảnh báo BQT), Hồ sơ cá nhân & đổi mật khẩu mạnh, Quản lý & phân quyền tài khoản |
| **Căn hộ, Hộ khẩu & Nhân khẩu** | `UC005`–`UC007` | Quản lý căn hộ, hộ gia đình và nhân khẩu, tạo và tra cứu hồ sơ tạm trú/tạm vắng, tìm kiếm và phân trang, nhập CSV có bước kiểm tra dữ liệu |
| **Yêu cầu / Phản ánh (Maker–Checker)** | `UC008`–`UC009` | Cư dân gửi yêu cầu, BQT duyệt hoặc trả lời. Sau khi duyệt, hệ thống có thể áp dụng đề nghị thêm nhân khẩu và đăng ký tạm trú/tạm vắng |
| **Thu phí, Chuyển khoản & Chốt sổ** | `UC010`–`UC015` | Danh mục thu bắt buộc theo m² và quỹ tự nguyện, lập kỳ với `Diện tích × Đơn giá`, thu phí nhanh tại quầy, in biên lai, đối soát chuyển khoản, chốt sổ và nhắc nợ |
| **Thống kê & Xuất báo cáo** | `UC016` | Báo cáo tài chính theo kỳ và tổng thu quỹ tự nguyện, báo cáo cử tri, tiêm phòng, tạm trú/tạm vắng và quỹ từ thiện, xuất CSV và in PDF |
| **Thông báo, Nhật ký & Sao lưu** | `UC017`–`UC020` | Công bố và thu hồi thông báo, thông báo theo sự kiện, nhật ký thao tác, sao lưu SQLite thủ công, kiểm tra toàn vẹn và phục hồi |

### Phiên bản 2.0

Tab **Gửi xe & Thu hộ (V2)** trong Quản lý Thu phí, dành cho BQT và thủ quỹ:

- **Phí gửi xe:** nhập số xe của từng hộ, hệ thống tính 70.000 đ/xe máy và 1.200.000 đ/ô tô mỗi tháng. Kỳ sau gợi ý lại số xe của kỳ gần nhất.
- **Thu hộ điện, nước, internet:** nhập số tiền của từng hộ theo thông báo của nhà cung cấp.
- Mỗi khoản là một hóa đơn của kỳ, nên thu tiền, chuyển khoản, đối soát, chốt sổ và báo cáo dùng chung luồng của V1. Cơ sở dữ liệu của V1 dùng tiếp được, không cần nâng cấp.

---

## 2. Cấu trúc thư mục

```text
bluemoon-web/
├── run.py                          # Điểm khởi chạy Web Server (Uvicorn)
├── start_windows.bat               # Khởi chạy nhanh 1 bước trên Windows
├── start_unix.sh                   # Khởi chạy nhanh 1 bước trên macOS / Linux
├── requirements.txt                # Danh sách thư viện Python cần thiết
├── README.md                       # Hướng dẫn cài đặt, chạy và kiểm thử
├── data/                           # Cơ sở dữ liệu SQLite & thư mục sao lưu (tự sinh khi chạy)
│   ├── bluemoon.db
│   └── backups/
├── app/
│   ├── main.py                     # Khởi tạo Starlette ASGI, lifespan, routes & static files
│   ├── core/
│   │   ├── config.py               # Cấu hình đường dẫn, hằng số vai trò, session
│   │   ├── formatting.py           # Xử lý Decimal tiền tệ/diện tích, ngày tháng VN, ẩn CCCD/SĐT
│   │   └── security.py             # Băm mật khẩu PBKDF2-SHA256, cookie ký số, ngoại lệ chuẩn
│   ├── db/
│   │   ├── schema.sql              # Lược đồ SQLite hiện tại
│   │   ├── database.py             # Kết nối SQLite, PRAGMA foreign_keys, transaction nguyên tử
│   │   └── seed.py                 # Dữ liệu mẫu thực tế (18 căn hộ, 15 hộ, 32 nhân khẩu, 6 kỳ thu)
│   ├── services/
│   │   ├── auth_service.py         # UC001 - UC004
│   │   ├── household_service.py    # UC005 - UC007
│   │   ├── ticket_service.py       # UC008 - UC009
│   │   ├── billing_service.py      # UC010 - UC015
│   │   ├── service_fee_service.py  # V2: Gửi xe & thu hộ
│   │   ├── report_service.py       # UC016
│   │   ├── notification_service.py # UC017 - UC018
│   │   └── system_service.py       # UC019 - UC020
│   ├── api/
│   │   ├── helpers.py              # Phân tích JSON, xác thực phiên, xử lý lỗi tiếng Việt
│   │   ├── auth_routes.py
│   │   ├── household_routes.py
│   │   ├── ticket_routes.py
│   │   ├── billing_routes.py
│   │   ├── service_fee_routes.py
│   │   ├── report_routes.py
│   │   ├── notification_routes.py
│   │   └── system_routes.py
│   └── static/
│       ├── index.html              # Giao diện SPA hoàn chỉnh (Auth + App Shell + Dialogs)
│       ├── css/
│       │   └── styles.css          # Thiết kế hiện đại, tương phản cao, hỗ trợ in ấn
│       └── js/
│           ├── app.js              # Router, Auth bootstrap, RBAC Menu
│           ├── api.js              # Fetch client chuẩn hóa
│           ├── utils.js            # Định dạng VNĐ/ngày, Toast, Modal, Phân trang, Biên lai
│           ├── charts.js           # Biểu đồ SVG tương tác (Cột nhóm, Donut, Thanh ngang)
│           └── views/
│               ├── dashboard.js    # Tổng quan & biểu đồ theo vai trò
│               ├── households.js   # Căn hộ, Hộ gia đình, Nhân khẩu, Tạm trú & Import CSV
│               ├── billing.js      # Thu phí nhanh, Hóa đơn, Đối soát, Lập kỳ, Chốt sổ
│               ├── reports.js      # Thống kê tài chính & Báo cáo hành chính
│               ├── tickets.js      # Phản ánh & Yêu cầu Maker-Checker
│               ├── notifications.js# Thông báo & Nội quy
│               ├── accounts.js     # Quản lý tài khoản & Hồ sơ cá nhân
│               └── system.js       # Audit Log, Cảnh báo & Backup/Restore
└── tests/
    └── test_bluemoon_api.py        # Bốn nhóm ca kiểm thử tích hợp API
```

---

## 3. Yêu cầu hệ thống & Hướng dẫn cài đặt (Dành cho mọi máy)

### Yêu cầu môi trường chạy bản hiện tại

- **Python 3.10 trở lên** (Windows, macOS hoặc Linux). Lần chạy đầu tự khởi tạo SQLite và dữ liệu mẫu.
- Trình duyệt hiện đại: Chrome, Edge, Firefox hoặc Safari.

### Tải mã nguồn về máy
```bash
git clone https://github.com/kastnew/BLueMoon_AMS.git
cd BLueMoon_AMS/bluemoon-web
```

### Cách 1: Chạy tự động 1 bước (Khuyên dùng)
- **Trên Windows:** Nhấp đúp tệp `start_windows.bat` hoặc chạy trong CMD/PowerShell:
  ```cmd
  start_windows.bat
  ```
- **Trên macOS / Linux:**
  ```bash
  bash start_unix.sh
  ```
Script sẽ tự động tạo môi trường ảo `.venv`, cài đặt các thư viện trong `requirements.txt` và khởi động máy chủ Web.

### Cách 2: Cài đặt & chạy thủ công bằng môi trường ảo

#### Trên Windows (PowerShell / CMD)
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py
```
*(Nếu muốn kích hoạt shell `.venv` trong PowerShell mà gặp lỗi ExecutionPolicy, chạy `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` trước `.\.venv\Scripts\Activate.ps1`)*

#### Trên macOS / Linux
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python run.py
```

---

## 4. Truy cập ứng dụng & Tài khoản mẫu

Sau khi khởi động thành công, mở trình duyệt và truy cập:
- **URL ứng dụng:** `http://127.0.0.1:8000`
- *(Tùy chọn đổi địa chỉ hoặc cổng bằng biến môi trường `BLUEMOON_HOST` và `BLUEMOON_PORT`, ví dụ trên PowerShell: `$env:BLUEMOON_PORT="8080"; .\.venv\Scripts\python.exe run.py`)*

### Danh sách tài khoản mẫu (Mật khẩu chung: `BlueMoon@2026`)

| Tên đăng nhập | Vai trò | Phạm vi thao tác |
|---|---|---|
| `admin_bqt` | **Ban Quản trị (`ADMIN_BQT`)** | Toàn quyền quản trị, duyệt tài khoản/ticket, cấu hình khoản thu, báo cáo hành chính, audit log & sao lưu/phục hồi |
| `thuquy` | **Thủ quỹ / Kế toán (`THU_QUY`)** | Thu phí nhanh tại quầy, đối soát chuyển khoản, lập kỳ tính phí, chốt sổ công nợ, thống kê tài chính (ẩn CCCD khi tra cứu hộ) |
| `cudan1201` | **Cư dân (`CU_DAN`) — Hộ `H1201`** | Tra cứu hộ gia đình, xem công nợ, gửi chuyển khoản, gửi ticket đề xuất cập nhật nhân khẩu, xem thông báo/nội quy |
| `cudan1202` | **Cư dân (`CU_DAN`) — Hộ `H1202`** | Tra cứu hộ `H1202` (có sẵn giao dịch chờ đối soát & ticket để kiểm thử) |

> Màn hình Đăng nhập có sẵn 4 nút **chọn nhanh tài khoản mẫu** để kiểm thử ngay từng vai trò.

---

## 5. Hướng dẫn chạy kiểm thử tự động

Bộ kiểm thử `tests/test_bluemoon_api.py` có bốn nhóm ca tích hợp API và chạy trên cơ sở dữ liệu SQLite tạm thời. Chạy lệnh sau từ thư mục `bluemoon-web`.

```bash
# Windows
.\.venv\Scripts\python.exe -m unittest discover -s tests -v

# macOS / Linux
.venv/bin/python -m unittest discover -s tests -v
```

---

## 6. Tính toán và bảo vệ dữ liệu hiện tại

- Các phép tính tiền và diện tích dùng `decimal.Decimal` với `ROUND_HALF_UP`. SQLite lưu giá trị dưới dạng `TEXT`.
- Thu tiền, đối soát, duyệt ticket có áp dụng thay đổi, lập kỳ và nhập CSV dùng giao dịch SQLite.
- Mật khẩu được băm bằng `PBKDF2-HMAC-SHA256` với salt ngẫu nhiên. Ứng dụng khóa tài khoản sau 5 lần sai, kiểm tra quyền theo vai trò và giới hạn dữ liệu cư dân theo hộ.

## 7. Checklist triển khai theo đặc tả

Nhóm 20 chọn ứng dụng Web làm sản phẩm duy nhất trong giai đoạn hiện tại. Mã use case trong checklist được đối chiếu với SRS của bản Web. Thiết kế MySQL và phân tầng được nêu trong WBS mục 2.0.4. Tài liệu phân tích, thiết kế và kiểm thử được nộp riêng.

### Kiến trúc và cơ sở dữ liệu

- [x] **Hỗ trợ MySQL Server tập trung qua TLS & lược đồ `DECIMAL`** (`NFR-03`, `NFR-005`). Đã bổ sung lược đồ MySQL (`bluemoon-web/app/db/schema_mysql.sql`) dùng `DECIMAL(10,2)`/`DECIMAL(15,2)` và adapter kết nối MySQL + TLS qua biến môi trường `BLUEMOON_DB_BACKEND=mysql` (giữ SQLite mặc định để chạy nhanh không cần cài đặt).
- [x] **Tách tầng UI – Service – DAO** (WBS 2.0.4 và 2.3, `NFR-05`). Đã tạo tầng `bluemoon-web/app/dao/` (`base_dao`, `auth_dao`, `household_dao`, `ticket_dao`, `billing_dao`, `notification_dao`, `system_dao`) tách riêng truy cập dữ liệu khỏi tầng `services/`.
- [x] **Lập lịch sao lưu tự động hằng ngày** (`UC020`, `RAW-020`, `NFR-007`). Đã bổ sung vòng lặp nền trong `app/main.py` gọi `run_scheduled_backup_if_due(24)` tự động sao lưu, kiểm tra toàn vẹn + SHA-256 đảm bảo RPO ≤ 24 giờ.

### Nghiệp vụ

- [x] **Tìm kiếm Thu phí nhanh trên máy chủ** (`NFR-011`). Đã chuyển màn hình Thu phí nhanh (`billing.js`) sang tìm kiếm & phân trang server-side qua API `/api/households?keyword=...&page=...`, đã kiểm thử quy mô 500+ hộ.
- [x] **Bổ sung nội dung có cấu trúc cho ticket** (`UC008`–`UC009`, `RAW-002`, `RAW-004`). Đã bổ sung `UPDATE_RESIDENT`, `UPDATE_HOUSEHOLD`, và `DISPUTE_FEE` (gắn hóa đơn bị phản ánh sai phí) cùng tự động áp dụng trong giao dịch khi BQT duyệt.
- [x] **Đối chiếu hồ sơ khi duyệt ticket** (`UC009` luồng 1 và 2b). Đã lưu `original_data`, hiển thị bảng đối chiếu Cũ → Mới → Hiện tại, và chặn duyệt (HTTP 409) khi phát hiện hồ sơ gốc đã thay đổi trừ khi BQT xác nhận ghi đè (`force_overwrite`).
- [x] **Đính kèm chứng từ** (`UC008`, SRS §3.21.4). Đã hỗ trợ tải lên và tải xuống chứng từ JPG/PNG/PDF (≤ 5 MB) kèm kiểm soát phân quyền RBAC (`/api/tickets/{id}/attachment`).
- [x] **Hoàn thiện hồ sơ tạm trú/tạm vắng** (`UC005`). Đã bổ sung trường địa chỉ tạm trú/nơi đến, kiểm tra trùng khoảng ngày (HTTP 409), thao tác Gia hạn (`EXTEND`) và Kết thúc sớm (`END_EARLY`) có lưu lịch sử, cùng bộ lọc hiệu lực (`ACTIVE`, `EXPIRING_SOON`, `EXPIRED`).
- [x] **Ghi lịch sử biến động khi cập nhật nhân khẩu** (`UC005`). Đã tự động ghi bản ghi biến động vào `residence_records` trong cùng giao dịch khi thêm/sửa thông tin hoặc đổi trạng thái nhân khẩu.
- [x] **Hỗ trợ nhập Excel (`.xlsx`) bên cạnh CSV** (`UC007`, RR#11, `TBD-09`). Đã bổ sung `app/core/xlsx_util.py` đọc/tạo tệp `.xlsx` chuẩn OOXML, tải biểu mẫu `.xlsx` và xem trước lỗi thống nhất như CSV.
- [x] **Lưu đơn giá lúc phát hành hóa đơn** (`UC011`). Đã bổ sung cột `unit_price` snapshot vào bảng `invoices` và ghi lại đơn giá áp dụng tại thời điểm phát hành kỳ.
- [x] **Tra cứu công nợ từ kỳ đến kỳ** (`UC012`). Đã bổ sung bộ lọc `from_month` – `to_month` (bao gồm cả hai mốc) ở API `/api/invoices` và giao diện.
- [x] **Chốt quy tắc xử lý chuyển khoản chờ đối soát** (`UC015` luồng 2a). Đã đếm giao dịch `PENDING_RECONCILIATION` theo đúng kỳ chốt và chặn chốt (HTTP 409) trừ khi Thủ quỹ xác nhận rõ ràng `force_close=True`.
- [x] **Thống nhất ý nghĩa `CLOSED` và bảo toàn số liệu sau chốt** (`UC015` luồng 4a). Số liệu lịch sử tại thời điểm chốt được bảo toàn bất biến trong `debt_closings`, trong khi hóa đơn vẫn cho phép thu bổ sung sau chốt và tự cập nhật số dư hiện tại.
- [x] **Đánh dấu ngày sinh thiếu trong báo cáo cử tri** (`UC016` luồng 3a). Báo cáo `CU_TRI` đã đưa nhân khẩu thiếu ngày sinh vào diện **CẦN XÁC MINH** thay vì bỏ qua.
- [x] **Thống kê và xuất báo cáo tài chính theo khoảng** (`UC016`, `NFR-01`). Đã bổ sung lọc `from_month` – `to_month`, nút tổng hợp 5 năm, và xuất CSV đầy đủ cả 3 phần (Phí bắt buộc theo loại, Quỹ tự nguyện, Danh sách hộ còn nợ).
- [ ] **Xác nhận nguồn dữ liệu chi quỹ từ thiện** (`RAW-029`, `TBD-07`). Báo cáo hiện trả `verified_expense = None` đúng theo `TBD-07` do chưa chốt nguồn dữ liệu chi xác minh từ BQT.
- [x] **Áp dụng thời điểm hiệu lực cho thông báo và nội quy** (`UC017`–`UC018`). Đã bổ sung `effective_from` và `effective_to`, tự động ẩn thông báo hết hạn khỏi danh sách người xem.

### Bảo mật, giao diện và kiểm thử

- [x] **Bảo vệ dữ liệu khi lưu trữ** (`NFR-005`). Đã mã hóa trường PII (`id_number`, `phone`, `email`) bằng `app/core/crypto.py` (`enc:v1:...`) kèm blind index HMAC cho CCCD.
- [x] **Bảo vệ cookie và thu hồi phiên** (`UC002`, `NFR-02`). Đã bật cờ `Secure` tự động theo HTTPS/`BLUEMOON_COOKIE_SECURE`, lưu danh sách `revoked_sessions` khi đăng xuất và tăng `token_version` khi đổi mật khẩu/khóa tài khoản.
- [x] **Dùng một thông báo chung khi đăng nhập sai** (`UC002` luồng 2a). Đã thống nhất thông báo lỗi đăng nhập sai để chống dò tài khoản (User Enumeration), vẫn giữ nguyên đếm sai và khóa sau 5 lần.
- [x] **Đạt cỡ chữ tối thiểu 12 pt** (`NFR-04`). Đã nâng cỡ chữ gốc trong `styles.css` lên `16px` (`12pt`) và các nhãn/nút lên `14px–16px`.
- [x] **Hiển thị kỳ thu theo `mm/yyyy`** (SRS §3.21.2, `FR-C08`). Đã bổ sung `formatBillingMonth` / `format_month_vn` hiển thị dạng `11/2026` trên giao diện, biên lai và CSV xuất ra.
- [x] **Đo tải và thời gian phản hồi** (`NFR-01`, `NFR-011`). Đã bổ sung `tests/test_srs_compliance_and_nfr.py` kiểm thử quy mô 500+ hộ (tìm kiếm ≤ 2s, lập kỳ 500 hộ ≤ 30s, báo cáo 5 năm ≤ 10s).
