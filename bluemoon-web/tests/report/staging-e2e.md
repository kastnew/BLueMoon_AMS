# Báo cáo chạy E2E trên hồ sơ Staging (`PL-34`)

**Dự án:** Hệ thống quản lý và thu phí chung cư BlueMoon (`BlueMoon AMS Web v1.0`)<br>
**Học phần:** IT3180 – Nhập môn Công nghệ phần mềm · **Học kỳ:** 20261 · **Nhóm:** 20<br>
**Mã công việc:** `PL-34` · **Người phụ trách:** Lê Quang Dũng (`Dunghust-IT`) · **Review chính:** Nguyễn Lê Nam<br>
**Nhánh làm việc:** `work/dung/qa-staging` · **SHA nền đối chiếu:** `main@8f18bea`<br>
**Ngày chạy:** `22/12/2026` (giờ UTC trong probe: `2026-12-21T17:43:46Z–17:43:47Z`)<br>
**Đối chiếu:** `E2E-01`, `E2E-02`, `TC-20`, `TC-27` · **Tham chiếu:** `05A-test-cases.md`, `05-kiem-thu.md`, `tests/fixtures/acceptance-data.md`

---

## 1. Môi trường và cấu hình thực thi

| Thành phần | Giá trị ghi nhận |
| --- | --- |
| **Hệ điều hành** | Windows (local) |
| **Runtime** | Python `3.13.12`, Uvicorn + Starlette, HTTPX `0.28.1` |
| **Hồ sơ ứng dụng** | `BLUEMOON_APP_PROFILE=staging` |
| **Địa chỉ & TLS Web** | `https://127.0.0.1:58348` (chứng thư tạm chuẩn RFC 5280 có `BasicConstraints`, `SKI`/`AKI`, `KeyUsage`, `ExtendedKeyUsage=serverAuth`, `SAN=localhost, 127.0.0.1`) |
| **Cơ sở dữ liệu lượt chạy này** | `sqlite` tạm cô lập (`BLUEMOON_DB_PATH` trong thư mục tạm, seed sạch qua `init_db(seed_data=True)`) |
| **Kho tệp / sao lưu** | Thư mục tạm cô lập (`BLUEMOON_UPLOAD_DIR`, `BLUEMOON_BACKUP_DIR`), tắt scheduler nền (`BLUEMOON_DISABLE_SCHEDULER=1`) |
| **Kiểm tra khả dụng (Probe)** | `scripts/availability_probe.py --ca-bundle <ca.pem> --count 3 --interval 0.5 --strict` |

> **Ghi chú phạm vi hạ tầng (minh bạch):** Trên máy local thực thi lượt này, dịch vụ `MySQL80` đang chạy nhưng chưa cấu hình sẵn `.env`, `mkcert` certs (`bluemoon-web/deploy/certs/`) hay thông tin kết nối tài khoản MySQL ứng dụng; `Docker Desktop` chưa bật daemon. Do đó lượt chạy `PL-34` này xác minh đầy đủ **luồng HTTPS + hồ sơ `staging` (`Secure`, `HttpOnly`, `SameSite=Lax`) + `E2E-01`/`E2E-02` + `availability_probe.py`** trên DB SQLite cô lập. Phần MySQL 8.4/TLS xác thực CA và tích hợp đa ca tiếp tục được bảo chứng song song bằng workflow CI GitHub Actions (`PL-29`, run `50645491164`) và các báo cáo MySQL ở `05-kiem-thu.md` §4.1 (`PL-02/03`, `PL-09`, `PL-17`, `PL-18`, `PL-22`, `PL-23`, `PL-30`, `PL-31`, `PL-32`).

---

## 2. Kết quả kiểm tra HTTPS & Availability Probe

* **Cookie phiên (`Set-Cookie` từ `POST /api/auth/login` qua HTTPS):** Xác nhận đầy đủ 3 cờ bảo mật `HttpOnly`, `Secure`, `SameSite=Lax`.
* **Kết quả `availability_probe.py` (3/3 mẫu PASS – `100.00%`):**

```text
[2026-12-21T17:43:46.613917+00:00] PASS health=9.76ms invoices=11.34ms (items=5)
[2026-12-21T17:43:47.114252+00:00] PASS health=4.41ms invoices=12.16ms (items=5)
[2026-12-21T17:43:47.614780+00:00] PASS health=23.61ms invoices=11.51ms (items=5)
Tổng kết: 3/3 mẫu đạt (100.00%).
```

---

## 3. Kết quả chi tiết `E2E-01` (Đăng ký → Tạo phí mới → Phát hành → Thu tiền → Báo cáo & CSV)

| Bước | Thao tác thực hiện qua HTTPS | Dữ liệu quan sát thực tế | Đối chiếu | Đánh giá |
| :---: | --- | --- | --- | :---: |
| 1 | Khách đăng ký `e2e_pl34_user` (`H1201`), thử login trước duyệt, BQT duyệt gán `CU_DAN` + hộ `H1201` | Đăng ký trả `201` (`id=6`, `status=PENDING`); login trước duyệt trả `401`; duyệt trả `200` (`status=ACTIVE`); đăng nhập lại và đọc `/api/invoices` trả `200`. | `DO-01` | **Pass** |
| 2 | BQT tạo **khoản thu bắt buộc mới** `Phí vận hành E2E PL-34` (`7.000 đ/m²`, hiệu lực `2026-12-01` → `2026-12-31`, `due_day=25`) | `POST /api/fee-categories` trả `201`, `fee_category.id = 6`. | `E2E-01` bước 2 | **Pass** |
| 3 | Thủ quỹ xem trước và phát hành kỳ `2026-12` cho **đúng khoản vừa tạo** (`fee_category_id=6`) | Preview trả `H1201`: `area = 85.50`, `unit_price = 7000.00`, `amount = 598500.00`. Issue trả `201`. | `DO-02` | **Pass** |
| 4 | Thủ quỹ ghi thu tiền mặt `200.000 đ` cho hóa đơn `2026-12` của `H1201` và mở biên lai | `POST /api/payments/record` trả `201`; biên lai `BL-1169D432` trả `amount = 200000.00`, `status = CONFIRMED`, `invoice_remaining = 398500.00`. Cư dân `e2e_pl34_user` đọc lại hóa đơn thấy `598500.00` / `200000.00` / `398500.00` / `PARTIAL`. | `DO-03` | **Pass** |
| 5a | Thủ quỹ xem báo cáo tài chính kỳ `2026-12` | Mục `Phí vận hành E2E PL-34`: `receivable = 9761500.00`, `collected = 200000.00`, `remaining = 9561500.00`, `paid_count = 0`, `unpaid_count = 15`. Dòng nợ `H1201`: `598500.00` / `200000.00` / `398500.00`. | `E2E-01` bước 5 | **Pass** |
| 5b | Đối chiếu quỹ tự nguyện tháng `2026-11` qua bộ lọc 1 tháng, khoảng `2026-11..2026-11` và cả 2 tệp CSV | API `billing_month=2026-11`: **`2450000.00`**; API `from_month=2026-11&to_month=2026-11`: **`2450000.00`**; CSV 1 tháng (`UTF-8 BOM`): **`2450000.00`**; CSV khoảng 11–11 (`UTF-8 BOM`): **`2450000.00`**. | `DO-04`, `DO-05`, `TC-20` (`BM-01`) | **Pass** |

---

## 4. Kết quả chi tiết `E2E-02` (Phiếu cư trú kèm chứng từ → Phân quyền → Xung đột → Duyệt → Báo cáo)

| Bước | Thao tác thực hiện qua HTTPS | Dữ liệu quan sát thực tế | Đánh giá |
| :---: | --- | --- | :---: |
| 1 | `cudan1201` gửi `POST /api/tickets` (`NHAN_KHAU`, `UPDATE_RESIDENT` cho `Nguyễn Văn An`) kèm tệp `e2e02-chung-tu.pdf` | Trả `201`, `ticket_id = 5`. | **Pass** |
| 2 | Kiểm tra tải chứng từ và quyền đọc chéo | `cudan1201` và `admin_bqt` tải trả `200`, `SHA-256 = 48fad23cd88af3e423ea052bd0a91b5f027ff517258fbd4772d27bbf08cd4f25`, header `Cache-Control: private, no-store`. `cudan1202` trả `403`. `thuquy` trả `403`. | **Pass** |
| 3 | BQT sửa tên nhân khẩu ở nền rồi gọi duyệt chưa xác nhận ghi đè | `GET /api/tickets/5` trả `has_conflict = true`; `POST /api/tickets/5/process` (không `force_overwrite`) trả `409`. | **Pass** |
| 4 | BQT duyệt có xác nhận `force_overwrite = true`, tra cứu lại hộ và báo cáo cử tri | Trả `200` (`status = APPROVED`); hồ sơ `H1201` cập nhật `Nguyễn Văn An (E2E)`; báo cáo `CU_TRI` (`reference_date=2026-12-22`) có mặt `Nguyễn Văn An (E2E)`; `thuquy` gọi báo cáo hành chính trả `403`. | **Pass** |

---

## 5. Vấn đề gặp phải & ghi nhận khi chạy

1. **Chứng thư tạm thiếu `Authority Key Identifier` (lỗi script test tạm, không phải lỗi sản phẩm):** Python/OpenSSL trên môi trường này từ chối chứng thư CA/server tạm ở lượt thử đầu khi thiếu `SKI`/`AKI` và `KeyUsage`. Sau khi sinh chứng thư đúng chuẩn RFC 5280, bắt tay HTTPS xác minh CA đạt bình thường.
2. **Lưu ý vận hành/theo dõi:** Phản hồi `POST /api/billing/issue` trả trường số lượng hóa đơn tạo mới với tên khác `created_count` (trong JSON tóm tắt trả `issued_count: null`, không ảnh hưởng kết quả phát hành đủ 15 hóa đơn `2026-12` đã đối chiếu trực tiếp qua `/api/reports/financial`).
3. **Phạm vi các lượt tiếp theo:** PL-40 kiểm chéo bằng thao tác trực tiếp trên trình duyệt. TC-27 ghi riêng bằng chứng MySQL và HTTPS/TLS theo cấu hình đã chạy. [Bản tích hợp PL-34 đến PL-36](../../../plan_and_report/report/05-kiem-thu.md#bản-tích-hợp-pl-34-đến-pl-36--22122026)

---

## Bổ sung lượt chạy ứng viên MySQL 8.0.46 · `PL-46`

* **Ngày chạy:** `23/12/2026` · **SHA ứng viên:** `main@b4da148` · **Nhánh:** `work/dung/qa-signoff` · **Người chạy:** Lê Quang Dũng (`Dunghust-IT`).
* **Cấu hình:** `run.py` loopback (`BLUEMOON_APP_PROFILE=dev`), **MySQL 8.0.46** (`127.0.0.1:3306`, schema tạm `bluemoon_test_pl46_e2e`, `BLUEMOON_MYSQL_SSL=1`, `BLUEMOON_MYSQL_SSL_VERIFY=0`, đã xóa schema sau khi chạy).

| Luồng | Kết quả quan sát trên MySQL 8.0.46 | Đánh giá |
| --- | --- | :---: |
| **`E2E-01`** | Đăng ký `pl46_mysql_user` (`PENDING` → `401` → duyệt `ACTIVE`), tạo phí mới `Phí vận hành E2E PL-46` (`7.000 đ/m²`, `2026-12`), phát hành `issued_count=15`, thu `200.000 đ` cho `H1201` (hóa đơn `#187`, giao dịch `#180`, biên lai `BL-F9570926`, còn `398.500 đ`, `PARTIAL`). Quỹ tháng `2026-11`: API 1 tháng / API khoảng `11–11` / 2 CSV `UTF-8 BOM` cùng trả **`2.450.000 đ`**. | **Pass** |
| **`E2E-02`** | Ticket `#5` kèm `pl46-chung-tu.pdf` (`SHA-256 = 209c92852fe4f5fa61df8465d64f06ccace10d19ee6434b512f6ccc1e382e355`, `Cache-Control: private, no-store`); `cudan1202` & `thuquy` tải bị `403`; sửa nền tạo xung đột `409` → duyệt `force_overwrite=true` trả `200` (`APPROVED`); báo cáo `CU_TRI` phản ánh `Nguyễn Văn An (PL46)`; `thuquy` bị `403`. | **Pass** |
| **Khởi động lại & Probe** | Dừng và chạy lại `run.py` trên cùng schema MySQL: giữ nguyên `invoice_id=187`, `payment_id=180`, `receipt_code=BL-F9570926`, dư `398.500 đ` (`PARTIAL`). `availability_probe.py`: **3/3 mẫu PASS (`100.00%`)** (`2026-12-23T15:23:15Z`, `health=1.69–8.05 ms`, `invoices=97.15–143.53 ms`). | **Pass** |
| **Lưu ý lỗi môi trường MySQL 8.0 (`OBS-15`)** | Hai ca backup/restore MySQL trong `test_backup_regression.py` thất bại trên `mysqldump.exe` 8.0.46 do cờ `--no-login-paths` không tồn tại (khác MySQL 8.4 ở `PL-42`). Xem [05 §4.1](../../../plan_and_report/report/05-kiem-thu.md#pl-46--23122026-rà-hồi-quy-ứng-viên-trên-mysql-8046--cập-nhật-kết-quả). | **Fail (`OBS-15`)** |
