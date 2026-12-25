# BlueMoon AMS

Phần mềm Web quản lý thu phí và dân cư cho chung cư BlueMoon. Đây là sản phẩm bài tập lớn học phần IT3180 – Nhập môn Công nghệ phần mềm, Đại học Bách khoa Hà Nội.

Ban quản trị, thủ quỹ và cư dân cùng làm việc trên một hệ thống: khai báo hộ và nhân khẩu, tạo khoản thu, phát hành hóa đơn, thu phí tại quầy, đối soát chuyển khoản, chốt sổ và lập báo cáo.

## Chức năng

| Nhóm chức năng | Use case | Nội dung |
|---|---|---|
| Tài khoản và phân quyền | UC001 – UC004 | Đăng ký chờ duyệt, đăng nhập, hồ sơ cá nhân, quản lý tài khoản theo ba vai trò |
| Căn hộ, hộ và cư trú | UC005 – UC009 | Căn hộ, hộ gia đình, nhân khẩu, tạm trú, tạm vắng, nhập CSV hoặc Excel, yêu cầu của cư dân |
| Khoản thu, thanh toán và báo cáo | UC010 – UC016 | Khoản thu và lịch sử đơn giá, lập kỳ, hóa đơn, thu tại quầy, chuyển khoản, chốt sổ, thống kê |
| Thông báo và vận hành | UC017 – UC020 | Thông báo, nhật ký thao tác, cảnh báo, sao lưu và phục hồi |

## Công nghệ

- **Máy chủ:** Python 3.10 trở lên, Starlette, Uvicorn.
- **Giao diện:** HTML, CSS và JavaScript thuần, một trang (SPA), không cần bước build.
- **Cơ sở dữ liệu:** SQLite (mặc định, không phải cài thêm) hoặc MySQL 8.4.
- **Kiểm thử:** `unittest`, chạy tự động trên GitHub Actions với cả hai cơ sở dữ liệu.

## Cấu trúc repository

```text
BLueMoon_AMS/
├── README.md                 Giới thiệu và hướng dẫn nhanh
├── .github/workflows/        Chạy kiểm thử tự động khi có thay đổi
└── bluemoon-web/
    ├── app/                  Mã nguồn: giao diện, API, nghiệp vụ, truy cập dữ liệu
    ├── tests/                Bộ kiểm thử tự động
    ├── scripts/              Công cụ kiểm tra máy chủ đang chạy
    ├── deploy/               Cấu hình triển khai với HTTPS và MySQL
    ├── requirements.txt      Danh sách thư viện Python
    ├── .env.example          Mẫu tệp cấu hình
    ├── run.py                Lệnh khởi động máy chủ
    ├── start_windows.bat     Cài và chạy nhanh trên Windows
    └── start_unix.sh         Cài và chạy nhanh trên macOS, Linux
```

Cấu trúc chi tiết của mã nguồn nằm trong [bluemoon-web/README.md](bluemoon-web/README.md).

## Chạy nhanh

Máy cần có Python 3.10 trở lên và trình duyệt Google Chrome.

```bash
git clone https://github.com/kastnew/BLueMoon_AMS.git
cd BLueMoon_AMS/bluemoon-web
```

- **Windows:** nhấp đúp `start_windows.bat`.
- **macOS, Linux:** chạy `bash start_unix.sh`.

Tệp khởi động tự tạo môi trường ảo, cài thư viện và nạp dữ liệu mẫu ở lần chạy đầu. Khi cửa sổ hiện dòng `Uvicorn running on http://127.0.0.1:8000`, mở địa chỉ này trên trình duyệt.

## Tài khoản dùng thử

Mật khẩu chung là `BlueMoon@2026`. Toàn bộ dữ liệu là dữ liệu giả lập.

| Tên đăng nhập | Vai trò | Dùng để xem |
|---|---|---|
| `admin_bqt` | Ban quản trị | Tài khoản, căn hộ, khoản thu, báo cáo, thông báo, nhật ký, sao lưu |
| `thuquy` | Thủ quỹ | Lập kỳ, thu phí tại quầy, đối soát, chốt sổ, báo cáo tài chính |
| `cudan1201` | Cư dân hộ H1201 | Hóa đơn, gửi thông tin chuyển khoản, gửi yêu cầu |
| `cudan1202` | Cư dân hộ H1202 | Có sẵn giao dịch chờ đối soát và yêu cầu chờ duyệt |
| `cudan1205` | Cư dân hộ H1205 | Tài khoản đang chờ duyệt, chưa đăng nhập được |

## Kiểm thử

```bash
# chạy trong thư mục bluemoon-web, sau khi đã khởi động phần mềm ít nhất một lần
.venv/bin/python -m unittest discover -s tests            # macOS, Linux
.venv\Scripts\python -m unittest discover -s tests        # Windows
```

Bộ kiểm thử có 69 ca trong 15 tệp. Với SQLite, 57 ca chạy và 12 ca dành riêng cho MySQL được bỏ qua. Mỗi ca dùng cơ sở dữ liệu tạm nên không ảnh hưởng dữ liệu đang dùng.

## Quy trình làm việc

1. Tạo nhánh từ `main` theo dạng `work/<tên thành viên>/<nội dung>`.
2. Chạy bộ kiểm thử trên máy, đẩy nhánh lên và mở pull request vào `main`.
3. GitHub Actions chạy kiểm thử trên SQLite và MySQL 8.4. Chỉ hợp nhất khi cả hai đều đạt.

Tiêu đề commit theo dạng `loại(phạm vi): nội dung`, ví dụ `fix(tickets): ...`, `feat(finance): ...`, `test(fees): ...`.
