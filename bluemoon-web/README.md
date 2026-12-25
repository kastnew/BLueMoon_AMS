# Hệ thống Quản lý Thu phí và Nhân khẩu Chung cư BlueMoon (`bluemoon-web` v2.0)

Ứng dụng Web (Web Application) phục vụ bài tập lớn **Nhập môn Công nghệ Phần mềm – SoICT / HUST**, xây dựng đầy đủ theo **Tài liệu Đặc tả Yêu cầu Phần mềm** của nhóm.

---

## 1. Phạm vi & Tính năng đã triển khai (20 Use Case: `UC001`–`UC020`)

| Phân hệ | Use Case | Chức năng chính trên Web App |
|---|---|---|
| **Tài khoản & Phân quyền (RBAC)** | `UC001`–`UC004` | Đăng ký tài khoản chờ duyệt, Đăng nhập/Đăng xuất (tự khóa sau 5 lần sai + cảnh báo BQT), Hồ sơ cá nhân & đổi mật khẩu mạnh, Quản lý & phân quyền tài khoản |
| **Căn hộ, Hộ khẩu & Nhân khẩu** | `UC005`–`UC007` | CRUD Căn hộ/Hộ gia đình/Nhân khẩu/Tạm trú–Tạm vắng, tìm kiếm/lọc/phân trang, tra cứu phân quyền (ẩn CCCD với Thủ quỹ), Nhập dữ liệu hàng loạt từ CSV chuẩn hóa (xem trước lỗi + giao dịch nguyên tử) |
| **Yêu cầu / Phản ánh (Maker–Checker)** | `UC008`–`UC009` | Cư dân gửi phản ánh sai phí, đề xuất thêm nhân khẩu hoặc đăng ký tạm trú/tạm vắng; BQT kiểm duyệt (Duyệt & tự động áp dụng thay đổi trong transaction / Yêu cầu bổ sung / Từ chối có lý do) |
| **Thu phí, Chuyển khoản & Chốt sổ** | `UC010`–`UC015` | Danh mục khoản thu (bắt buộc theo m² & quỹ tự nguyện), Lập kỳ & tính phí tự động `Diện tích × Đơn giá` bằng `Decimal` chính xác 100%, Thu phí nhanh tại quầy ≤ 3 bước click + In biên lai, Cư dân gửi chuyển khoản & Thủ quỹ đối soát, Chốt sổ công nợ & tự động nhắc nợ |
| **Thống kê & Xuất báo cáo** | `UC016` | Biểu đồ Dashboard trực quan, Thống kê tài chính kỳ thu & quỹ tự nguyện, Trích xuất báo cáo Chính quyền (Danh sách cử tri ≥ 18 tuổi, Dân cư sự kiện/tiêm phòng theo độ tuổi, Tạm trú/tạm vắng, Quỹ từ thiện công khai ẩn CCCD/SĐT theo Nghị định 13/2023/NĐ-CP), Xuất CSV & In PDF |
| **Thông báo, Nhật ký & Sao lưu** | `UC017`–`UC020` | Công bố/thu hồi Thông báo & Nội quy, thông báo tự động theo sự kiện, Nhật ký Audit Log bất biến & xử lý cảnh báo bảo mật, Sao lưu nóng SQLite, kiểm tra toàn vẹn & phục hồi dữ liệu |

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
│   │   ├── schema.sql              # Lược đồ 14 bảng chuẩn SRS + 8 chỉ mục tối ưu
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
    └── test_bluemoon_api.py        # Bộ kiểm thử tích hợp bao phủ toàn bộ 20 Use Case
```

---

## 3. Yêu cầu hệ thống & Hướng dẫn cài đặt (Dành cho mọi máy)

### Yêu cầu môi trường
- **Python 3.10 trở lên** (Windows, macOS hoặc Linux) — Không cần cài MySQL, Node.js hay Maven để chạy bản Web App (CSDL SQLite + dữ liệu mẫu tự khởi tạo trong lần chạy đầu tiên).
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
- *(Tùy chọn đổi địa chỉ hoặc cổng bằng biến môi trường `BLUEMOON_HOST` và `BLUEMOON_PORT`, ví dụ trên PowerShell: `$env:BLUEMOON_PORT="8080"; .\.venv\Scripts\python.exe run.py`. Để giữ dữ liệu sau khi tắt mở lại server, chạy lại với cùng `BLUEMOON_DB_PATH` / `BLUEMOON_BACKUP_DIR` / `BLUEMOON_UPLOAD_DIR`; nếu muốn reset về dữ liệu mẫu sạch, dừng server rồi xóa `data/bluemoon.db` và chạy lại `run.py`.)*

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

Bộ kiểm thử `tests/test_bluemoon_api.py` sử dụng một CSDL SQLite tạm thời độc lập (không làm thay đổi `data/bluemoon.db`) để kiểm tra đầy đủ **20 Use Case (`UC001`–`UC020`)** và các ràng buộc bảo mật/tài chính:

```bash
# Windows
.\.venv\Scripts\python.exe -m unittest discover -s tests -v

# macOS / Linux
.venv/bin/python -m unittest discover -s tests -v
```

### Giám sát khả dụng (`TC-28` / `PL-01`)

Script `scripts/availability_probe.py` kiểm tra định kỳ `GET /api/health` và `GET /api/invoices` (có đăng nhập phiên) mỗi 60 giây với ngưỡng 10 giây/yêu cầu và ghi log UTC ra `data/availability_probe.jsonl`:

```powershell
# Chạy thử 3 mẫu trên máy local
python scripts/availability_probe.py --base-url http://127.0.0.1:8000 --count 3 --interval 2 --strict

# Chạy với HTTPS nội bộ (mkcert) và ghi log liên tục
python scripts/availability_probe.py --base-url https://localhost:8443 --ca-bundle path/to/rootCA.pem
```

---

## 6. Nguyên tắc thiết kế & An toàn dữ liệu đã tuân thủ

- **Chính xác tuyệt đối tiền tệ (`NFR-03`):** Toàn bộ tính toán diện tích và tiền VNĐ sử dụng `decimal.Decimal` (`ROUND_HALF_UP`), lưu dưới dạng chuỗi 2 chữ số thập phân — tuyệt đối không dùng `float`.
- **Toàn vẹn giao dịch (`NFR-03`):** Thu tiền, đối soát chuyển khoản, phê duyệt ticket cập nhật nhân khẩu, lập kỳ tính phí và import CSV đều chạy trong SQLite `BEGIN IMMEDIATE ... COMMIT / ROLLBACK`.
- **Bảo mật & Nghị định 13/2023/NĐ-CP (`NFR-02`):** Mật khẩu băm bằng `PBKDF2-HMAC-SHA256` (310.000 vòng lặp + salt ngẫu nhiên); khóa tài khoản tự động sau 5 lần đăng nhập sai kèm thông báo cảnh báo; kiểm soát RBAC và cô lập phạm vi hộ ở cả UI lẫn Backend API; ẩn CCCD/SĐT trong tra cứu của Thủ quỹ và báo cáo quỹ từ thiện công khai.
