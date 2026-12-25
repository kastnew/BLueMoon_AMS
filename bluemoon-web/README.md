# bluemoon-web

Mã nguồn ứng dụng BlueMoon AMS. Phần giới thiệu, chạy nhanh và tài khoản dùng thử nằm ở [README của repository](../README.md).

## 1. Kiến trúc

Ứng dụng là một máy chủ Python duy nhất. Máy chủ phục vụ giao diện một trang (SPA) và các API dạng JSON.

| Tầng | Thư mục | Nhiệm vụ |
|---|---|---|
| Giao diện | `app/static/` | Hiển thị màn hình, gọi API bằng `fetch`, ẩn hoặc hiện chức năng theo vai trò |
| API | `app/api/` | Nhận yêu cầu HTTP, xác định phiên đăng nhập, gọi nghiệp vụ, trả JSON và mã lỗi |
| Nghiệp vụ | `app/services/` | Kiểm tra quyền, kiểm tra dữ liệu, tính tiền, quản lý giao dịch cơ sở dữ liệu |
| Truy cập dữ liệu | `app/dao/`, `app/db/` | Câu lệnh SQL dùng chung, kết nối SQLite hoặc MySQL, lược đồ và dữ liệu mẫu |

Quyền luôn được kiểm tra ở tầng nghiệp vụ, không chỉ ở giao diện.

## 2. Cấu trúc thư mục

```text
bluemoon-web/
├── run.py                          Điểm khởi động máy chủ
├── start_windows.bat               Cài và chạy nhanh trên Windows
├── start_unix.sh                   Cài và chạy nhanh trên macOS, Linux
├── requirements.txt                Thư viện Python
├── .env.example                    Mẫu tệp cấu hình
├── app/
│   ├── main.py                     Khởi tạo ứng dụng, khai báo route, bộ lập lịch sao lưu
│   ├── api/                        Một tệp route cho mỗi nhóm chức năng
│   │   ├── helpers.py              Đọc JSON, lấy phiên đăng nhập, đổi lỗi thành mã HTTP
│   │   ├── auth_routes.py          Đăng ký, đăng nhập, hồ sơ, tài khoản
│   │   ├── household_routes.py     Căn hộ, hộ, nhân khẩu, cư trú, nhập tệp
│   │   ├── ticket_routes.py        Yêu cầu của cư dân
│   │   ├── billing_routes.py       Khoản thu, lập kỳ, thanh toán, chốt sổ
│   │   ├── report_routes.py        Tổng quan, báo cáo, xuất tệp
│   │   ├── notification_routes.py  Thông báo
│   │   └── system_routes.py        Nhật ký, sao lưu
│   ├── services/                   Quy tắc nghiệp vụ
│   │   ├── auth_service.py         UC001 – UC004
│   │   ├── household_service.py    UC005 – UC007
│   │   ├── ticket_service.py       UC008 – UC009
│   │   ├── billing_service.py      UC010 – UC015
│   │   ├── report_service.py       UC016
│   │   ├── notification_service.py UC017 – UC018
│   │   ├── system_service.py       UC019 – UC020
│   │   ├── mysql_backup.py         Đóng gói và kiểm tra bản sao lưu
│   │   └── backup_restore.py       Phục hồi SQLite và MySQL
│   ├── dao/                        Truy vấn dùng chung của từng nhóm chức năng
│   ├── db/
│   │   ├── schema.sql              Lược đồ cho SQLite
│   │   ├── schema_mysql.sql        Lược đồ cho MySQL 8.4
│   │   ├── database.py             Kết nối, giao dịch, khởi tạo và nâng cấp lược đồ
│   │   └── seed.py                 Dữ liệu mẫu
│   ├── core/
│   │   ├── config.py               Đọc biến môi trường
│   │   ├── security.py             Băm mật khẩu, phiên đăng nhập, lớp lỗi
│   │   ├── crypto.py               Mã hóa CCCD, email, số điện thoại
│   │   ├── formatting.py           Kiểm tra và định dạng tiền, ngày, kỳ thu
│   │   ├── xlsx_util.py            Đọc và ghi tệp Excel
│   │   └── restore_gate.py         Chặn ghi dữ liệu trong lúc phục hồi
│   └── static/
│       ├── index.html
│       ├── css/styles.css
│       └── js/
│           ├── app.js              Điều hướng, menu theo vai trò
│           ├── api.js              Gọi API
│           ├── utils.js            Định dạng, hộp thoại, phân trang, biên lai
│           ├── charts.js           Biểu đồ SVG
│           └── views/              Tám nhóm màn hình
├── tests/                          15 tệp kiểm thử
├── scripts/availability_probe.py   Kiểm tra máy chủ đang chạy
└── deploy/                         Triển khai với HTTPS và MySQL
```

Lược đồ có 16 bảng. Khi chạy lần đầu, máy chủ tạo thư mục `data/` chứa cơ sở dữ liệu, chứng từ tải lên và bản sao lưu. Thư mục này không được đưa lên Git.

## 3. Cài đặt và chạy bằng lệnh

```bash
# macOS, Linux
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python run.py
```

```bat
rem Windows
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python run.py
```

Mở `http://127.0.0.1:8000/api/health` để kiểm tra. Máy chủ hoạt động bình thường sẽ trả về `{"status":"ok","app":"BlueMoon AMS v1.0"}`.

Dữ liệu mẫu gồm 18 căn hộ, 15 hộ, 32 nhân khẩu, 5 khoản thu và 6 kỳ thu. Muốn nạp lại từ đầu, dừng máy chủ, xóa thư mục `data/` rồi chạy lại `run.py`.

## 4. Cấu hình

Phần mềm chạy được ngay mà không cần cấu hình. Khi cần đổi, tạo tệp `.env` trong thư mục này. Các biến thường dùng:

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `BLUEMOON_HOST`, `BLUEMOON_PORT` | `127.0.0.1`, `8000` | Địa chỉ và cổng Web |
| `BLUEMOON_DB_BACKEND` | `sqlite` | `sqlite` hoặc `mysql` |
| `BLUEMOON_DB_PATH` | `data/bluemoon.db` | Tệp cơ sở dữ liệu SQLite |
| `BLUEMOON_UPLOAD_DIR`, `BLUEMOON_BACKUP_DIR` | `data/uploads`, `data/backups` | Nơi lưu chứng từ và bản sao lưu |
| `BLUEMOON_SECRET_KEY` | Tự tạo, lưu ở `data/.secret_key` | Khóa ký phiên và mã hóa. Phải giữ nguyên khi đã có dữ liệu |
| `BLUEMOON_MYSQL_*` | Xem `.env.example` | Kết nối MySQL 8.4 |

Tệp [.env.example](.env.example) liệt kê đủ các biến. Cách triển khai với HTTPS và MySQL nằm trong [deploy/README.md](deploy/README.md).

## 5. Kiểm thử tự động

```bash
.venv/bin/python -m unittest discover -s tests -v         # macOS, Linux
.venv\Scripts\python -m unittest discover -s tests -v     # Windows
```

| Tệp | Nội dung |
|---|---|
| `test_bluemoon_api.py` | Luồng chính từ UC001 đến UC020 |
| `test_access_acceptance.py` | Quyền theo vai trò và phạm vi hộ |
| `test_auth_regression.py`, `test_audit_regression.py` | Tài khoản, phiên đăng nhập, nhật ký, cảnh báo |
| `test_household_regression.py`, `test_ticket_regression.py` | Căn hộ, cư trú, nhập tệp, yêu cầu của cư dân |
| `test_billing_regression.py`, `test_finance_acceptance.py`, `test_finance_reports.py` | Đơn giá, lập kỳ, thu tiền, đối soát, chốt sổ, số liệu báo cáo |
| `test_notification_regression.py` | Đối tượng nhận và thời hạn thông báo |
| `test_backup_regression.py` | Sao lưu, kiểm tra, phục hồi |
| `test_srs_compliance_and_nfr.py`, `test_staging_tls_profile.py` | Yêu cầu phi chức năng, cấu hình bảo mật |
| `test_mysql_bootstrap.py`, `test_mysql_integration.py` | Chạy trên MySQL thật |

Khi chưa cấu hình MySQL, 12 ca dành riêng cho MySQL tự bỏ qua. Cấu hình đầy đủ nằm trong `.github/workflows/web-tests.yml`.

## 6. Kiểm tra máy chủ đang chạy

`scripts/availability_probe.py` gọi định kỳ hai địa chỉ `/api/health` và `/api/invoices`, mỗi lần chờ tối đa 10 giây, rồi ghi kết quả vào `data/availability_probe.jsonl`.

```bash
python scripts/availability_probe.py --base-url http://127.0.0.1:8000 --count 3 --interval 2 --strict
```

## 7. Nguyên tắc xử lý dữ liệu

- **Tiền và diện tích** dùng `decimal.Decimal`, làm tròn hai chữ số thập phân theo `ROUND_HALF_UP`, không dùng số thực dấu phẩy động.
- **Thao tác làm thay đổi tiền hoặc hồ sơ** chạy trọn trong một giao dịch cơ sở dữ liệu. Một bước lỗi thì hoàn tác tất cả.
- **Mật khẩu** được băm bằng PBKDF2-HMAC-SHA256 với 310.000 vòng lặp và muối ngẫu nhiên. Tài khoản bị khóa sau 5 lần đăng nhập sai.
- **CCCD, email, số điện thoại** được mã hóa khi lưu. Thủ quỹ và báo cáo công khai chỉ thấy dạng che.
- **Cư dân** chỉ đọc được dữ liệu của hộ mình.
