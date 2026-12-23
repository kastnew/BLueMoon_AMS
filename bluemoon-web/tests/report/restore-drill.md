# PL-42 · Diễn tập phục hồi dữ liệu và chứng từ

Ngày 23/12/2026, Hoàng Trọng Đức Anh chạy [bộ hồi quy sao lưu](../test_backup_regression.py) trên nhánh `work/ducanh/backup-evidence`, nền `main@7967afa`. **Đạt 7/7 bài trong 22,933 giây**, không bỏ qua bài nào. Phạm vi gồm DI-10, DO-08, TC-25, phần phục hồi của TC-27 và E2E-03 theo [đặc tả 05A](../../../plan_and_report/report/05A-test-cases.md).

## Kết quả đối chiếu H1201

Trên cả hai hệ quản trị, hóa đơn số 164 kỳ 11/2026 có giá trị 598.500 đ. Trước B1, cư dân tạo phiếu số 5 kèm tệp A và BQT ghi thu thêm 10.000 đ. Bài thử tải A qua API trước khi gọi bộ lập lịch tạo bản sao `AUTO`. B1 đạt `VERIFIED` khi tạo và khi gọi lại API xác minh.

| Dữ liệu | Tại B1 | Sau B1 trên nguồn | Sau phục hồi |
| --- | --- | --- | --- |
| Đã thu / còn nợ | 210.000 / 388.500 đ | 230.000 / 368.500 đ | 210.000 / 388.500 đ |
| Biên lai thu 10.000 đ | Đã xác nhận | Có | Đọc lại đúng giao dịch, hóa đơn và số tiền |
| Biên lai thu thêm 20.000 đ | Chưa có | Đã tạo | HTTP 404 |
| Phiếu số 5 và tệp A | Tải được | Có | Đúng hộ và tiêu đề. SHA-256 khớp bản tải trước B1 và manifest |
| Phiếu số 6 và tệp B | Chưa có | Tải được | Phiếu và tệp trả 404. Kho phục hồi không có tệp B |
| Căn `RESTORE-B1-LATE` | Chưa có | Tạo thành công | Tìm được 0 căn |

| Backend | Biên lai trước / sau B1 | SHA-256 tệp A trước và sau phục hồi |
| --- | --- | --- |
| MySQL | `BL-826EDD42` / `BL-78DAAF07` | `ad441896703601267a4b5b95c6dd47f43828d2432700c11b6ac6ccd223153bc4` |
| SQLite | `BL-5EB53C87` / `BL-B8B8EA61` | `095e4e1aafca9bcea3cc20dcbdffb2c26573f542a5d08c191c85afe2ac72a3c3` |

Hai tệp thử chứa chuỗi nhận diện backend khác nhau. Chỉ đối chiếu SHA-256 trong cùng một lượt.

## Thời gian và phạm vi

| Backend | Mốc B1 trong manifest (UTC) | Kiểm tra xong (UTC) | Phục hồi và kiểm tra |
| --- | --- | --- | --- |
| MySQL 8.4.7 | 04:39:39.007379 | 04:39:45.870309 | 2,830 giây |
| SQLite 3.53.2 | 04:39:48.636695 | 04:39:50.360457 | 0,732 giây |

Đo bằng `perf_counter()` từ khi gửi yêu cầu phục hồi hợp lệ trên MySQL hoặc khi cho phép SQLite tiếp tục sau bước thử khóa ghi. Dừng sau khi kiểm tra health, đăng nhập lại, đọc phiếu, tải tệp, tìm căn và đối chiếu hóa đơn, biên lai. Thời gian trên MySQL bao gồm mở lại ứng dụng với schema và kho tệp đích. SQLite phục hồi tại chỗ trong thư mục thử, giữ bản dự phòng trước khi chuyển dữ liệu. Đây là số đo cục bộ qua Starlette TestClient. Lượt này không đo gián đoạn dịch vụ thực tế hay theo dõi lịch sao lưu 24 giờ.

## Kiểm tra thất bại

- **MySQL** trả 400 khi checksum sai hoặc khi cắt mất nửa gói ZIP. Sau từng lần, `SHOW TABLES` không có dòng và thư mục đích trống. Khi có sẵn `existing.pdf`, ứng dụng từ chối phục hồi và giữ nguyên nội dung tệp. Giả lập lỗi ngay sau khi nạp SQL cũng trả 400 và đưa đích về trống. Gói gốc sau đó trả `RESTORED_AND_VERIFIED`. Nguồn vẫn tải được B.
- **SQLite** trả 400 khi checksum gói chứng từ sai hoặc khi giả lập lỗi chuyển CSDL. Tệp B vẫn tải được sau từng lỗi. Khi phục hồi đang giữ khóa, yêu cầu tạo phiếu nhận 503 và yêu cầu phục hồi thứ hai nhận 409.

## Chạy lại

1. Dùng Windows, Python 3.14.7 và phụ thuộc trong `bluemoon-web/requirements.txt`. Lượt đo dùng MySQL trên `127.0.0.1` với TLS bắt buộc. Chứng thư MySQL mặc định thiếu `Authority Key Identifier` nên Python từ chối kết nối lần đầu. Lượt đạt dùng CA thử và chứng thư máy chủ có địa chỉ IP phù hợp, bật xác minh CA và tên máy chủ.
2. Cấu hình kết nối theo [05B](../../../plan_and_report/report/05B-huong-dan-cai-dat.md). Trỏ `BLUEMOON_MYSQLDUMP` và `BLUEMOON_MYSQL_CLIENT` tới `mysqldump` và `mysql`. Dùng ba schema thử **trống, khác nhau** có tiền tố `bluemoon_test_`. Gán lần lượt vào `BLUEMOON_TEST_BACKUP_MYSQL_DATABASE`, `BLUEMOON_TEST_RESTORE_SOURCE_MYSQL_DATABASE` và `BLUEMOON_TEST_RESTORE_MYSQL_DATABASE`. Tài khoản ứng dụng dùng hai schema đầu. Đặt `BLUEMOON_TEST_RESTORE_MYSQL_USER` và `BLUEMOON_TEST_RESTORE_MYSQL_PASSWORD` cho tài khoản riêng chỉ quản lý schema đích.
3. Từ `bluemoon-web`, chạy `python -m unittest discover -s tests -p test_backup_regression.py -v`. Bài thử tạo kho chứng từ tạm và gọi bộ lập lịch trực tiếp để B1 đến hạn ngay. Đối chiếu hai dòng `[PL-42]` trong đầu ra. Mã biên lai và thời gian thay đổi theo lượt. Thiếu cấu hình MySQL sẽ làm các bài tương ứng bị bỏ qua.
