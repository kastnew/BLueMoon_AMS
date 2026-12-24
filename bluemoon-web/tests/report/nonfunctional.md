# Báo cáo kiểm thử phi chức năng & kiểm chéo bản demo cục bộ (`PL-40`)

**Dự án:** Hệ thống quản lý và thu phí chung cư BlueMoon (`BlueMoon AMS Web v1.0`)  
**Học phần:** IT3180 – Nhập môn Công nghệ phần mềm · **Học kỳ:** 20261 · **Nhóm:** 20  
**Mã công việc:** `PL-40` · **Phụ trách:** Lê Quang Dũng (`Dunghust-IT`) · **Review chính:** Phạm Duy Hiếu  
**Nhánh làm việc:** `work/dung/qa-staging` · **SHA nền đối chiếu:** `main@c390cee`  
**Ngày thực thi:** `22/12/2026`  
**Đối chiếu:** `BM-06`, `NFR-01`–`NFR-06`, `TC-26`–`TC-28`, `E2E-01`  
**Tài liệu tham chiếu:** `plan_and_report/report/05A-test-cases.md` §3 · `plan_and_report/report/05-kiem-thu.md` §4.1 · `bluemoon-web/tests/report/staging-e2e.md`

---

## 1. Môi trường thực thi & trạng thái phụ thuộc

| Thành phần | Giá trị ghi nhận |
| --- | --- |
| **Hệ điều hành** | Windows (local) |
| **Runtime** | Python `3.13.12`, Uvicorn + Starlette, HTTPX `0.28.1` |
| **Hồ sơ ứng dụng** | `BLUEMOON_APP_PROFILE=dev` (loopback `http://127.0.0.1:59990`) |
| **CSDL lượt chạy này** | `SQLite` tạm cô lập (`init_db(seed_data=True)`), không dùng chung với DB dev |
| **Scheduler nền** | Tắt trong lượt kiểm API (`BLUEMOON_DISABLE_SCHEDULER=1`); kiểm riêng qua `test_backup_regression.py` |
| **Trạng thái phụ thuộc của `PL-40`** | **Đã merge đầy đủ vào `main@c390cee`:** `PL-34` (`e7a9561`), `PL-35` (`1c8b80d`), `PL-36` (`d7e6f7d`), `PL-37` (`145bc57`), `PL-38` (`ac61d8b`), `PL-39` (`c390cee`). |

---

## 2. Kết quả kiểm thử phi chức năng tự động & loopback (`main@c390cee`)

### 2.1. Bộ hồi quy báo cáo, NFR, nghiệm thu tài chính, phân quyền và sao lưu

Lệnh chạy tại `bluemoon-web/`:

```powershell
$env:BLUEMOON_DB_BACKEND='sqlite'
python -B -m unittest tests.test_finance_reports tests.test_srs_compliance_and_nfr tests.test_finance_acceptance tests.test_access_acceptance tests.test_backup_regression -v
```

**Kết quả:** `Ran 24 tests in 18.301s` — **22 đạt (`OK`)**, **2 bỏ qua (`skipped`)** (hai ca gói/phục hồi MySQL cần cấu hình schema thử, tài khoản và MySQL client riêng).

| Nhóm kiểm thử | Ca / Yêu cầu | Kết quả | Minh chứng chính |
| --- | --- | :---: | --- |
| `test_finance_reports.py` | `PL-37`, `TC-19`–`21` | **2/2 Pass** | Gồm `test_pl37_multi_period_demo_matches_independent_totals` (15 hộ demo, 2 kỳ, tổng `19.523.000 đ`) và `TC-20` (`2.450.000 đ`). |
| `test_srs_compliance_and_nfr.py` | `NFR-01` (`TC-26`, `DI-11`), `NFR-02`, `UC005`–`020` | **5/5 Pass** | Đạt `test_nfr_scale_500_households_performance` (500 hộ: tra cứu `≤ 2s`, lập kỳ `≤ 30s`, báo cáo `≤ 10s`), mã hóa dữ liệu nhạy cảm, thu hồi phiên và Maker–Checker. |
| `test_finance_acceptance.py` | `TC-11`, `TC-12`, `TC-16`, `TC-17`, `TC-20` (`NFR-03`) | **5/5 Pass** | Đối chiếu số chuẩn `Decimal`, cả 2 biến thể thu đồng thời `DI-13` (`550000.00/48500.00`, `500000.00/98500.00`), quỹ tháng 11 API/CSV `2450000.00`. |
| `test_access_acceptance.py` | `TC-02`–`06`, `TC-09`–`10`, `TC-15`, `TC-24` (`NFR-02`) | **5/5 Pass** | Cô lập 2 hộ (`H1201`/`H1202`), che CCCD cho `THU_QUY`, chặn tải PDF chéo hộ (`403`), ghi nhận `ACCESS_DENIED` và xác nhận cảnh báo không sửa log gốc. |
| `test_backup_regression.py` | `TC-25`, `TC-27` (`NFR-05`, `PL-30`, `PL-35`) | **5/5 SQLite Pass** *(2 MySQL skipped)* | Tạo/xác minh/phục hồi cặp DB + chứng từ SQLite; khóa đơn đầu mối cho lịch sao lưu tự động, ghi cảnh báo UTC khi lỗi và thử lại sau khi gỡ lỗi. |

### 2.2. Đo thời lượng thao tác trên bản demo loopback (`TC-26` / `NFR-01`)

Chạy thực tế trên tiến trình `run.py` tại `http://127.0.0.1:59990` với dữ liệu seed chuẩn (15 hộ hoạt động):

| Thao tác | Ngưỡng tham chiếu `NFR-01` | Thời lượng đo thực tế | Đánh giá |
| --- | :---: | :---: | :---: |
| `GET /api/health` (lần đầu sau khởi động) | ≤ 10.000 ms (probe) | `1.358,92 ms` *(lần ấm: `1,65–14,62 ms`)* | **Pass** |
| Tìm hộ `H1201` (`GET /api/households?keyword=H1201`) | ≤ 2.000 ms | `9,89 ms` | **Pass** |
| Phát hành kỳ `2026-12` (15 hộ, khoản thu mới `Phí dịch vụ demo PL-40`) | ≤ 30.000 ms | `25,61 ms` | **Pass** |
| Báo cáo tài chính khoảng `2026-10`–`2026-12` | ≤ 10.000 ms | `11,45 ms` | **Pass** |

### 2.3. Luồng `E2E-01`, `availability_probe.py` và kiểm tra khởi động lại (`TC-28` / `NFR-06`)

* **`E2E-01` qua HTTP loopback (`run.py`):**
  1. Đăng ký `pl40_demo_user` (`PENDING` → login `401` → BQT duyệt `ACTIVE`).
  2. Tạo khoản thu bắt buộc mới `Phí dịch vụ demo PL-40` (`7.000 đ/m²`, `2026-12-01`–`2026-12-31`).
  3. Xem trước & phát hành kỳ `2026-12` (`H1201`: `598500.00`).
  4. Thu tiền mặt `200000.00` cho `H1201`: hóa đơn `#187`, giao dịch `#180`, biên lai `BL-1662E613`, dư nợ `398500.00` (`PARTIAL`).
  5. Báo cáo `2026-12` khớp `receivable=9761500.00`, `collected=200000.00`, `remaining=9561500.00`, `unpaid_count=15`; CSV quỹ tháng `2026-11` (`UTF-8 BOM`) trả `TỔNG THU QUỸ TỰ NGUYỆN = 2450000.00`.
* **Khởi động lại với cùng tệp SQLite (`TC-28`):** Sau khi dừng và chạy lại `run.py`, đăng nhập lại bằng `thuquy` và `pl40_demo_user`, đọc lại đúng `invoice_id=187`, `payment_id=180`, `receipt_code=BL-1662E613`, `amount=598500.00`, `paid_amount=200000.00`, `remaining_amount=398500.00`, `status=PARTIAL` — **khớp 100% trước và sau khởi động lại**.
* **Probe khả dụng (`scripts/availability_probe.py --count 3 --interval 0.2 --strict`):** **3/3 mẫu PASS (`100.00%`)** (`2026-12-22T15:56:37Z–15:56:38Z`, `health=1.65–14.62 ms`, `invoices=11.59–24.87 ms`).

---

## 3. Biên bản kiểm chéo thao tác trên trình duyệt (`TC-28` / `NFR-04` — Chờ thành viên khác thực hiện)

> **Lưu ý trung thực theo tiêu chí `PL-40`:** Toàn bộ phụ thuộc (`PL-34`–`PL-39`) đã vào `main@c390cee` và các kiểm thử tự động / loopback / khởi động lại đều **đạt**. Tuy nhiên tiêu chí của `PL-40` yêu cầu **một thành viên khác chạy `E2E-01` trực tiếp qua trình duyệt** (thử cả ba vai trò BQT, thủ quỹ và cư dân) và ghi nhận kích thước cửa sổ, thông báo quan sát cùng lỗi UI còn mở. Phần này **chờ người kiểm chéo điền** sau khi thao tác trên trình duyệt.

| Mục cần ghi khi kiểm chéo trình duyệt | Giá trị cần điền |
| --- | --- |
| Người kiểm chéo (khác Lê Quang Dũng) | *(chờ điền, vd. Phạm Duy Hiếu / Nguyễn Lê Nam)* |
| Commit / SHA bản demo | `main@c390cee` |
| Trình duyệt & kích thước cửa sổ | *(vd. Chrome, `1280×800` hoặc `1100×760`)* |
| Vai trò `ADMIN_BQT` (duyệt tài khoản, tạo khoản thu mới, xem báo cáo/nhật ký, màn sao lưu `PL-39`) | *(Chưa chạy)* |
| Vai trò `THU_QUY` (xem trước/phát hành kỳ, Thu phí nhanh 3 bước, mở biên lai, xuất CSV/bản in `PL-38`) | *(Chưa chạy)* |
| Vai trò `CU_DAN` (`H1201` xem hóa đơn/biên lai hộ mình, bị chặn chức năng ngoài quyền) | *(Chưa chạy)* |
| Thông báo trạng thái, dữ liệu rỗng & phục hồi lỗi | *(Chưa chạy)* |
| Lỗi UI / trải nghiệm còn mở | *(Chưa ghi nhận)* |

---

## 4. Lỗi còn mở & giới hạn môi trường (`BM-06`)

1. **Chưa có lượt bấm trình duyệt bởi thành viên kiểm chéo** cho `E2E-01` (Mục 3 ở trên).
2. **Phạm vi backend của lượt chạy `PL-40` này là `SQLite` loopback:** Bằng chứng MySQL 8.4/TLS cho `TC-17`, `TC-22`, `TC-25`, `TC-27` được tham chiếu từ CI (`PL-29`) và các mục `PL-02/03`, `PL-09`, `PL-17`, `PL-18`, `PL-22`, `PL-23`, `PL-30`, `PL-31`, `PL-32`, `PL-36`, `PL-37` trong `plan_and_report/report/05-kiem-thu.md`.
3. **Hạng mục ngoài phạm vi demo cục bộ:** `uptime` 7 ngày liên tục (`10.080` mẫu), tải `200` phiên đồng thời / `1.000` hộ / `5` năm và phiếu khảo sát `SUS` chưa chạy ở lượt local này (theo `BM-06` và `05A-test-cases.md` §3).

---

## 5. Bổ sung kiểm chứng MySQL 8.0.46 · `PL-46` (`main@b4da148`)

* **Ngày chạy:** `23/12/2026` · **Nhánh:** `work/dung/qa-signoff` · **Người chạy:** Lê Quang Dũng (`Dunghust-IT`).
* **Cấu hình:** Windows, Python `3.13.12`, **MySQL 8.0.46** (`127.0.0.1:3306`, `BLUEMOON_MYSQL_SSL=1`, `BLUEMOON_MYSQL_SSL_VERIFY=0`, `dev` profile) cùng `mysql.exe` / `mysqldump.exe` Ver `8.0.46`.

| Hạng mục | Số đo / Kết quả trên MySQL 8.0.46 | Đánh giá |
| --- | --- | :---: |
| `unittest discover -s tests -v` (đủ 13 schema thử MySQL) | **65/67 đạt**, **2/67 fail** (`94,252 s`, `0` skipped) — 2 ca fail đều do `mysqldump.exe` 8.0.46 không hỗ trợ `--no-login-paths` (**`OBS-15`**). | **Fail một phần (`OBS-15`)** |
| `TC-26` (`NFR-01`) trên `run.py` + MySQL 8.0.46 (`15` hộ) | Health lạnh `2.216,47 ms` (ấm `1,69–8,05 ms`), tìm `H1201` **`107,32 ms`**, phát hành `2026-12` **`195,18 ms`**, báo cáo `2026-10..2026-12` **`110,24 ms`**. | **Pass** |
| `TC-28` (`NFR-06`) — probe & khởi động lại MySQL 8.0.46 | Probe **3/3 PASS (`100.00%`)**, `invoices=97.15–143.53 ms`. Restart giữ nguyên `invoice_id=187`, `payment_id=180`, `receipt_code=BL-F9570926`, dư `398.500 đ` (`PARTIAL`). | **Pass** |
| Kiểm chéo trình duyệt (`OBS-14`) | Vẫn chờ một thành viên khác thực hiện trực tiếp trên trình duyệt cho 3 vai trò (`ADMIN_BQT`, `THU_QUY`, `CU_DAN`). | **Mở (`OBS-14`)** |
