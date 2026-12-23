# 06 – Kịch bản diễn tập và quay demo bản bàn giao

**IT3180 · Học kỳ 20261 · Nhóm 20 · BlueMoon AMS (`BlueMoon AMS Web v1.0`)**  
**Mã công việc:** `PL-44` (chuẩn bị & diễn tập) · `PL-48` (quay video & lập mốc thời gian)  
**Người phụ trách:** Nguyễn Trung Ngạn (`nguyentrungngan06`) · **Review:** Phạm Duy Hiếu (`PL-44`), Lê Quang Dũng (`PL-48`)  
**Mốc mã nguồn diễn tập:** `main@7967afa` (đã tích hợp `PL-01`..`PL-40`) · **Ngày diễn tập:** `23/12/2026`

[05B – Hướng dẫn cài đặt và vận hành](05B-huong-dan-cai-dat.md) · [05 – Báo cáo kiểm thử](05-kiem-thu.md) · [05A – Đặc tả ca kiểm thử](05A-test-cases.md) · [Checklist đóng góp](20261_IT3180_Nhom_20_Checklist.xlsx)

---

## 1. Mục tiêu và phạm vi trình diễn

Kịch bản này dùng cho lượt **diễn tập và quay demo cục bộ trên `http://127.0.0.1:8000`** với bộ dữ liệu mẫu sạch (SQLite), trình bày liền mạch **4 luồng cốt lõi của đề bài**, **3 vai trò phân quyền** (`ADMIN_BQT`, `THU_QUY`, `CU_DAN`), bổ sung **luồng cư trú / phiếu đề xuất kèm chứng từ (`E2E-02`)** và **minh chứng sao lưu – kiểm tra toàn vẹn – phục hồi (`E2E-03`)**.

| Thông số buổi quay | Quy chuẩn khuyến nghị |
| --- | --- |
| Địa chỉ ứng dụng | `http://127.0.0.1:8000/` (`BLUEMOON_APP_PROFILE=dev`, `BLUEMOON_DB_BACKEND=sqlite`) |
| Trình duyệt & kích thước cửa sổ | Chrome, `1280×800` (hoặc `1100×760`, không phóng to vượt 100%, đóng các tab không liên quan) |
| Tổng thời lượng dự kiến | **8–10 phút** (chi tiết từng phân đoạn ở §4) |
| Dữ liệu đầu vào | DB mẫu sạch tự khởi tạo qua `run.py` (15 hộ hoạt động, `H1201` diện tích `85,50 m²`, quỹ tháng `11/2026` = `2.450.000 đ`) |

---

## 2. Tài khoản mẫu sử dụng trong demo

Mật khẩu chung cho các tài khoản mẫu: **`BlueMoon@2026`**.

| Vai trò | Tên đăng nhập | Phạm vi trình diễn chính |
| --- | --- | --- |
| Ban Quản trị (`ADMIN_BQT`) | `admin_bqt` | Duyệt đăng ký tài khoản, tạo khoản thu mới, duyệt phiếu cư trú kèm chứng từ, xem nhật ký, tạo/kiểm/phục hồi bản sao |
| Thủ quỹ (`THU_QUY`) | `thuquy` | Xem trước & phát hành kỳ thu `12/2026`, Thu phí nhanh ≤ 3 bước, mở/in biên lai, thống kê tài chính, chốt kỳ & xuất CSV |
| Cư dân căn 1201 (`CU_DAN`) | `cudan1201` *(và tài khoản mới đăng ký `demo_ngan_1201`)* | Xem công nợ & biên lai hộ `H1201`, gửi yêu cầu cập nhật kèm PDF, kiểm tra giới hạn quyền |
| Cư dân căn 1202 (`CU_DAN`) | `cudan1202` | Đối chiếu cô lập dữ liệu chéo hộ (không thấy hộ/chứng từ của `H1201`) |

---

## 3. Lệnh reset dữ liệu mẫu sạch và khởi động máy chủ demo

Mỗi lần diễn tập hoặc quay lại từ đầu, **xóa thư mục dữ liệu demo cũ** rồi chạy `run.py` để ứng dụng tự tạo lại schema và nạp bộ dữ liệu seed chuẩn.

### 3.1 Windows CMD (tại thư mục `bluemoon-web`)

```bat
rmdir /s /q "%CD%\data\demo_run" 2>nul
mkdir "%CD%\data\demo_run\uploads"
mkdir "%CD%\data\demo_run\backups"

set "BLUEMOON_APP_PROFILE=dev"
set "BLUEMOON_DB_BACKEND=sqlite"
set "BLUEMOON_HOST=127.0.0.1"
set "BLUEMOON_PORT=8000"
set "BLUEMOON_DB_PATH=%CD%\data\demo_run\bluemoon_demo_20.db"
set "BLUEMOON_UPLOAD_DIR=%CD%\data\demo_run\uploads"
set "BLUEMOON_BACKUP_DIR=%CD%\data\demo_run\backups"
set "BLUEMOON_DISABLE_SCHEDULER=1"

.venv\Scripts\python.exe run.py
```

### 3.2 Windows PowerShell (tại thư mục `bluemoon-web`)

```powershell
Remove-Item -Recurse -Force "$PWD\data\demo_run" -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force "$PWD\data\demo_run\uploads", "$PWD\data\demo_run\backups" | Out-Null

$env:BLUEMOON_APP_PROFILE = "dev"
$env:BLUEMOON_DB_BACKEND = "sqlite"
$env:BLUEMOON_HOST = "127.0.0.1"
$env:BLUEMOON_PORT = "8000"
$env:BLUEMOON_DB_PATH = "$PWD\data\demo_run\bluemoon_demo_20.db"
$env:BLUEMOON_UPLOAD_DIR = "$PWD\data\demo_run\uploads"
$env:BLUEMOON_BACKUP_DIR = "$PWD\data\demo_run\backups"
$env:BLUEMOON_DISABLE_SCHEDULER = "1"

.\.venv\Scripts\python.exe run.py
```

### 3.3 Kiểm tra sẵn sàng trước khi bấm ghi hình

```bat
curl.exe http://127.0.0.1:8000/api/health
```

Khi phản hồi có `{"status":"ok", ...}`, mở Chrome tại `http://127.0.0.1:8000/` và kiểm tra trang đăng nhập hiển thị sạch.

---

## 4. Trình tự diễn tập chi tiết và thời lượng dự kiến

| Phân đoạn | Thời lượng dự kiến | Vai trò thao tác | Trình tự thao tác trên giao diện | Kết quả bắt buộc phải thể hiện rõ trên khung hình |
| :---: | :---: | --- | --- | --- |
| **0. Mở đầu** | `0:00 – 0:30` (30s) | Khách | Giới thiệu tên đề tài, Nhóm 20, chạy `GET /api/health` và mở `http://127.0.0.1:8000/`. | Máy chủ phản hồi `ok`, màn hình đăng nhập sạch. |
| **1. Đăng ký → Duyệt tài khoản & phân quyền 3 vai trò** (`E2E-01` bước 1) | `0:30 – 2:00` (1p30s) | Khách → `admin_bqt` → `demo_ngan_1201` | 1. Mở tab **Đăng ký**, tạo tài khoản `demo_ngan_1201` (căn `1201`, mật khẩu `BlueMoon@2026`).<br>2. Thử đăng nhập ngay → bị chặn do đang `PENDING`.<br>3. Đăng nhập `admin_bqt` → **Quản lý tài khoản** → duyệt `demo_ngan_1201` với vai trò `CU_DAN` gắn hộ `H1201`.<br>4. Đăng nhập `demo_ngan_1201` → xem Dashboard cư dân và menu đã ẩn các mục quản trị. | Trạng thái chuyển `PENDING` → `ACTIVE`; tài khoản mới vào được đúng hộ `H1201`, không có menu quản trị/sao lưu. |
| **2. Tạo khoản thu mới → Lập kỳ → Thu phí nhanh ≤ 3 bước → Biên lai** (`E2E-01` bước 2–4) | `2:00 – 4:30` (2p30s) | `admin_bqt` → `thuquy` → `demo_ngan_1201` | 1. `admin_bqt` vào **Quản lý Thu phí → Danh mục khoản thu** → **+ Thêm khoản thu mới**: `Phí dịch vụ demo Nhóm 20`, bắt buộc theo m², đơn giá `7.000 đ/m²`, hiệu lực `01/12/2026 → 31/12/2026`, hạn nộp ngày `25`.<br>2. Đăng nhập `thuquy` → **Lập kỳ & Tính phí tự động** → chọn kỳ `12/2026` và đúng khoản vừa tạo → **Tính thử & Xem trước** → **Phát hành hóa đơn**.<br>3. Sang tab **Thu phí nhanh (≤ 3 bước)**: Chọn hộ `H1201` → chọn hóa đơn `12/2026` vừa lập (`598.500 đ`) → nhập `200.000 đ` tiền mặt → **Xác nhận đã thu & In biên lai**.<br>4. Đăng nhập `demo_ngan_1201` mở **Công nợ & Thanh toán** kiểm tra hóa đơn và biên lai. | `H1201` (`85,50 m² × 7.000`) = **`598.500 đ`**; sau thu `200.000 đ` hiện biên lai `BL-...` (`CONFIRMED`, có nút **In biên lai**), còn nợ **`398.500 đ`** (`PARTIAL`), cư dân thấy số khớp 100%. |
| **3. Thống kê tài chính, chốt kỳ/thu bù, báo cáo quỹ & bản in** (`E2E-01` bước 5, `TC-19..21`) | `4:30 – 6:30` (2p00s) | `thuquy` | 1. Mở **Thống kê & Báo cáo** → lọc tháng `12/2026`: chỉ rõ tổng phải thu **`9.761.500 đ`**, đã thu **`200.000 đ`**, còn nợ **`9.561.500 đ`**.<br>2. Lọc tháng `11/2026` (1 tháng) rồi chuyển chế độ **Theo khoảng tháng** `11/2026 – 11/2026` → bấm **Xuất CSV đầy đủ** và mở nhanh xem tổng quỹ tự nguyện **`2.450.000 đ`** + ghi chú **Chưa có nguồn chi xác minh**.<br>3. Bấm **In / Xuất PDF** cho thấy bản in khớp bộ lọc, hiển thị rõ `Công nợ hiện hành` và `Số liệu tại lúc chốt` (nếu kỳ đã chốt). | Hai chế độ lọc `11/2026` và tệp CSV khớp **`2.450.000 đ`**; bản in rõ ràng, ghi rõ nguồn chi chưa xác minh. |
| **4. Cư trú / Phiếu đề xuất kèm chứng từ (`E2E-02`)** | `6:30 – 7:45` (1p15s) | `cudan1201` → `admin_bqt` | 1. `cudan1201` mở **Yêu cầu / Phản ánh** → gửi yêu cầu **Cập nhật hộ / căn hộ** đổi SĐT thành `0977888999` kèm tệp chứng từ PDF.<br>2. `admin_bqt` mở phiếu → đối chiếu bảng **Cũ → Mới → Hiện tại**, tải thử chứng từ PDF, chọn **Phê duyệt** (tự động áp dụng).<br>3. Kiểm tra lại thông tin hộ `H1201` đã cập nhật SĐT mới; giải thích ngắn hộ `cudan1202` bị chặn tải chứng từ (`403`). | Bảng đối chiếu hiển thị rõ, chứng từ tải thành công cho BQT/hộ gửi, SĐT hộ `H1201` cập nhật sau duyệt. |
| **5. Sao lưu – Kiểm tra toàn vẹn – Phục hồi (`E2E-03`)** | `7:45 – 9:15` (1p30s) | `admin_bqt` | 1. Mở **Hệ thống → Sao lưu & Phục hồi CSDL** → chỉ rõ thẻ tổng quan mốc toàn vẹn gần nhất.<br>2. Nhấn **+ Tạo bản sao lưu thủ công** → gói mới hiện trạng thái **`Toàn vẹn (VERIFIED)`**, nhấn **Kiểm tra** xác nhận toàn vẹn.<br>3. Vào **Hộ gia đình** sửa tạm SĐT hộ `H1201` thành `0900000111`.<br>4. Quay lại tab **Sao lưu & Phục hồi**, nhấn **Phục hồi** trên gói vừa tạo → xác nhận hộp thoại cảnh báo → banner báo thành công (`RESTORED_AND_VERIFIED`).<br>5. Mở lại hộ `H1201` chứng minh SĐT đã quay về **`0977888999`** và chứng từ PDF vẫn tải được nguyên vẹn. | BQT thấy mốc & trạng thái gói rõ ràng, hộp thoại xác nhận phục hồi, dữ liệu + chứng từ khôi phục đúng mốc trước khi sửa. |
| **6. Tổng kết** | `9:15 – 9:45` (30s) | `admin_bqt` | Mở nhanh **Nhật ký & Cảnh báo an ninh** cho thấy các sự kiện `DB_BACKUP`, `BACKUP_VERIFY`, `DB_RESTORE` được ghi append-only, kết thúc demo. | Nhật ký lưu vết đầy đủ, không có nút sửa/xóa. |

---

## 5. Kết quả diễn tập thực tế trên `main@7967afa` (`PL-44`, 23/12/2026)

Lượt diễn tập tự động trên bộ mẫu sạch cô lập (`rehearse_pl44_demo.py`, `BLUEMOON_APP_PROFILE=dev`, `SQLite`, tổng thời gian chạy **`4.25s`**) xác nhận cả 4 luồng thông suốt trước khi quay hình:

| Luồng diễn tập | Kết quả thực tế ghi nhận | Trạng thái |
| --- | --- | :---: |
| **Luồng 1:** Đăng ký `demo_ngan_1201` → chặn login `PENDING` (`401`) → `admin_bqt` duyệt (`ACTIVE`, `hh_id=7`) → phân quyền (`403` vào `/api/backups`) | `uid=6`, đăng nhập thành công sau duyệt, `thuquy` và `demo_ngan_1201` bị chặn `403` ngoài quyền | **Pass** |
| **Luồng 2:** Tạo `Phí dịch vụ demo Nhóm 20` (`fc_id=6`, `7.000 đ/m²`) → lập kỳ `2026-12` (`H1201`: `598.500 đ`) → thu tiền mặt `200.000 đ` | Hóa đơn `#187`, biên lai `BL-C36847D5` (`CONFIRMED`), dư nợ `398.500 đ` (`PARTIAL`) khớp trên cả Thủ quỹ và Cư dân | **Pass** |
| **Luồng 3:** Thống kê `2026-12`, đối chiếu quỹ `2026-11` (1 tháng vs khoảng `11–11`) & CSV UTF-8 BOM | `2026-12`: phải thu `9.761.500 đ`, đã thu `200.000 đ`; `2026-11`: quỹ tự nguyện `2.450.000 đ` khớp API và CSV (`UTF-8 BOM`) | **Pass** |
| **Luồng 4:** Phiếu `UPDATE_HOUSEHOLD` kèm PDF (`ticket #5`, `cudan1202` bị `403`) → duyệt đổi SĐT `0977888999` → tạo & kiểm tra bản sao (`VERIFIED`) → sửa tạm `0900000111` → phục hồi (`RESTORED_AND_VERIFIED`) | Gói `bluemoon_backup_20261223_154744_86c22f26d3794720b9bc080686fede61.db`; sau phục hồi SĐT hộ `H1201` trở về `0977888999`, PDF giữ nguyên `SHA-256` (`2be0899fb28b...`) | **Pass** |

---

## 6. Mốc thời gian video & đường dẫn bản ghi bàn giao (Điền khi hoàn tất `PL-48`)

- **SHA sản phẩm lúc quay:** *(điền sau khi hoàn tất `PL-45`, `PL-46`)*
- **Đường dẫn video demo truy cập được:** *(điền ở `PL-48` và đồng bộ lên Checklist nộp bài)*

| Mốc thời gian thực tế | Phân đoạn | Ghi chú |
| :---: | --- | --- |
| `00:00` | Giới thiệu & khởi động bản demo cục bộ | *(chờ quay ở `PL-48`)* |
| `00:30` | Luồng 1: Đăng ký → Duyệt tài khoản → 3 vai trò | *(chờ quay ở `PL-48`)* |
| `02:00` | Luồng 2: Tạo khoản thu → Lập kỳ → Thu nhanh → Biên lai | *(chờ quay ở `PL-48`)* |
| `04:30` | Luồng 3: Thống kê, chốt kỳ, CSV & bản in | *(chờ quay ở `PL-48`)* |
| `06:30` | Luồng 4: Cư trú / Ticket kèm chứng từ & kiểm quyền | *(chờ quay ở `PL-48`)* |
| `07:45` | Luồng 5: Sao lưu, kiểm tra toàn vẹn & phục hồi | *(chờ quay ở `PL-48`)* |
