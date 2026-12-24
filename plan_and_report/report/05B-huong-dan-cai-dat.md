# 05B – Hướng dẫn cài đặt và vận hành phần mềm demo

**IT3180 · Học kỳ 20261 · Nhóm 20 · BlueMoon AMS**  
**Tài liệu đi kèm mục 05** · **Mốc kiểm tra lược đồ** `main@b4da148` · PL-47

[Báo cáo kiểm thử](05-kiem-thu.md) · [Thiết kế hệ thống](03-thiet-ke.md) · [Kịch bản demo](06-kich-ban-demo.md)

## 1. Mô hình hệ thống demo

![Hình 05.1. Mô hình cài đặt bản demo](figures/05-mo-hinh-demo.svg)

*Hình 05.1. Mô hình cài đặt bản demo với SQLite*

<details>
<summary>Mã Mermaid</summary>

```mermaid
flowchart LR
    B["Trình duyệt<br/>BQT · Thủ quỹ · Cư dân"] -->|"127.0.0.1:8000"| W["Uvicorn + Starlette<br/>khởi chạy qua run.py"]
    W --> X[("SQLite<br/>cơ sở dữ liệu mẫu")]
    W --> U["Thư mục chứng từ"]
    W --> S["Thư mục bản sao SQLite và checksum"]
    classDef app fill:#eaf3fc,stroke:#5482a8,color:#132d44
    class B,W,X app
```

</details>

Bản demo chạy trên cùng máy với trình duyệt qua `127.0.0.1`, dùng cấu hình `dev` và dữ liệu giả lập. `run.py` tải cấu hình, khởi tạo schema và nạp dữ liệu mẫu khi DB trống. Có thể chạy nhanh với SQLite hoặc chọn MySQL cục bộ theo §3.3. Profile HTTPS/MySQL TLS dùng cho lượt kiểm cấu hình bảo vệ kết nối. [Cấu hình staging cục bộ](../../bluemoon-web/deploy/README.md)

## 2. Chuẩn bị hạ tầng và mã nguồn

| Thành phần | Yêu cầu |
| --- | --- |
| Hệ điều hành demo | Windows. Repo có script khởi động bổ sung cho macOS/Linux |
| Python | 3.10 trở lên theo cấu hình dự án. Đợt kiểm thử ghi nhận Python 3.12.9 |
| Trình duyệt | Trình duyệt hỗ trợ JavaScript module. Đợt smoke dùng Chrome |
| Mã nguồn | Thư mục `bluemoon-web` trong gói bàn giao, có `run.py`, `requirements.txt`, `app/` và `tests/` |
| Dữ liệu | Dùng SQLite do phần mềm tạo từ schema và seed. Dùng tài khoản mẫu của nhóm để chạy demo |

Kiểm tra phiên bản bằng `py -3 --version` hoặc `python --version`. Giải nén mã nguồn vào thư mục người dùng có quyền ghi và mở CMD tại gốc gói.

## 3. Cài đặt và khởi động

### 3.1 Windows CMD

Chạy từ thư mục mới của gói bàn giao, với cấu hình dành cho demo cục bộ. Nếu đã mở CMD trong `bluemoon-web`, bắt đầu từ dòng thứ hai.

```bat
cd bluemoon-web
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
set "BLUEMOON_APP_PROFILE=dev"
set "BLUEMOON_DB_BACKEND=sqlite"
set "BLUEMOON_HOST=127.0.0.1"
set "BLUEMOON_PORT=8000"
set "BLUEMOON_DB_PATH=%CD%\data\bluemoon_demo_20.db"
set "BLUEMOON_UPLOAD_DIR=%CD%\data\demo_uploads"
set "BLUEMOON_BACKUP_DIR=%CD%\data\demo_backups"
.venv\Scripts\python.exe run.py
```

Nếu Python có trên PATH dưới tên `python`, có thể sử dụng `python -m venv .venv` ở bước tạo môi trường. Script `start_windows.bat` hỗ trợ tạo môi trường và chạy nhanh với cấu hình đang có. Lệnh CMD trên đặt riêng DB, chứng từ và bản sao demo để dễ lặp lại thử nghiệm.

Trong cửa sổ CMD thứ hai, kiểm tra máy chủ.

```bat
curl.exe http://127.0.0.1:8000/api/health
```

Khi có `"status":"ok"`, mở địa chỉ `http://127.0.0.1:8000/` trong Chrome.

### 3.2 macOS hoặc Linux

```bash
cd bluemoon-web
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
export BLUEMOON_APP_PROFILE=dev
export BLUEMOON_DB_BACKEND=sqlite
export BLUEMOON_DB_PATH="$PWD/data/bluemoon_demo_20.db"
export BLUEMOON_HOST=127.0.0.1
export BLUEMOON_PORT=8000
.venv/bin/python run.py
```

Repo cũng cung cấp `bash start_unix.sh`. Hướng dẫn tham chiếu cho macOS/Linux dùng cùng cấu hình ứng dụng. Mốc kiểm chứng trong hồ sơ là Windows.

### 3.3 Khởi tạo dữ liệu mẫu trên MySQL 8.x

Tạo một cơ sở dữ liệu thử trống với bộ ký tự `utf8mb4`. Lượt PL-47 dùng tài khoản riêng có quyền `SELECT`, `INSERT`, `UPDATE`, `DELETE`, `CREATE`, `REFERENCES`, `ALTER` và `INDEX` trong schema thử. Ứng dụng chạy `ALTER TABLE payments` khi thiếu chỉ mục mã chuyển khoản. Quyền sao lưu được nêu tại §5.1. Lệnh cài `requirements.txt` ở §3.1 hoặc §3.2 cài luôn trình điều khiển PyMySQL.

Đặt `BLUEMOON_DB_BACKEND=mysql` cùng các biến `BLUEMOON_MYSQL_HOST`, `BLUEMOON_MYSQL_PORT`, `BLUEMOON_MYSQL_DATABASE`, `BLUEMOON_MYSQL_USER` và `BLUEMOON_MYSQL_PASSWORD`. Khi dùng TLS có xác thực, đặt `BLUEMOON_MYSQL_SSL=1` và trỏ `BLUEMOON_MYSQL_SSL_CA` đến tệp CA. Chạy `run.py` với cấu hình trên. Ứng dụng sẽ tạo bảng trong cơ sở dữ liệu đã chọn và nạp dữ liệu mẫu ở lần khởi động đầu tiên. Dùng tài khoản mẫu ở §4 để kiểm tra đăng nhập sau khi khởi động và sau khi chạy lại ứng dụng.

### 3.4 Nâng cấp cơ sở dữ liệu có giao dịch chuyển khoản

Quy trình đã kiểm từ lược đồ 15 bảng tại `2cc07a7` lên [lược đồ 16 bảng](03-thiet-ke.md#31-thiết-kế-cơ-sở-dữ-liệu). Thực hiện lần đầu trên bản sao cô lập. Nếu tệp SQLite cũ thiếu `residents.id_number_hash` như bản 14 bảng `327b6cf`, dừng trước khi chạy bản mới. Việc tạo chỉ mục sẽ lỗi trước khi ứng dụng bổ sung cột này. Với MySQL, đối chiếu cột và kiểu của các bảng cũ vì `CREATE TABLE IF NOT EXISTS` giữ nguyên cấu trúc bảng đã tồn tại.

1. **Giữ bản an toàn.** Tạm dừng ghi và lịch sao lưu. Ghi SHA mã nguồn, backend, số dòng từng bảng, một hóa đơn và biên lai mẫu. Giữ riêng khóa `BLUEMOON_SECRET_KEY` hoặc tệp `.secret_key` hiện dùng. Lưu CSDL và kho chứng từ cùng mốc theo §5.1–5.2. Với bản cũ chưa hỗ trợ gói chứng từ, sao lưu riêng thư mục upload khi đã dừng ghi. Dùng SQLite Backup API khi còn WAL. Xác minh bản sao trên đích thử trước khi tiếp tục.
2. **Kiểm tra trước khi đổi.** Trên bản sao, kiểm tra `users` đã có tài khoản và chạy truy vấn dưới đây. Nếu `users` trống ngoài dự kiến, dừng để kiểm tra lại đích vì `run.py` sẽ nạp dữ liệu mẫu.

```sql
SELECT UPPER(TRIM(reference_code)) AS ma, COUNT(*) AS so_giao_dich
FROM payments
WHERE status IN ('PENDING_RECONCILIATION', 'CONFIRMED')
  AND TRIM(reference_code) <> ''
GROUP BY UPPER(TRIM(reference_code))
HAVING COUNT(*) > 1;
```

Nếu ứng dụng báo có mã chuyển khoản trùng khi nâng cấp, đối chiếu từng giao dịch với sao kê và hồ sơ thu của ban quản trị trước khi sửa dữ liệu. Giữ lại bản sao và nhật ký xử lý. Khởi động lại sau khi mỗi mã chỉ còn một giao dịch đang chờ hoặc đã xác nhận. Ứng dụng giữ nguyên các dòng trùng khi dừng nâng cấp.

3. **Nâng cấp.** Trỏ cấu hình §3.1–3.3 đến bản sao và thư mục chứng từ thử. Đặt `BLUEMOON_DISABLE_SCHEDULER=1` cho lượt thử. Từ `bluemoon-web`, chạy `python run.py` bằng môi trường đã cài phụ thuộc. Ứng dụng tạo bảng lịch sử giá, cài chỉ mục chống trùng và điền giá cho phí bắt buộc chưa có lịch sử. Dừng tiến trình sau khi kiểm tra health.
4. **Kiểm chứng.** Chạy các truy vấn §3.5, khởi động lại với cùng cấu hình và chạy lại truy vấn. So sánh số dòng, hóa đơn, biên lai và chứng từ với mốc đã giữ. Chỉ chuyển sang đích đã kiểm khi kết quả khớp. Trả lịch sao lưu về cấu hình ban đầu.
5. **Quay lại khi lỗi.** Dừng tiến trình, giữ bản thử lỗi và log để đối chiếu. Chạy lại phiên bản cũ với CSDL, chứng từ và khóa ban đầu trên đích nguyên vẹn. Nếu cần, phục hồi từ bản an toàn ở bước 1 sang đích riêng. Kiểm tra đăng nhập, số dư và tệp mẫu trước khi mở ghi. Đổi SHA ứng dụng không hoàn tác các thay đổi DDL đã ghi.

### 3.5 Xác nhận lược đồ và dữ liệu

Trên schema riêng của BlueMoon, kết quả mong đợi là **16 bảng, 128 cột, 19 khóa ngoại** và một chỉ mục duy nhất `uq_payments_active_reference`. Trên SQLite, mở đúng tệp rồi chạy các lệnh sau. `foreign_key_check` phải trả về 0 dòng và `integrity_check` phải trả `ok`.

```sql
SELECT COUNT(*) AS so_bang,
       SUM((SELECT COUNT(*) FROM pragma_table_info(t.name))) AS so_cot,
       SUM((SELECT COUNT(*) FROM pragma_foreign_key_list(t.name))) AS so_fk
FROM sqlite_master AS t WHERE t.type = 'table' AND t.name NOT LIKE 'sqlite_%';
PRAGMA index_list('payments');
PRAGMA foreign_key_check;
PRAGMA integrity_check;
```

Trên MySQL, chọn đúng schema thử và kiểm tra `Non_unique = 0` ở kết quả cuối.

```sql
SELECT DATABASE() AS ten_db, COUNT(*) AS so_bang
FROM information_schema.tables
WHERE table_schema = DATABASE() AND table_type = 'BASE TABLE';
SELECT COUNT(*) AS so_cot FROM information_schema.columns
WHERE table_schema = DATABASE();
SELECT COUNT(*) AS so_fk FROM information_schema.key_column_usage
WHERE table_schema = DATABASE() AND referenced_table_name IS NOT NULL;
SHOW INDEX FROM payments WHERE Key_name = 'uq_payments_active_reference';
```

Trên cả hai hệ, truy vấn đầu phải trả 0 dòng. Với mẫu gốc, truy vấn sau trả hai mốc 6.000 và 7.000 đ/m² từ 01/01/2026. Danh mục có lịch sử từ trước giữ các mốc riêng. [Kết quả chạy PL-47](05-kiem-thu.md#pl-47--23122026)

```sql
SELECT f.id FROM fee_categories f
WHERE f.type = 'BAT_BUOC_DIEN_TICH'
  AND NOT EXISTS (SELECT 1 FROM fee_category_prices p WHERE p.fee_category_id = f.id);
SELECT fee_category_id, unit_price, start_date, end_date
FROM fee_category_prices ORDER BY fee_category_id, start_date;
```

## 4. Truy cập và sử dụng

| Vai trò | Tài khoản mẫu | Thao tác trong demo |
| --- | --- | --- |
| Ban quản trị | `admin_bqt` | Duyệt đăng ký, quản lý danh mục, xem báo cáo và nhật ký |
| Thủ quỹ | `thuquy` | Xem trước/phát hành kỳ thu, thu tiền, đối soát, chốt sổ |
| Cư dân căn 1201 | `cudan1201` | Xem hóa đơn và biên lai, gửi đề xuất hoặc chuyển khoản |
| Cư dân căn 1202 | `cudan1202` | Đối chiếu phạm vi tra cứu giữa hai hộ |

Mật khẩu chung của tài khoản mẫu là `BlueMoon@2026`. Trang đăng nhập có nút điền nhanh tài khoản demo. Bản demo cục bộ mặc định gắn địa chỉ loopback `127.0.0.1`, dùng đường dẫn lưu trữ riêng (`BLUEMOON_DB_PATH`, `BLUEMOON_BACKUP_DIR`, `BLUEMOON_UPLOAD_DIR`) và giữ nguyên `BLUEMOON_SECRET_KEY` giữa các lần chạy để đọc lại dữ liệu đã mã hóa. Chọn `BLUEMOON_APP_PROFILE=dev` cho SQLite nhanh hoặc `BLUEMOON_APP_PROFILE=staging` cho MySQL 8.x TLS + HTTPS (`mkcert`) theo `.env.example`.

| Bước | Thao tác | Kết quả cần quan sát |
| --- | --- | --- |
| 1 | Chọn Đăng ký tài khoản, gửi một tên mới. Đăng nhập BQT và mở Quản lý tài khoản để duyệt | Hồ sơ chờ chuyển sang hoạt động sau khi duyệt |
| 2 | BQT tạo khoản thu bắt buộc trong Danh mục phí. Thủ quỹ mở Quản lý Thu phí → Lập kỳ, chọn đúng khoản vừa tạo và kỳ chưa phát hành, xem trước rồi phát hành | Danh sách hộ, diện tích, đơn giá và số tiền. Với H1201 và giá 7.000 đ/m², hóa đơn E2E-01 là 598.500 đ |
| 3 | Mở Thu phí nhanh. Chọn hộ, chọn khoản, xác nhận tiền mặt | Hóa đơn cập nhật và biên lai xuất hiện |
| 4 | Mở Thống kê và Báo cáo. Chọn bộ lọc kỳ hoặc khoảng và xuất CSV | Kết quả lọc và tệp tải xuống. Rà tổng quỹ theo TC-20 trước khi xác nhận số liệu |
| 5 | Đăng nhập cư dân để xem khoản phải thu của hộ. Mở hộ khẩu/nhân khẩu hoặc gửi yêu cầu | Dữ liệu và quyền khớp vai trò, yêu cầu mới xuất hiện cho BQT |

## 5. Vận hành, sao lưu và dừng ứng dụng

1. **Khởi động lại.** Chạy lại `run.py` với đúng biến đường dẫn (`BLUEMOON_DB_PATH`, `BLUEMOON_BACKUP_DIR`, `BLUEMOON_UPLOAD_DIR` hoặc cấu hình MySQL) để tiếp tục dùng DB và tệp demo cũ; dữ liệu đã tạo ở phiên trước vẫn được giữ nguyên. Dùng tên DB và thư mục chứng từ mới nếu cần một lượt seed độc lập, hoặc giữ lại bản sao `.db` sạch để quay về khi cần.
2. **Reset dữ liệu mẫu sạch trước mỗi lượt diễn tập/quay demo.** Dừng máy chủ (`Ctrl+C`), xóa thư mục dữ liệu demo tạm rồi khởi động lại theo trình tự trong [06 – Kịch bản demo](06-kich-ban-demo.md#3-lệnh-reset-dữ-liệu-mẫu-sạch-và-khởi-động-máy-chủ-demo):
   - Windows CMD: `rmdir /s /q "%CD%\data\demo_run" 2>nul` rồi chạy lại bộ biến `BLUEMOON_DB_PATH`, `BLUEMOON_UPLOAD_DIR`, `BLUEMOON_BACKUP_DIR` và `.venv\Scripts\python.exe run.py`.
   - Windows PowerShell: `Remove-Item -Recurse -Force "$PWD\data\demo_run" -ErrorAction SilentlyContinue` rồi chạy lại `.\.venv\Scripts\python.exe run.py`.
3. **Sao lưu.** Đăng nhập BQT, mở Nhật ký và Sao lưu, tạo bản sao và kiểm tra trạng thái. Lưu bản sao tệp chứng từ nếu kịch bản cần phục hồi toàn bộ hồ sơ đính kèm.
4. **Phục hồi.** Diễn tập trên bản dữ liệu demo riêng. Xác minh bản sao, chọn phục hồi và kiểm tra lại danh sách căn, hồ sơ và giao dịch. Ứng dụng tạo bản sao an toàn trước thao tác trên SQLite.
5. **Dừng.** Dùng `Ctrl+C` trong cửa sổ chạy Uvicorn. Kiểm tra lại địa chỉ sức khỏe để xác nhận ứng dụng đã dừng.

| Hiện tượng | Kiểm tra và xử lý |
| --- | --- |
| Không nhận lệnh Python | Kiểm tra Python 3 và đường dẫn lệnh hoặc dùng trình khởi chạy `py -3` |
| Thiếu Starlette/Uvicorn | Cài `requirements.txt` trong cùng môi trường ảo được dùng để chạy |
| Cổng 8000 đang bận | Chọn cổng khác bằng `BLUEMOON_PORT`, sau đó cập nhật địa chỉ trình duyệt và lệnh health check |
| Tài khoản mẫu đã đổi hoặc DB có dữ liệu cũ | Khởi tạo bản demo bằng đường dẫn DB mới và giữ bản cũ để đối chiếu |
| MySQL cục bộ chưa sẵn sàng | Dùng SQLite theo §3.1 hoặc §3.2 để chạy demo với bộ dữ liệu mới. Ghi cấu hình thực tế trong kết quả kiểm thử |

### 5.1 Tạo và xác minh gói sao lưu MySQL

Dùng **MySQL Client 8.4** cho cả `mysqldump` và `mysql` (đã kiểm 8.4.7). Đặt hai chương trình trên `PATH` hoặc trỏ `BLUEMOON_MYSQLDUMP` và `BLUEMOON_MYSQL_CLIENT` tới đúng tệp thực thi. Kiểm tra cả hai bằng `--version`. PL-46 ghi nhận `mysqldump.exe` 8.0.46 trên Windows từ chối `--no-login-paths`. Nếu gói có trạng thái `FAILED`, dừng nâng cấp, kiểm tra phiên bản client rồi tạo và xác minh lại bản sao.

Tài khoản kết nối cần quyền đọc lược đồ, quyền `LOCK TABLES` trên bảng `tickets` và các quyền cần thiết cho `mysqldump` trên lược đồ sao lưu. Kết nối dump sử dụng cấu hình TLS của ứng dụng. [Quyền của mysqldump](https://dev.mysql.com/doc/refman/8.4/en/mysqldump.html)

Khi tạo gói, hệ thống giữ khóa đọc bảng `tickets` trong lúc xuất snapshot InnoDB và chép chứng từ đã tham chiếu. Gói `.mysql.zip` chứa `database.sql`, `manifest.json` và chứng từ trong `attachments/`. Tệp `.sha256` bên cạnh gói dùng để xác minh trên máy chủ. Dùng nút **Kiểm tra** trước khi tải gói. Nếu dump lỗi hoặc thiếu chứng từ, nhật ký và danh sách sao lưu ghi trạng thái `FAILED`. [Khóa đọc MySQL](https://dev.mysql.com/doc/refman/8.4/en/lock-tables.html)

### 5.2 Phục hồi CSDL và chứng từ

- **SQLite.** Giữ bản `.db`, cùng tệp kiểm tra và gói `.db.attachments.zip` đã tạo với nó, trong thư mục sao lưu. Bản cũ chỉ có `.db` vẫn phục hồi được nếu bảng phiếu trong bản sao không tham chiếu chứng từ. Khi chọn **Phục hồi**, ứng dụng giữ CSDL hiện tại dưới `pre_restore_*.db` và kho chứng từ hiện tại dưới thư mục `*.pre_restore_*` cạnh kho đang dùng.
- **MySQL.** Chuẩn bị lược đồ trống trên cùng MySQL Server và một đường dẫn đích trống bên ngoài kho đang phục vụ. Đặt `BLUEMOON_MYSQL_RESTORE_DATABASE`, `BLUEMOON_MYSQL_RESTORE_USER`, `BLUEMOON_MYSQL_RESTORE_PASSWORD` và `BLUEMOON_MYSQL_RESTORE_UPLOAD_DIR`. Chỉ cấp tài khoản phục hồi quyền cần thiết trên lược đồ đích. Đặt `BLUEMOON_MYSQL_CLIENT` nếu chương trình `mysql` không nằm trên `PATH`. Sau khi ứng dụng báo thành công, mở một phiên bản thử trỏ đến lược đồ và đường dẫn đã phục hồi. Dùng cùng `BLUEMOON_SECRET_KEY` với bản nguồn để đọc các trường đã mã hóa. [Nạp bản sao bằng MySQL Client](https://dev.mysql.com/doc/refman/8.4/en/reloading-sql-format-dumps.html)

Chạy một tiến trình Web trong lúc phục hồi. Ứng dụng chỉ bắt đầu khi không còn yêu cầu API hoặc sao lưu định kỳ đang chạy, rồi tạm chặn truy cập API đến khi CSDL và chứng từ khớp nhau. Giữ đích MySQL chưa được phục vụ cho đến khi phục hồi thành công.

## 6. Chạy lại bộ kiểm thử

Trong CMD tại `bluemoon-web`, sau khi đã cài phụ thuộc, chạy.

```bat
set "BLUEMOON_DB_BACKEND=sqlite"
.venv\Scripts\python.exe -B -m unittest discover -s tests -v
```

Mỗi đợt ghi phiên bản mã, cấu hình, bộ dữ liệu và kết quả. Đối chiếu ca kiểm thử với [05A](05A-test-cases.md) và kết quả chuẩn của đợt này với [05 – Kiểm thử](05-kiem-thu.md).

Để chạy thêm ca PL-02/PL-03 trên MySQL, thiết lập kết nối như §3.3 và đặt `BLUEMOON_TEST_MYSQL_DATABASE` thành tên một cơ sở dữ liệu **trống và dành riêng cho kiểm thử**, có tiền tố `bluemoon_test_`. Chạy cùng lệnh `unittest discover` ở trên, giữ `BLUEMOON_DB_BACKEND=sqlite` cho các ca SQLite. Ca MySQL chọn cơ sở dữ liệu thử riêng và để lại dữ liệu mẫu sau khi chạy.

Với ca PL-23, cấu hình `mysqldump` như §5.1 và đặt `BLUEMOON_TEST_BACKUP_MYSQL_DATABASE` thành một schema thử trống riêng có tiền tố `bluemoon_test_`. Chạy `python -m unittest discover -s tests -p test_backup_regression.py -v`.

Để chạy thêm ca PL-30 trên MySQL, đặt `BLUEMOON_TEST_RESTORE_SOURCE_MYSQL_DATABASE` và `BLUEMOON_TEST_RESTORE_MYSQL_DATABASE` thành hai lược đồ thử trống khác nhau có tiền tố `bluemoon_test_`. Đặt thêm `BLUEMOON_TEST_RESTORE_MYSQL_USER` và `BLUEMOON_TEST_RESTORE_MYSQL_PASSWORD` cho tài khoản chỉ dùng trên đích. Chạy cùng lệnh kiểm thử ở trên.

## 7. Tài liệu tham khảo

- [Mẫu hướng dẫn cài đặt của giảng viên](<../topic_and_references/references/05 - Kiem thu/Mau_Tai lieu huong dan cai dat.docx>) · [Hướng dẫn cài đặt của Nhóm 12, chương 6](<../topic_and_references/references/06 - Ket qua BTL cuoi cung/BAO_CAO_BTL.pdf>)
- [README dự án](../../README.md) · [Danh sách phụ thuộc](../../bluemoon-web/requirements.txt) · [Điểm chạy](../../bluemoon-web/run.py) · [Cấu hình dữ liệu](../../bluemoon-web/app/core/config.py)
