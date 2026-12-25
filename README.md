# Hệ thống Quản lý Thu phí và Nhân khẩu Chung cư BlueMoon (`bluemoon-web` v1.0)

Ứng dụng Web phục vụ bài tập lớn **Nhập môn Công nghệ Phần mềm – SoICT / HUST**.

**Mục tiêu kiến trúc** là dùng **MySQL Server tập trung** qua TLS, lưu tiền và diện tích bằng `DECIMAL`, tự động sao lưu hằng ngày và tách tầng **UI – Service – DAO** theo Tuyên ngôn, WBS và SRS. Bản Web hiện chạy bằng Python/Starlette và SQLite.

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
│   │   ├── report_service.py       # UC016
│   │   ├── notification_service.py # UC017 - UC018
│   │   └── system_service.py       # UC019 - UC020
│   ├── api/
│   │   ├── helpers.py              # Phân tích JSON, xác thực phiên, xử lý lỗi tiếng Việt
│   │   ├── auth_routes.py
│   │   ├── household_routes.py
│   │   ├── ticket_routes.py
│   │   ├── billing_routes.py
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
