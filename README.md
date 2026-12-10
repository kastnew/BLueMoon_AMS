# Hệ thống Quản lý Thu phí và Nhân khẩu Chung cư BlueMoon (`bluemoon-web` v1.0)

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

## 7. Checklist triển khai theo đặc tả

Mã use case trong checklist theo SRS Word v1.0. Mục 4.6 của SRS xác định Java Desktop là ứng dụng chính và để mở việc bổ sung cổng Web. Thiết kế MySQL và phân tầng được nêu trong WBS mục 2.0.4. [Tuyên ngôn](docs/01_Tai_lieu_Tuyen_ngon_Du_an_BlueMoon.md) · [Kế hoạch dự án](docs/02_Tai_lieu_Ke_hoach_Du_an_BlueMoon.md) · [Quản lý rủi ro](docs/03_Tai_lieu_Quan_ly_Rui_ro_Du_an_BlueMoon.md)

### Kiến trúc và cơ sở dữ liệu

- [ ] **Chuyển sang MySQL Server tập trung** (`NFR-03`, `NFR-005`). Hiện bản Web mở tệp SQLite và lưu tiền, diện tích dưới dạng `TEXT`. Tạo lược đồ MySQL dùng `DECIMAL`, cấu hình kết nối TLS và đối chiếu số tiền, diện tích cùng số dư công nợ sau chuyển dữ liệu. [Kết nối hiện tại](bluemoon-web/app/db/database.py) · [Lược đồ hiện tại](bluemoon-web/app/db/schema.sql)
- [ ] **Tách tầng UI – Service – DAO** (WBS 2.0.4 và 2.3, `NFR-05`). Hiện service gọi SQL trực tiếp. Chuyển truy cập dữ liệu sang DAO và giữ ranh giới giao dịch cho các thao tác nghiệp vụ. [Các service](bluemoon-web/app/services)
- [ ] **Lập lịch sao lưu MySQL hằng ngày** (`UC020`, `RAW-020`, `NFR-007`). Hiện có sao lưu thủ công và bản sao tạo một lần khi khởi tạo dữ liệu mẫu. Bổ sung lịch chạy, ghi kết quả, kiểm tra toàn vẹn và thử phục hồi với RPO ≤ 24 giờ. [Khởi động ứng dụng](bluemoon-web/app/main.py) · [Sao lưu và phục hồi](bluemoon-web/app/services/system_service.py)

### Nghiệp vụ

- [ ] **Tìm kiếm Thu phí nhanh trên máy chủ** (`NFR-011`). Màn hình chỉ tải trang đầu gồm tối đa 200 hộ đang hoạt động rồi lọc ở trình duyệt. Dùng bộ lọc `keyword` của API và phân trang kết quả để tìm được hộ ngoài trang đầu theo mã căn hộ, mã hộ hoặc tên chủ hộ. Kiểm thử với 500–1.000 hộ. [Màn hình Thu phí nhanh](bluemoon-web/app/static/js/views/billing.js) · [API hộ gia đình](bluemoon-web/app/api/household_routes.py)
- [ ] **Bổ sung nội dung có cấu trúc cho ticket** (`UC008`–`UC009`, `RAW-002`, `RAW-004`). Hiện có `ADD_RESIDENT` và `REGISTER_RESIDENCE`. Thêm luồng sửa nhân khẩu (`UPDATE_RESIDENT`) và cập nhật hộ/căn hộ sau khi BQT duyệt. Gắn phản ánh sai phí với khoản thu liên quan để BQT xử lý theo quy trình điều chỉnh phí. [Xử lý ticket](bluemoon-web/app/services/ticket_service.py)
- [ ] **Đối chiếu hồ sơ khi duyệt ticket** (`UC009` luồng 1 và 2b). Hiện màn hình hiển thị dữ liệu đề xuất. Hiển thị giá trị cũ và mới, kiểm tra hồ sơ gốc có thay đổi từ lúc gửi và yêu cầu xác minh lại khi phát hiện thay đổi. [Màn hình ticket](bluemoon-web/app/static/js/views/tickets.js)
- [ ] **Đính kèm chứng từ** (`UC008`, SRS §3.21.4). Bổ sung tải lên và xem giấy tờ theo quyền của người gửi và người xử lý yêu cầu. [Màn hình ticket](bluemoon-web/app/static/js/views/tickets.js)
- [ ] **Hoàn thiện hồ sơ tạm trú/tạm vắng** (`UC005`). Thêm địa chỉ tạm trú hoặc nơi đến, thao tác gia hạn và kết thúc sớm có lưu lịch sử, kiểm tra khoảng ngày chồng lấn của cùng một nhân khẩu, cùng bộ lọc đang hiệu lực, sắp hết hạn và đã hết hạn. Mã `UC025` trong ghi chú rà soát chưa có trong SRS Word v1.0. [Lược đồ cư trú](bluemoon-web/app/db/schema.sql) · [Nghiệp vụ cư trú](bluemoon-web/app/services/household_service.py)
- [ ] **Ghi lịch sử biến động khi cập nhật nhân khẩu** (`UC005`). Ví dụ, đổi trạng thái sang `CHUYEN_DI` hiện chỉ ghi audit log. Lưu loại biến động và ngày hiệu lực vào `residence_records` cùng giao dịch cập nhật hồ sơ. [Cập nhật nhân khẩu](bluemoon-web/app/services/household_service.py)
- [ ] **Chốt mẫu nhập Excel và bổ sung `.xlsx`** (`UC007`, RR#11, `TBD-09`). Hiện trình nhập đọc CSV. SRS có ví dụ `Nhan_khau.xlsx` và để mở việc chốt Excel/CSV. Khi chọn hỗ trợ Excel, dùng cùng quy tắc kiểm tra và xem trước lỗi như CSV. [Nhập dữ liệu](bluemoon-web/app/services/household_service.py)
- [ ] **Lưu đơn giá lúc phát hành hóa đơn** (`UC011`). Hóa đơn có diện tích và số tiền, còn đơn giá đọc từ danh mục đã được khóa sửa giá sau khi phát hành. Lưu đơn giá áp dụng cùng hóa đơn và kiểm tra lại số liệu khi có biểu phí mới. [Lập kỳ thu](bluemoon-web/app/services/billing_service.py)
- [ ] **Tra cứu công nợ từ kỳ đến kỳ** (`UC012`). Hiện bộ lọc nhận một `billing_month`. Bổ sung hai mốc kỳ ở API và giao diện, gồm cả hai mốc khi tra cứu. [API hóa đơn](bluemoon-web/app/api/billing_routes.py)
- [ ] **Chốt quy tắc xử lý chuyển khoản chờ đối soát** (`UC015` luồng 2a). Màn hình đã cảnh báo và có xác nhận chốt chung, còn API vẫn cho phép chốt khi có `PENDING_RECONCILIATION`. Kiểm tra giao dịch chờ của kỳ đang chốt và thống nhất có cần xác nhận riêng hoặc chặn chốt. SRS hiện yêu cầu cảnh báo xử lý. [Chốt sổ](bluemoon-web/app/services/billing_service.py)
- [ ] **Thống nhất ý nghĩa `CLOSED`** (`UC015`). Trạng thái này có trong lược đồ hóa đơn, còn việc chốt kỳ được lưu ở `debt_closings`. Xác định cách thể hiện kỳ đã chốt và bảo toàn số liệu tại thời điểm chốt khi thu thêm sau đó. [Lược đồ hóa đơn và chốt sổ](bluemoon-web/app/db/schema.sql)
- [ ] **Đánh dấu ngày sinh thiếu trong báo cáo cử tri** (`UC016` luồng 3a). Báo cáo cử tri hiện bỏ qua hồ sơ thiếu ngày sinh. Đưa các hồ sơ này vào diện **Cần xác minh**, như báo cáo tiêm phòng đang làm. [Báo cáo hành chính](bluemoon-web/app/services/report_service.py)
- [ ] **Thống kê và xuất báo cáo tài chính theo khoảng** (`UC016`, `NFR-01`). Hiện phí bắt buộc lọc theo một kỳ và thu quỹ tự nguyện tính lũy kế. Bổ sung bộ lọc thời gian và báo cáo tổng hợp 5 năm. CSV cần xuất cả tổng hợp theo loại phí, quỹ tự nguyện và danh sách hộ còn nợ. [Báo cáo và xuất CSV](bluemoon-web/app/services/report_service.py)
- [ ] **Xác nhận nguồn dữ liệu chi quỹ từ thiện** (`RAW-029`, `TBD-07`). Hiện chưa có chức năng nhập hoặc quản lý khoản chi, báo cáo trả `verified_expense = None`. Thống nhất nguồn chi và quy trình xác minh trước khi bổ sung chức năng nhập, quản lý và báo cáo chi. [Báo cáo quỹ](bluemoon-web/app/services/report_service.py)
- [ ] **Áp dụng thời điểm hiệu lực cho thông báo và nội quy** (`UC017`–`UC018`). Hiện BQT công bố hoặc thu hồi thủ công. Thêm thời điểm bắt đầu và hết hiệu lực, đồng thời tự ẩn thông báo hết hạn khỏi danh sách người xem. [Dịch vụ thông báo](bluemoon-web/app/services/notification_service.py)

### Bảo mật, giao diện và kiểm thử

- [ ] **Bảo vệ dữ liệu khi lưu trữ** (`NFR-005`). Tệp SQLite hiện lưu CCCD, số điện thoại và dữ liệu thanh toán ở dạng đọc trực tiếp. Chọn và kiểm thử phương án mã hóa khi lưu trữ cho cơ sở dữ liệu và bản sao lưu. [Lược đồ cơ sở dữ liệu](bluemoon-web/app/db/schema.sql)
- [ ] **Bảo vệ cookie và thu hồi phiên** (`UC002`, `NFR-02`). Bật `Secure` cho cookie khi triển khai qua HTTPS. Bổ sung kiểm tra phía máy chủ để phiên cũ mất hiệu lực sau khi đăng xuất hoặc đổi mật khẩu. [Cookie đăng nhập](bluemoon-web/app/api/auth_routes.py) · [Xác thực phiên](bluemoon-web/app/core/security.py)
- [ ] **Dùng một thông báo chung khi đăng nhập sai** (`UC002` luồng 2a). Hiện thông báo có số lần thử còn lại với tài khoản đang hoạt động. Thống nhất thông báo lỗi công khai, tiếp tục ghi số lần sai và áp dụng quy tắc khóa tài khoản. [Đăng nhập](bluemoon-web/app/services/auth_service.py)
- [ ] **Đạt cỡ chữ tối thiểu 12 pt** (`NFR-04`). Cỡ chữ gốc hiện là 14 px và nhiều nhãn hoặc nút dùng 12–12,5 px. Dùng tối thiểu 16 px cho văn bản giao diện theo yêu cầu và kiểm tra lại các màn hình chính. [CSS](bluemoon-web/app/static/css/styles.css)
- [ ] **Hiển thị kỳ thu theo `mm/yyyy`** (SRS §3.21.2, `FR-C08`). Đổi cách hiển thị kỳ thu trên màn hình và đầu ra từ dạng `YYYY-MM` sang dạng như `11/2026`. [Màn hình thu phí](bluemoon-web/app/static/js/views/billing.js)
- [ ] **Đo tải và thời gian phản hồi** (`NFR-01`, `NFR-011`). Dữ liệu mẫu hiện có 18 căn hộ, 15 hộ và 6 kỳ. Tạo dữ liệu thử cho 500–1.000 hộ, 5 năm và đo với 200 người dùng đồng thời. Đối chiếu các ngưỡng SRS Word v1.0 gồm phản hồi tra cứu ≤ 2 giây, lập kỳ cho 500 hộ ≤ 30 giây và báo cáo 5 năm ≤ 10 giây. [Dữ liệu mẫu](bluemoon-web/app/db/seed.py) · [Kiểm thử API hiện tại](bluemoon-web/tests/test_bluemoon_api.py)
