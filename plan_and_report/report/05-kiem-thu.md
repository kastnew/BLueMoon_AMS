# 05 – Tài liệu kiểm thử phần mềm

**Đại học Bách khoa Hà Nội · Viện Công nghệ thông tin và Truyền thông**  
**Học phần** IT3180 – Nhập môn Công nghệ phần mềm · **Học kỳ** 20261 · **Nhóm** 20  
**Đề tài** Xây dựng phần mềm quản lý và thu phí ở chung cư BlueMoon  
**Phiên bản** 1.0 · **Mốc kiểm thử** 15/12/2026 · **Mã nguồn sản phẩm** `2cc07a7`

## Mục lục

1. [Giới thiệu](#1-giới-thiệu)
2. [Kế hoạch kiểm thử](#2-kế-hoạch-kiểm-thử)
3. [Danh sách và đặc tả ca kiểm thử](#3-danh-sách-và-đặc-tả-ca-kiểm-thử)
4. [Tổng hợp kết quả kiểm thử](#4-tổng-hợp-kết-quả-kiểm-thử)
5. [Tài liệu bàn giao](#5-tài-liệu-bàn-giao)

## 1. Giới thiệu

### 1.1 Mục đích

Xác minh BlueMoon AMS theo bốn luồng của đề bài, kiểm tra tính nhất quán của số thu và dữ liệu cư trú, và cung cấp căn cứ lặp lại kết quả trên đúng phiên bản. Độ phủ đặc tả được tra ở ma trận UC–TC. Kết quả chạy được báo cáo theo từng đợt và môi trường.

### 1.2 Phạm vi

Phạm vi kiểm thử là ứng dụng Web của Nhóm 20. Đặc tả ca cho UC001–UC020 gồm tài khoản, cư trú, ticket, khoản thu, thanh toán, công nợ, báo cáo, thông báo và vận hành. Phí gửi xe và thu hộ thuộc V2. Bản nộp được nghiệm thu trên máy cục bộ với dữ liệu giả lập, bốn luồng đề bài, hồi quy SQLite/MySQL, đối chiếu số tiền, phân quyền, khởi động lại và diễn tập phục hồi. Mỗi lượt ghi rõ cấu hình, phạm vi và kết quả.

### 1.3 Thuật ngữ và trạng thái

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| TC / AT / SM | Ca đặc tả nghiệp vụ / nhóm hàm tích hợp tự động / ca smoke qua trình duyệt |
| Pass / Fail | Đầu ra quan sát khớp / lệch kết quả mong đợi trong phiên bản và môi trường đã chạy |
| Chưa chạy / Chờ điều kiện | Chưa có thực nghiệm / cần thêm môi trường hoặc bằng chứng |
| Fixture | Bộ dữ liệu tổng hợp có thể tái tạo trước mỗi ca |
| Hồi quy | Chạy lại ca sau khi sửa để kiểm tra lỗi cũ và các luồng có liên quan |

### 1.4 Nguồn tham khảo

- Nguồn yêu cầu và thiết kế. [SRS](02-phan-tich-yeu-cau.md) · [SDD](03-thiet-ke.md)
- Cấu trúc test plan, test case, tổng hợp kết quả và cách liên kết dữ liệu thử. [Mẫu kiểm thử](<../topic_and_references/references/05 - Kiem thu/Mau_Tai lieu kiem thu phan mem.docx>) · [Nhóm 12](<../topic_and_references/references/05 - Kiem thu/TaiLieu_KiemThu_BlueMoon_G12.docx>) · [Ví dụ Test Item](<../topic_and_references/references/05 - Kiem thu/Vi du01_U007_TestItem.xls>)

## 2. Kế hoạch kiểm thử

### 2.1 Mục tiêu và loại kiểm thử

| Loại | Mục đích | Cách kiểm tra |
| --- | --- | --- |
| Chức năng và tích hợp | Xác nhận điều kiện, quy tắc và hậu điều kiện của UC | Gọi route bằng Starlette TestClient, đối chiếu dữ liệu đọc lại và phản hồi HTTP |
| Giao diện và smoke | Xem người dùng có hoàn tất thao tác chính trên trình duyệt | Chạy Uvicorn loopback, dùng Chrome tách hồ sơ và dữ liệu tổng hợp |
| Phân quyền và bảo vệ dữ liệu | Xác nhận quyền, phạm vi hộ, phiên và dữ liệu trả ra | Dùng tài khoản mẫu cho từng vai trò, hai hộ độc lập và ca thu hồi phiên |
| Tiền và dữ liệu | Chống sai số, phát hành trùng, ghi nhận nhầm và thống kê lệch kỳ | So số tiền mẫu, trạng thái hóa đơn, biên lai, giao dịch và CSV |
| Phục hồi và hiệu năng | Kiểm tra phục hồi và thời gian thao tác ở quy mô mẫu | Đo các truy vấn và lập kỳ với 500 hộ bổ sung, diễn tập sao lưu trên DB tạm |
| Kiểm chéo và tương thích | Xác nhận thao tác và khả năng tái lập demo | Cài sạch, thao tác theo vai trò, ghi phản hồi và kiểm dữ liệu sau khi khởi động lại |

### 2.2 Môi trường và công cụ

| Thành phần | Cấu hình của đợt kiểm chứng |
| --- | --- |
| Hệ điều hành | Windows |
| Runtime | Python 3.12.9, SQLite 3.45.3 |
| Thư viện kiểm thử đã dùng | Starlette 1.10.0, Uvicorn 0.36.0, HTTPX 0.28.1 |
| Giao diện | Chrome headless, hồ sơ tạm, địa chỉ loopback, kích thước cửa sổ cấu hình 1440 × 1000 |
| Chạy tự động | `unittest` và Starlette TestClient, bản sao mã `2cc07a7`, DB tạm được seed riêng cho ca |
| Đo thời gian | `time.perf_counter()` trong ca quy mô 500 hộ. Thời gian toàn suite ghi theo tóm tắt của `unittest` |
| Các đích kiểm tra tiếp | MySQL 8.x cục bộ, chạy lại trên gói demo, kiểm chéo qua trình duyệt, diễn tập phục hồi vào đích riêng |

### 2.3 Dataset và dữ liệu vào/ra

Dữ liệu mẫu sinh từ `seed.py`, gồm căn, hộ, các vai trò, khoản bắt buộc, đợt tự nguyện, giao dịch và cư trú. Ca quy mô thêm 500 căn/hộ tách biệt. Bốn nhóm dữ liệu và kết quả chuẩn được trình bày trong 05A. Mỗi ca dùng dữ liệu thử riêng hoặc khởi tạo lại mẫu trước khi kiểm tra tổng tiền để không cộng các giao dịch của ca trước. [Dữ liệu seed](../../bluemoon-web/app/db/seed.py) · [Đặc tả ca và dữ liệu](05A-test-cases.md)

### 2.4 Kế hoạch thực hiện và trách nhiệm

| Mốc | Việc thực hiện | Trách nhiệm | Bằng chứng |
| --- | --- | --- | --- |
| Rà yêu cầu | Chốt phạm vi và kỳ vọng từng ca | Dũng cùng Nam, Đức Anh, Hiếu, Ngạn | Bảng UC–TC, dữ liệu vào/ra |
| Chạy trên phiên bản chốt | Tích hợp, smoke trình duyệt, đối soát báo cáo | QA điều phối. Chủ module kiểm tra lỗi thuộc phần việc | Phiên bản, lệnh chạy, kết quả và quan sát |
| Hiệu chỉnh | Sửa lỗi, bổ sung ca hồi quy và chạy lại | Chủ module và QA | Vấn đề, commit sửa, kết quả lần chạy mới |
| Nghiệm thu | Cài sạch, chạy bốn luồng, xác nhận giới hạn môi trường | PM, QA và đối tượng nghiệm thu | Biên bản khi có xác nhận |

### 2.5 Tiêu chí vào, ra và tạm dừng

- **Tiêu chí vào.** Có commit, schema, dữ liệu mẫu, vai trò thử và môi trường đã ghi phiên bản. Mỗi ca xác định điều kiện bắt đầu và kết quả mong đợi.
- **Tiêu chí ra.** Bốn luồng đề bài đạt từ giao diện/API tới dữ liệu. Phí, công nợ và tổng quỹ khớp fixture. Các lỗi ảnh hưởng số tiền, quyền truy cập hoặc khả năng khởi động phải được xử lý và có kết quả chạy lại trước khi xác nhận nghiệm thu toàn bộ.
- **Tạm dừng.** Ứng dụng không khởi động, dữ liệu kiểm thử bị lẫn giữa các ca hoặc đầu ra khác với bộ chuẩn mà chưa xác định nguồn. Khôi phục bản sao thử nghiệm trước khi tiếp tục.
- **Phạm vi môi trường.** Ghi backend, profile và dữ liệu mỗi lượt. Dùng kết quả MySQL và SQLite tương ứng khi xác nhận từng cấu hình. Lưu kết quả kiểm chéo trình duyệt trong mục 4.

## 3. Danh sách và đặc tả ca kiểm thử

| Nhóm TC | Đối tượng | Phạm vi |
| --- | --- | --- |
| TC-01–04 | Tài khoản | Đăng ký, duyệt, xác thực, khóa, hồ sơ và quyền |
| TC-05–08 | Cư trú | Căn/hộ/nhân khẩu, giới hạn theo hộ, lịch cư trú, CSV/Excel |
| TC-09–10 | Ticket | Gửi đề xuất, quyền xem chứng từ, xử lý và phát hiện hồ sơ đổi |
| TC-11–14 | Khoản thu | Danh mục và lịch sử giá, hiệu lực, điều chỉnh giữa kỳ, lập kỳ, chống trùng, tra cứu và biên lai |
| TC-15–19 | Thu và chốt | Chuyển khoản và gửi trùng, thu mặt, thu tự nguyện, ghi thu đồng thời, chốt sổ và thu bù |
| TC-20–22 | Báo cáo | Đối chiếu quỹ trên màn hình và hai CSV, báo cáo tài chính và hành chính |
| TC-23–25 | Hệ thống | Hiệu lực thông báo, nhật ký, sao lưu và phục hồi dữ liệu cùng chứng từ |
| TC-26–28 | Phi chức năng | Đối chiếu nhiều kỳ, hai phiên ghi thu, phục hồi, cài và kiểm chéo bản demo. HTTPS/MySQL TLS được kiểm theo profile sử dụng |

Mỗi ca có mã UC/NFR, bối cảnh, dữ liệu vào, các bước và kết quả mong đợi. Bằng chứng thực nghiệm và mức bao phủ ghi ở §4. [Đặc tả test case và dữ liệu vào/ra](05A-test-cases.md)

## 4. Tổng hợp kết quả kiểm thử

### 4.1 Kiểm thử tích hợp tự động

Lệnh từ thư mục `bluemoon-web` trên bản sao commit đã chốt.

```text
python -B -m unittest discover -s tests -v
Ran 9 tests in 11.689s
OK
```

| Mã | Hàm kiểm thử | Nghiệp vụ được thực thi | Kết quả |
| --- | --- | --- | --- |
| AT-01 | `test_uc001_to_uc004_auth_rbac_lockout_and_accounts` | Đăng ký chờ duyệt, trùng tên, khóa tài khoản, đổi mật khẩu, vai trò | Pass |
| AT-02 | `test_uc005_to_uc009_households_privacy_csv_and_maker_checker` | Phạm vi hộ, che CCCD cho thủ quỹ, nhập CSV, duyệt ticket, lưu hóa đơn lịch sử | Pass |
| AT-03 | `test_uc010_to_uc015_billing_decimal_transfer_reconcile_and_closing` | Tính tiền, chống lập trùng, chuyển khoản và đối soát, thu tự nguyện, chốt kỳ | Pass |
| AT-04 | `test_uc016_to_uc020_reports_notifications_audit_and_backup_restore` | Báo cáo, phạm vi báo cáo hành chính, CSV BOM, thông báo, nhật ký và khôi phục SQLite | Pass |
| AT-05 | `test_billing_range_debt_closing_guard_voters_missing_dob_noti_expiry_and_auto_backup` | Khoảng kỳ, xung đột khi chốt, ngày sinh thiếu, thông báo hết hạn và gọi tác vụ sao lưu tự động | Pass |
| AT-06 | `test_maker_checker_update_resident_conflict_detection_and_attachment` | Đề xuất có chứng từ, quyền đọc, đối chiếu hồ sơ và xử lý xung đột | Pass |
| AT-07 | `test_nfr_scale_500_households_performance` | Thêm 500 hộ mẫu, tìm hộ cuối ≤ 2 giây, lập kỳ ≥ 500 hộ ≤ 30 giây và API tài chính cho khoảng chọn ≤ 10 giây | Pass |
| AT-08 | `test_residence_overlap_extend_end_early_and_excel_import` | Khoảng ngày chồng lấn, gia hạn, kết thúc sớm, biểu mẫu và nhập Excel | Pass |
| AT-09 | `test_security_encryption_at_rest_session_revocation_and_generic_login` | Lưu trường nhạy cảm trên fixture, thông báo đăng nhập sai và thu hồi phiên | Pass |

Đợt chạy trên có **9/9 hàm tích hợp đạt**. Một hàm có thể chứa nhiều phép kiểm tra. Ca AT-07 chỉ kiểm tra ngưỡng trên bộ mẫu và một chuỗi thao tác tuần tự. Bộ seed chứa hóa đơn mẫu từ tháng 6 đến tháng 11/2026. Việc chọn khoảng báo cáo dài trong ca chưa thay thế phép đo trên dữ liệu phát sinh đủ năm năm. Môi trường ghi cảnh báo deprecation về HTTPX trong Starlette TestClient và vẫn chạy đạt. [Bộ kiểm thử API](../../bluemoon-web/tests/test_bluemoon_api.py) · [Bộ kiểm thử bổ sung và NFR](../../bluemoon-web/tests/test_srs_compliance_and_nfr.py)

#### PL-02 và PL-03 · 16/12/2026

Chạy `python -m unittest discover -s tests -v` trên bản thay đổi PL-02/PL-03 của nhánh `work/ducanh/db-compat`, nền `19c1219`. Môi trường dùng Windows, Python 3.14.7, PyMySQL 1.2.4, SQLite tạm và MySQL 8.4.7 trên localhost với cơ sở dữ liệu thử trống. Kết quả **11/11 đạt** trong 8,217 giây. [Ca kiểm thử PL-02/PL-03](../../bluemoon-web/tests/test_mysql_bootstrap.py)

- **PL-02:** Kiểm tra rollback toàn bộ dữ liệu khi seed lỗi, hai lượt khởi tạo MySQL đồng thời, khởi động lại giữ số bản ghi, đăng nhập mẫu và luồng sao lưu khởi tạo SQLite. MySQL có 5 tài khoản và 18 căn hộ sau khi seed, không tạo tệp hay bản ghi sao lưu SQLite.
- **PL-03:** API hộ, hóa đơn còn nợ và dashboard trả đúng tổng, tiền dạng chuỗi thập phân, ngày và thời gian dạng chuỗi. Ghi trùng mã căn trả HTTP 409 với `CONFLICT` trên cả hai DB và rollback bản ghi đã thêm trong cùng giao dịch.
- **Phạm vi TC-27:** Kết nối MySQL thử có bộ mã TLS. Việc xác thực CA/tên máy, HTTPS của bản triển khai, thu phí đồng thời và phục hồi cả DB lẫn chứng từ còn chờ kiểm thử trên môi trường bàn giao.

#### PL-09 · 18/12/2026

Chạy `python -m unittest discover -s tests -v` trên nhánh `work/ducanh/household-integrity`, nền `03cfe1d`. Windows, Python 3.14.7, SQLite tạm và MySQL 8.4.7 qua TLS trên localhost. **14/14 hàm đạt** trong 22,474 giây. [Ca hồi quy PL-09](../../bluemoon-web/tests/test_household_regression.py)

- **TC-05 và BR-02:** Từ chối mã căn trùng, tầng lẻ, diện tích không hợp lệ và hộ hoạt động tại căn đã ngừng sử dụng. Hai yêu cầu tạo và kích hoạt hộ đồng thời tại cùng căn chỉ có một yêu cầu thành công. Nhập tệp có hai hộ hoạt động cùng căn chỉ lưu một hộ hoạt động.
- **TC-05 và TC-06:** Từ chối chọn chủ hộ thuộc hộ khác hoặc chuyển chủ hộ hiện tại sang hộ khác. Ngừng sử dụng hộ có hóa đơn giữ hồ sơ và hóa đơn. Ngừng hộ cũ không làm căn đang có hộ mới thành căn trống. Sửa diện tích và ngừng sử dụng căn giữ nguyên hóa đơn đã phát hành. Bộ hồi quy UC005–UC009 cũng kiểm tra phạm vi hộ của cư dân và che CCCD khi thủ quỹ tra cứu.

Để chạy lại ca PL-09 trên MySQL, đặt `BLUEMOON_TEST_HOUSEHOLD_MYSQL_DATABASE` thành tên schema thử trống có tiền tố `bluemoon_test_` và cấu hình kết nối như [05B §3.3](05B-huong-dan-cai-dat.md#33-khởi-tạo-dữ-liệu-mẫu-trên-mysql-8x). Dùng schema riêng cho ca PL-02/PL-03 nếu chạy cùng lúc.

#### PL-10 · 18/12/2026

Chạy `python -m unittest discover -s tests -v` trên bản làm việc của nhánh `work/nam/finance-core`, nền `10168a8`. Môi trường Windows dùng Python 3.12.9, SQLite tạm và MySQL 8.4.7 qua TLS trên localhost với schema thử. Kết quả **20/20 hàm đạt** trong 25,334 giây. [Ca hồi quy TC-11](../../bluemoon-web/tests/test_billing_regression.py)

- Tạo phí theo diện tích và quỹ tự nguyện. Từ chối giá âm, ngày kết thúc trước ngày bắt đầu, giá nằm ngoài thời hạn và thao tác lên lịch từ tài khoản thủ quỹ.
- Mô phỏng thao tác lên lịch ngày 10/12/2026. `POST /api/fee-categories/{id}/prices` nhận `unit_price` và `start_date`. `GET` trả hai mốc: 7.000 đ/m² đến hết 15/12 và 8.000 đ/m² từ 16/12. Hóa đơn tháng 12 của H1201 giữ diện tích 85,50 m², đơn giá 7.000 đ/m² và số tiền 598.500 đ. Hệ thống từ chối sửa hồi tố giá và từ chối ngày hiệu lực làm thay đổi giá của kỳ đã phát hành.
- Tạo mốc giá ban đầu cho DB cũ trên cả hai hệ, khởi tạo lại giữ nguyên lịch sử và hóa đơn, khôi phục bản sao SQLite cũ có ngay lịch sử giá. Hai yêu cầu lên lịch cùng ngày tạo đúng một mức giá. Lỗi ghi mức giá mới giữ nguyên mốc cũ.
- TC-12 sẽ kiểm tra việc áp dụng giá theo kỳ khi xem trước và phát hành ở PL-17.

Để chạy ca MySQL của PL-10, đặt `BLUEMOON_TEST_BILLING_MYSQL_DATABASE` là tên schema thử trống có tiền tố `bluemoon_test_` và dùng cấu hình kết nối trong [05B §3.3](05B-huong-dan-cai-dat.md#33-khởi-tạo-dữ-liệu-mẫu-trên-mysql-8x).

#### PL-11 · 18/12/2026

Chạy `python -m unittest discover -s tests -v` trên bản làm việc `work/nam/finance-core`, nền `10168a8`, cùng commit PL-10 `8317e63`. Windows, Python 3.12.9, SQLite tạm và MySQL 8.4.7 qua TLS với schema thử riêng. **22/22 hàm đạt** trong 29,199 giây. [Ca hồi quy thu tại quầy](../../bluemoon-web/tests/test_billing_regression.py)

- **TC-16:** H1201 nộp 200.000 đ cho hóa đơn phí quản lý tháng 12 trị giá 598.500 đ. Biên lai đúng hộ, khoản phí và số tiền. Hóa đơn còn 398.500 đ với trạng thái `PARTIAL`. Thu đúng phần dư chuyển hóa đơn sang `PAID`.
- **TC-17, dữ liệu sai:** Trước khi sửa, yêu cầu ghi thu nhầm phí dịch vụ trả 201 và làm dư nợ giảm từ 398.500 đ xuống 198.500 đ. Sau khi sửa, sai hộ, sai phí, thiếu hoặc sai định dạng mã hóa đơn, số tiền không hợp lệ và số tiền vượt dư nợ trả 400. Hóa đơn, số giao dịch, nhật ký ghi thu, thông báo xác nhận và báo cáo tài chính giữ nguyên.
- **TC-18:** Quỹ tự nguyện nhận riêng 100.000 đ, giao dịch có `invoice_id` rỗng và công nợ phí quản lý giữ 398.500 đ. Yêu cầu gửi quỹ kèm hóa đơn bị từ chối trước khi ghi thu.
- Ca thu đồng thời của TC-17 thuộc PL-18.

Để chạy ca MySQL của PL-11, đặt `BLUEMOON_TEST_COLLECTION_MYSQL_DATABASE` là tên schema thử trống có tiền tố `bluemoon_test_` và dùng cấu hình kết nối trong [05B §3.3](05B-huong-dan-cai-dat.md#33-khởi-tạo-dữ-liệu-mẫu-trên-mysql-8x).

#### Kiểm thử tích hợp Sprint 1 D2 · 18/12/2026

Mốc code `main@6067ecd`. PL-07, PL-08, PL-10, PL-11, PL-12 và PL-13 lần lượt được tích hợp qua [PR #2](https://github.com/kastnew/BLueMoon_AMS/pull/2) · [PR #3](https://github.com/kastnew/BLueMoon_AMS/pull/3) · [PR #5](https://github.com/kastnew/BLueMoon_AMS/pull/5) · [PR #6](https://github.com/kastnew/BLueMoon_AMS/pull/6) · [PR #7](https://github.com/kastnew/BLueMoon_AMS/pull/7).

- **Hồi quy:** `python -m unittest discover -s tests -v` đạt **27/27 ca** trên Windows với Python 3.12.9, SQLite tạm và MySQL 8.4.7 qua TLS. GitHub Actions chạy job SQLite cho các PR tích hợp.
- **Xác thực và dữ liệu:** Kiểm tra thực tế logout trên MySQL tạo bản ghi thu hồi phiên. Hồi quy kiểm tra quan hệ căn–hộ–chủ hộ, lịch sử giá và ghi thu khớp hóa đơn. TC-20 xác nhận API/CSV một tháng và khoảng tương đương khớp tổng quỹ.
- **Trình duyệt Chrome:** Hai chế độ báo cáo tháng 11 khớp **2.450.000 đ**. Sau khi tải lại cùng kỳ bị lỗi mạng, nút xuất CSV tải lại bảng trước khi xuất khi kết nối trở lại. Hồ sơ hộ giữ từ khóa khi thử lại và hiển thị phù hợp cho BQT, thủ quỹ và cư dân.
- Tại mốc này, PL-17, PL-18 và PL-24 phụ trách giá khi phát hành, ghi thu đồng thời và đối soát lặp. Kết quả các lượt tiếp theo ghi theo SHA ở dưới.

#### PL-14 · 19/12/2026

Commit `21427cb` đã vào `main` qua PR #9 (`179b302`). Bộ hồi quy trên nền `179b302` xác minh đối tượng nhận ở hai hộ với các vai trò, mốc hiệu lực và thu hồi thông báo (TC-23), cùng tham số truy vấn ngày trên adapter MySQL. [Ca kiểm thử](../../bluemoon-web/tests/test_notification_regression.py)

#### PL-15 và PL-16 · 18/12/2026

Theo minh chứng Đức Anh ghi nhận tại `7394345` trên nhánh chờ duyệt.
Chạy `python -m unittest discover -s tests -v` trên nhánh `work/ducanh/residence-import`, nền `3696a62`, với Windows, Python 3.14.7, SQLite tạm và MySQL 8.4.7 qua TLS trên localhost. Hai ca hồi quy API PL-15/PL-16 và ca đọc ngày Excel đều đạt. [Ca kiểm thử](../../bluemoon-web/tests/test_household_regression.py)

Lượt chạy đầy đủ đạt **27/28**. Ca khôi phục bản sao SQLite của lịch sử đơn giá gặp `WinError 32` khi dọn tệp tạm trên Windows. Lượt chạy đầy đủ ở `3696a62` cũng gặp lỗi này. Chạy riêng ca khôi phục trên cả hai bản đều đạt.

- **PL-15 · TC-07:** Từ chối các khoảng tạm trú/tạm vắng giao nhau, kể cả khoảng đã kết thúc sớm và hai yêu cầu cùng gửi. Kiểm tra ngày gia hạn, ngày kết thúc, bộ lọc và CCCD trùng. Nhật ký lưu ngày cũ, ngày mới và lý do trong cùng giao dịch với hồ sơ.
- **PL-16 · TC-08:** CSV và XLSX cho cùng lỗi theo dòng. Xác nhận đọc lại dữ liệu, lưu dòng hợp lệ và ghi lịch sử. Lỗi ràng buộc ở dòng ghi thứ hai rollback dòng đầu và giữ nguyên số mục lịch sử, nhật ký nhập. Ngày trong ô Excel được kiểm tra với hai hệ ngày 1900 và 1904. [Hệ ngày trong Excel](https://support.microsoft.com/en-us/excel/date-systems-in-excel)

#### PL-17 · 19/12/2026

Commit `96b0913` trên `work/nam/finance-core` từ mốc nền `179b302`, Python 3.12.9, SQLite và MySQL 8.4.7 qua TLS cục bộ. Ca MySQL dùng schema thử riêng cấu hình qua `BLUEMOON_TEST_BILLING_PERIOD_MYSQL_DATABASE`.

- **PL-17, TC-12–14:** Khoản phí ngoài hiệu lực, ngừng hoạt động và quỹ tự nguyện được loại khỏi kỳ. Khi đơn giá tăng từ 7.000 lên 8.000 đ/m² giữa tháng 12, hóa đơn hộ H1201 dùng 7.000 đ/m² cho tháng 12 (**598.500 đ**) và 8.000 đ/m² cho tháng 1 (**684.000 đ**). Sau khi nộp 200.000 đ cho tháng 12, kỳ tháng 1 hiển thị phần nợ cũ **398.500 đ** riêng. Phát hành lại kỳ đã đủ hóa đơn trả 409 và giữ nguyên hóa đơn cùng đơn giá đã phát hành.
- **Chrome và Uvicorn trên SQLite mẫu:** Xem trước và phát hành theo đơn giá đúng kỳ. Đổi kỳ hoặc khoản thu sau khi tính thử yêu cầu tính lại trước khi phát hành.

#### PL-18 · 19/12/2026

Bộ hồi quy tích hợp PL-17 và PL-18 đạt **34/34 ca** trên Python 3.12.9 với SQLite và MySQL 8.4.7 qua TLS cục bộ. Ca MySQL của PL-18 dùng schema thử riêng cấu hình qua `BLUEMOON_TEST_PAYMENT_LOCK_MYSQL_DATABASE`.

- **PL-18, TC-17:** Hai yêu cầu dùng hai kết nối độc lập với thời gian xử lý chồng lấn. Với dư nợ ban đầu 398.500 đ, hai lượt 150.000 và 200.000 đ đều thành công, còn **48.500 đ** và có hai biên lai. Hai lượt 300.000 đ chỉ tạo một biên lai, yêu cầu còn lại trả 400 với dư nợ mới **98.500 đ**. Nếu lượt đầu thanh toán đủ, lượt sau trả 409 với dư nợ **0 đ**. Ca ghi thu tại quầy đồng thời với xác nhận chuyển khoản cũng giữ đúng dư nợ. Khi giao dịch gặp lỗi trước commit, hóa đơn, giao dịch, nhật ký và thông báo đều được hoàn tác.
- **Chrome và Uvicorn trên SQLite mẫu:** Pop-up chờ xuất hiện và nút xác nhận khóa trong lúc gửi. Khi phiên khác thu trước, hộp thoại hiển thị **98.500 đ** để thủ quỹ sửa số tiền rồi mở biên lai sau khi thu thành công. Khi phiên khác đã thanh toán đủ, giao diện hiển thị **0 đ** và khóa xác nhận của hóa đơn đó.
- **TC-27:** Đạt phần kiểm thu đồng thời trên MySQL cục bộ. Bằng chứng HTTPS và phục hồi chứng từ trên môi trường bàn giao sẽ được ghi khi kiểm thử cấu hình đó.
#### PL-22 · 19/12/2026

Trên nền `de9eb1b`, ca hồi quy PL-22 chạy trên SQLite và MySQL 8.4.7 qua TLS cục bộ đều đạt. Hai phiên BQT cùng duyệt một phiếu trả một HTTP 200 và một HTTP 409. CSDL ghi đúng một nhân khẩu mới, một thông báo và một mục nhật ký xử lý. Người gửi và BQT tải được chứng từ. Cư dân khác hộ và thủ quỹ nhận HTTP 403. Khi hồ sơ gốc đã đổi, chỉ xác nhận ghi đè bằng giá trị JSON `true` mới cho phép áp dụng. Hai ca Maker–Checker hiện có trên SQLite cũng đạt. [Ca hồi quy PL-22](../../bluemoon-web/tests/test_ticket_regression.py)

#### PL-23 · 19/12/2026

Trên nền `de9eb1b`, chạy `python -m unittest discover -s tests -p test_backup_regression.py -v` với SQLite và MySQL 8.4.7 qua TLS cục bộ, dùng `mysqldump` 8.4.7. Gói B1 chứa dump và chứng từ của phiếu trước B1. Phiếu sau B1 và tệp ngoài danh sách tham chiếu không có trong gói. Phiên thứ hai ghi bảng `tickets` trong lúc tạo B1 hết thời gian chờ khóa. [Ca kiểm thử PL-23](../../bluemoon-web/tests/test_backup_regression.py)

Ca xác minh từ chối gói thiếu chứng từ và gói có checksum thành viên sai. Ca thiếu chứng từ nguồn hoặc thiếu chương trình dump ghi `FAILED`. API SQLite tạo, kiểm tra và tải `.db` như trước. TC-25/27 được kiểm trong phạm vi tạo và xác minh gói. Phục hồi dữ liệu và chứng từ thuộc PL-30.

#### PL-24 · 20/12/2026

Kiểm thử trên nhánh `work/nam/transfer-idempotency`, nền `f3f0484`, Python 3.12.9, SQLite và MySQL 8.4.7 qua TLS cục bộ. Chạy `python -m unittest discover -s tests -v` với các schema thử độc lập, gồm `BLUEMOON_TEST_TRANSFER_MYSQL_DATABASE`. Tổng hợp **49 ca đạt**, bỏ qua một ca gói sao lưu MySQL do lượt chạy thiếu cấu hình schema và `mysqldump` thử. [Ca hồi quy PL-24](../../bluemoon-web/tests/test_billing_regression.py)

- Hai phiên cư dân gửi đồng thời cùng mã, khác chữ hoa thường và khoảng trắng. Một HTTP 201, một HTTP 409. Giao dịch chờ không đổi công nợ hoặc báo cáo và endpoint biên lai trả 409. Thu tại quầy bằng mã đang chờ cũng trả 409.
- Hai phiên thủ quỹ xác nhận cùng giao dịch. Một HTTP 200, một HTTP 409. Hóa đơn 598.500 đ đã nộp đúng 200.000 đ, còn 398.500 đ, có một biên lai, một nhật ký xác nhận và một thông báo thanh toán. Gửi lại mã đã xác nhận bị chặn.
- Khi từ chối và xác nhận đồng thời, phiên xử lý trước quyết định trạng thái. Mã của giao dịch bị từ chối được khai báo lại. Ngoại lệ sau ghi thông báo hoàn tác thay đổi trạng thái, công nợ và thông báo. Migration chạy lại được, dừng khi dữ liệu cũ có mã đang chờ hoặc đã xác nhận bị trùng và giữ nguyên dữ liệu giao dịch.
- Chrome headless dùng Uvicorn và SQLite mẫu. Đã kiểm nút gửi khóa và có phản hồi chờ, khoản đang chờ không hiện nút biên lai, sau khi thủ quỹ đối soát thì mở được biên lai và số dư là 398.500 đ. Kiểm tra cú pháp JavaScript bằng Node.js 24.14.1 đạt.

**Rà lại trên `main@daa7ee9` · 20/12/2026.** Commit code `0009d8e` và commit tài liệu `3ec656d` đã tích hợp qua `adfc0ea`. Hai ca `TransferIdempotencyTest` đạt trên SQLite và MySQL 8.4.7 qua TLS cục bộ. Đã xác minh một giao dịch và một biên lai khi đối soát thành công, không đổi số liệu khi còn chờ, hoàn tác cập nhật khi lỗi và chặn migration nếu dữ liệu cũ trùng. Bộ hồi quy trên main đạt 54 ca, bỏ qua một ca gói sao lưu MySQL vì máy thử thiếu `mysqldump`.

**Ca biên mở · OBS-09.** Trong một chuỗi gửi theo thứ tự, `PL24-é`, `pl24-É`, `PL24-E` trả 201/201/201 trên SQLite và 201/409/409 trên MySQL với collation mặc định. Mã 101 ký tự trả 201 trên SQLite và 500 trên MySQL. API chưa giới hạn độ dài theo cột MySQL `VARCHAR(100)`. Cần thống nhất tập ký tự và quy tắc chuẩn hóa mã trước khi chạy lại các biến thể này.

#### PL-30 · 20/12/2026

Trên nền `67e5744`, bốn ca `test_backup_regression.py` đạt với SQLite và MySQL 8.4.7 qua TLS cục bộ. Đích MySQL ở lược đồ riêng với tài khoản và kho chứng từ riêng. Ca SQLite dùng dữ liệu thử cô lập và lưu lại CSDL cùng kho chứng từ trước khi chuyển trạng thái. [Kiểm thử PL-30](../../bluemoon-web/tests/test_backup_regression.py)

Bộ hồi quy cấu hình SQLite đạt 47 ca trong 23,207 giây và bỏ qua 11 ca cần cấu hình MySQL riêng. Hai ca MySQL dành cho sao lưu và phục hồi đã được chạy và đạt trong lượt kiểm thử PL-30 ở trên. Ca phục hồi bản sao SQLite trước khi có lịch sử đơn giá đã đóng kết nối chuẩn bị dữ liệu trước khi xóa tệp tạm trên Windows.

- **DO-08, TC-25 và phần phục hồi của TC-27:** Sau B1, thêm một căn và phiếu có tệp B. Sau phục hồi, đăng nhập và đọc được hóa đơn. Phiếu B1 tải được tệp A có cùng SHA-256. Căn, phiếu và tệp sau B1 không xuất hiện ở đích. CSDL MySQL nguồn vẫn phục vụ dữ liệu hiện tại khi đích thử đã phục hồi xong.
- **Kiểm tra lỗi:** Từ chối checksum sai và đích MySQL đã có dữ liệu. Mô phỏng gián đoạn sau khi nạp MySQL và sau khi chuyển SQLite sang bản sao. Đã kiểm tra đích trở lại trạng thái ban đầu và API từ chối ghi trong lúc phục hồi.
- **Phạm vi còn lại tại mốc này** Thực hiện diễn tập phục hồi trên bản demo và ghi backend, bản sao, đích thử và kết quả ở PL-42.

#### PL-31 · 21/12/2026

Nhánh `work/nam/finance-ledger`, commit `212d2f7`, nền `67e5744`. Hai ca TC-19 trong `DebtClosingTest` đạt trên SQLite và MySQL 8.4.7 qua TLS cục bộ. Khoản chuyển phát sinh trước khi mở giao dịch chốt được phát hiện và trả 409. Hai phiên chốt cùng kỳ chỉ lưu một bản, ghi một audit và một nhắc nợ. Lỗi tại bước ghi audit hoàn tác bản chốt và nhắc nợ. MySQL giữ cùng một ảnh chụp khi một phiên khác ghi thu và gửi chuyển khoản giữa các truy vấn.

Với hóa đơn 598.500 đ, bản chốt giữ số đã thu **200.000 đ** và dư **398.500 đ**. Thu bù **100.000 đ** tạo biên lai và đưa số hiện hành về **300.000 đ đã thu**, **298.500 đ còn nợ**. Chrome/Uvicorn trên SQLite xác nhận đổi kỳ khóa nút chốt đến khi xem trước lại, sau đó chốt và thu bù thành công. [Ca kiểm thử](../../bluemoon-web/tests/test_billing_regression.py)

#### PL-32 · 21/12/2026

Kiểm đối chiếu ba phần CSV UTF-8 BOM với API theo TC-19–21. Đã so sánh nhãn kỳ, từng dòng phí bắt buộc, từng quỹ và từng dòng nợ hiện hành. Tháng 11 và khoảng 11–11 cùng cho tổng quỹ **2.450.000 đ**. Khoản ở đầu tháng 12 và khoản chờ trong tháng 11 được loại đúng theo bộ lọc. Kiểm báo cáo quỹ từ thiện hiển thị tổng thu đã xác nhận và ghi rõ nguồn chi chưa xác minh. API hành chính trả 403 cho thủ quỹ.

Sau thu bù, Chrome/Uvicorn trên SQLite cho thấy bản chốt còn **398.500 đ**, còn số hiện hành là **298.500 đ**. Tải CSV từ giao diện và đối chiếu cả hai bộ số. Ca TC-19 qua API/CSV được chạy lại trên SQLite và MySQL 8.4.7 qua TLS. Bộ hồi quy chạy **58 ca**, đạt **57 ca** và bỏ qua ca gói sao lưu MySQL vì máy thử thiếu `mysqldump`. [Kiểm thử báo cáo](../../bluemoon-web/tests/test_finance_reports.py)

Sau khi tích hợp PL-31 và PL-32 tại `main@c0eed58`, chạy lại 58 ca trên SQLite và MySQL 8.4.7 qua TLS cục bộ. 57 ca đạt, một ca sao lưu MySQL được bỏ qua vì máy thử thiếu `mysqldump`. Kiểm cú pháp JavaScript cho hai màn hình đạt.

#### Kiểm thử bản tích hợp PL-28 đến PL-33 · 21/12/2026

Trên `main@9fcaa1d`, chạy 63 ca SQLite và MySQL 8.4.7 qua TLS cục bộ. **61 ca đạt**, gồm ba ca audit của PL-28 và phục hồi cặp dữ liệu SQLite của PL-30. Hai ca gói sao lưu và phục hồi MySQL được bỏ qua tại máy chạy tích hợp vì thiếu công cụ dòng lệnh MySQL và cấu hình đích thử. Minh chứng MySQL đã chạy trên nhánh PL-30 được lưu ở mục tương ứng phía trên.

Kiểm Chrome/Uvicorn ở 1100×760 cho PL-33. Dashboard hiển thị đúng cho BQT, thủ quỹ và cư dân. Biểu đồ có trạng thái rỗng và trang tải lại được sau khi kết nối trở lại. Kiểm cú pháp `charts.js`, `dashboard.js`, `billing.js` và `reports.js` đạt.

#### PL-36 · 22/12/2026

**TC-22 đạt** trên nhánh `work/ducanh/residence-reports`, nền `main@8f18bea`. Trên Windows với Python 3.14, chạy [hồi quy hộ và cư trú](../../bluemoon-web/tests/test_household_regression.py) với SQLite tạm và schema MySQL 8.4.7 riêng qua TLS. Cả 3 bài đều đạt. Lượt chạy toàn bộ `python -m unittest discover -s tests` ở cấu hình mặc định đạt 51/63 bài, bỏ qua 12 bài.

- Ngày 15/06/2026, danh sách cử tri có người vừa tròn 18 tuổi. Người sinh ngày 16/06/2008 chỉ xuất hiện khi chuyển mốc sang 16/06/2026. Báo cáo tiêm phòng nhận cả hai biên 17 và 18 tuổi, loại tuổi 16 và 19. Cả hai báo cáo loại người đã chuyển đi và ghi cần xác minh nếu thiếu ngày sinh.
- Khoảng 01–30/06 lấy cả hồ sơ tạm trú kết thúc ngày 01/06 và tạm vắng bắt đầu ngày 30/06. Khoảng 02–29/06 loại cả hai. Lọc riêng ngày 01/07 chỉ còn hồ sơ tạm vắng của hộ thử.
- Với cả ba báo cáo, BQT tải CSV UTF-8 BOM có tên tệp đúng loại và ngày. Tám cột khớp từng dòng API, kể cả tên có dấu phẩy và ghi chú. Không có cột CCCD, điện thoại hay địa chỉ riêng. Ngày không tồn tại hoặc khoảng ngày, tuổi đảo ngược trả 400. Thủ quỹ nhận 403 khi xem và khi xuất.

#### Bản tích hợp PL-34 đến PL-36 · 22/12/2026

Mốc code `1c8b80d`. Trên Windows với Python 3.12, chạy `python -m unittest discover -s tests -v` với SQLite tạm và MySQL 8.4.7 qua TLS trên loopback. **64 ca đạt, 2 ca bỏ qua trong 66 ca**, 105,966 giây. Hai ca bỏ qua cần cấu hình schema/tài khoản riêng và client MySQL để diễn tập đóng gói hoặc phục hồi. Ca tạo và phục hồi gói SQLite đã chạy trong lượt này.

| Mã | Bằng chứng ở mốc tích hợp | Kết quả |
| --- | --- | --- |
| PL-34 · E2E-01, E2E-02 | Chạy lại qua HTTP với `run.py` và SQLite riêng. Đăng ký, duyệt, tạo khoản mới, phát hành và ghi thu H1201 cho **598.500 / 200.000 / 398.500 đ**. Hai bộ lọc tháng 11 trên API và CSV cho **2.450.000 đ**. Phiếu cư trú giữ nguyên chứng từ khi tải, chặn người ngoài hộ, báo 409 trước khi xác nhận ghi đè và xuất hiện trong báo cáo cử tri sau duyệt. Khởi động lại vẫn đọc được hóa đơn và số đã thu. | Pass qua API. Lượt HTTPS cục bộ của Dũng dùng SQLite, có ba mẫu probe. Lượt bấm trình duyệt trên gói nộp thuộc PL-40. [Minh chứng PL-34](../../bluemoon-web/tests/report/staging-e2e.md) |
| PL-35 · TC-25 | Hai lời gọi lịch đồng thời tạo đúng một bản tự động `VERIFIED`. Lỗi tạo gói ghi log UTC và cảnh báo. Nếu thư mục sao lưu không thể mở hoặc ghi tệp khóa lỗi, lịch giải phóng khóa và tạo được bản sao ở lượt gọi sau khi lỗi đã hết. | Pass ba ca scheduler trên SQLite. [Ca hồi quy](../../bluemoon-web/tests/test_backup_regression.py) |
| PL-36 · TC-22 | Chạy lại báo cáo cử tri, tiêm phòng, tạm trú/tạm vắng và xuất CSV trên hai backend. Kiểm tuổi biên, ngày sinh thiếu, khoảng ngày giao biên, tham số sai và quyền thủ quỹ. | Pass SQLite và MySQL 8.4.7. [Ca hồi quy](../../bluemoon-web/tests/test_household_regression.py) |

#### PL-37 · 22/12/2026

Nhánh `work/nam/finance-scale`, nền `main@1821150`. Windows, Python 3.12.9, SQLite tạm và MySQL 8.4.7 qua TLS trên loopback. Lượt `python -m unittest discover -s tests -v` có **65 ca đạt, 2 ca bỏ qua trong 67 ca**, 105,450 giây. Hai ca bỏ qua cần schema/tài khoản riêng cho đóng gói và phục hồi MySQL.

- Bổ sung `test_pl37_multi_period_demo_matches_independent_totals` trong `test_finance_reports.py`. Giữ 15 hộ demo, tạo khoản phí riêng 7.000 đ/m² và phát hành hai kỳ 12/2026, 01/2027, mỗi kỳ đúng 15 hóa đơn. Tổng diện tích mẫu 1.394,50 m² cho **9.761.500 đ/kỳ**, tổng hai kỳ **19.523.000 đ**. Các số chuẩn được định trước và đối chiếu với API cùng ba phần CSV.
- H1201 có hóa đơn **598.500 đ**, nộp **200.000 đ** còn **398.500 đ**. Sau khi chốt tháng 12 và thu bù **100.000 đ**, dòng H1201 còn **298.500 đ**. Tổng tháng 12 là **9.761.500 / 300.000 / 9.461.500 đ**. Bản chốt giữ **9.761.500 / 200.000 / 9.561.500 đ**. Báo cáo hai kỳ có **19.523.000 / 300.000 / 19.223.000 đ**, 30 dòng nợ. Tháng 1 vẫn chưa thu. Báo cáo tháng 11 giữ số chuẩn cũ.
- Chạy lại TC-17 trên SQLite và MySQL. Hai khoản **150.000 + 200.000 đ** từ dư nợ **398.500 đ** tạo hai biên lai, còn **48.500 đ**. Hai khoản **300.000 + 300.000 đ** chỉ ghi một khoản, còn **98.500 đ**. Các ca hoàn tác, thanh toán đủ từ phiên khác, đối soát lặp và chốt kỳ đều đạt.
- Chrome/Uvicorn với SQLite riêng xác nhận bản chốt một hộ còn **398.500 đ**, số hiện hành **298.500 đ** và CSV tải từ giao diện khớp hai bộ số. Bộ lọc tháng 11 và khoảng 11–11 cùng cho **2.450.000 đ** trên màn hình và CSV. Kiểm bấm trình duyệt dùng bộ một hộ để tách rõ số chốt và số hiện hành, bộ tự động mới giữ đầy đủ 15 hộ.
- Giữ yêu cầu ghi thu trên Chrome rồi thu ở phiên thứ hai. Hộp thoại hiện “Đang xử lý khoản thu”, khóa gửi, cập nhật dư nợ **98.500 đ** khi yêu cầu không còn phù hợp, cho nhập lại và mở biên lai sau khi thu đủ. Nếu phiên khác đã trả hết, hộp thoại hiển thị dư nợ **0 đ** và khóa xác nhận.

Phép đối chiếu hai kỳ mới chạy trên SQLite. Hành vi tranh chấp và bản chốt trên MySQL được xác minh bằng các ca hồi quy hiện có. Kết quả không phát hiện sai lệch cần sửa ở service hoặc giao diện trong phạm vi PL-37.

#### PL-40 · 22/12/2026 (kiểm thử phi chức năng & chuẩn bị biên bản kiểm chéo)

Mốc code `main@c390cee` (nhánh `work/dung/qa-staging`). Toàn bộ hạng mục phụ thuộc `PL-34`, `PL-35`, `PL-37`, `PL-38`, `PL-39` đã tích hợp vào `main`. Chi tiết đầy đủ ghi tại [báo cáo phi chức năng và biên bản kiểm chéo](../../bluemoon-web/tests/report/nonfunctional.md).

- **Bộ hồi quy báo cáo, NFR, tài chính, phân quyền và sao lưu (SQLite, Python `3.13.12`):** `python -B -m unittest tests.test_finance_reports tests.test_srs_compliance_and_nfr tests.test_finance_acceptance tests.test_access_acceptance tests.test_backup_regression -v` đạt **22/22 ca SQLite** (2 ca MySQL gói/phục hồi bỏ qua do thiếu cấu hình đích riêng).
- **TC-26 (`NFR-01`) trên `run.py` loopback (`15` hộ mẫu):** tìm hộ `H1201` mất **9,89 ms**, phát hành kỳ `2026-12` mất **25,61 ms**, báo cáo khoảng `2026-10`–`2026-12` mất **11,45 ms**. Ca 500 hộ (`DI-11`) trong `test_srs_compliance_and_nfr.py` đạt.
- **TC-28 (`NFR-06`) — E2E-01, Probe & khởi động lại (`http://127.0.0.1:59990`, SQLite cô lập):** `E2E-01` đạt (`H1201`: `598.500 / 200.000 / 398.500 đ`, biên lai `BL-1662E613`, CSV quỹ tháng 11 **`2.450.000 đ`**). Dừng và khởi động lại `run.py` với cùng DB giữ nguyên đúng `invoice_id=187`, `payment_id=180`, `receipt_code=BL-1662E613` và số dư `398.500 đ`. `availability_probe.py` đạt **3/3 mẫu (100%)**.
- **Phần còn chờ trước khi đóng `PL-40`:** Cần một thành viên khác chạy kiểm chéo `E2E-01` trực tiếp trên trình duyệt cho cả 3 vai trò (`ADMIN_BQT`, `THU_QUY`, `CU_DAN`) trên `main@c390cee` và điền mục 3 trong `nonfunctional.md`.

#### PL-42 · 23/12/2026

**Đạt 7/7 bài hồi quy sao lưu** trên Windows, Python 3.14.7, SQLite 3.53.2 và MySQL 8.4.7 qua TLS. Nhánh `work/ducanh/backup-evidence` dựa trên `main@7967afa`. Đã đối chiếu hướng dẫn cài lại của PL-41 tại `8246d65` trên nhánh riêng.

TC-25, phần phục hồi của TC-27 và E2E-03 đạt DO-08. Hóa đơn 164 của H1201 trở về dư nợ **388.500 đ**. Biên lai trước B1 và SHA-256 chứng từ A khớp. Căn, phiếu, tệp B và khoản thu sau B1 không xuất hiện trên đích. Gói MySQL bị cắt trả 400 và giữ đích trống. Phục hồi và kiểm tra qua API mất **2,830 giây trên MySQL** và **0,732 giây trên SQLite**. [Mốc UTC, mã biên lai, SHA-256 và cách chạy lại](../../bluemoon-web/tests/report/restore-drill.md).

#### PL-43 · 23/12/2026

Đối chiếu SDD 1.1 trên nhánh `work/nam/docs-finance-design`, nền `main@7967afa`, với `schema.sql`, `schema_mysql.sql`, API, Service, DAO và các ca tài chính. Bảng đặc tả có đủ 16 bảng của schema SQLite, gồm khóa ghép `fee_category_prices`. Đã rà hợp đồng lịch giá/chốt kỳ, phạm vi giao dịch, chuẩn hóa mã tham chiếu, backfill và cách báo cáo số chốt cùng dư hiện hành.

Render và kiểm trực quan ba SVG từ đúng khối Mermaid trong SDD gồm ERD nghiệp vụ, mô hình lớp và trình tự lập kỳ/thu. Kiểm XML, đường dẫn hình và liên kết tài liệu đạt. Các phần yêu cầu và thiết kế được giữ riêng với kết quả thực thi.

Trên Windows với Python 3.12.9, SQLite tạm và MySQL 8.4.7 qua TLS cục bộ, chạy `python -m unittest discover -s tests -p test_billing_regression.py -v` với các schema thử riêng. **16/16 ca đạt**, 24,336 giây, gồm giá theo kỳ, backfill lặp lại, phục hồi bản SQLite trước lịch sử giá, rollback, ghi thu đồng thời, đối soát lặp và chốt kỳ. Chạy riêng `test_finance_reports.py` trên SQLite, **2/2 ca đạt**, 0,984 giây, gồm số liệu hai kỳ và CSV. Các lượt này xác minh thiết kế tài chính, còn diễn tập phục hồi MySQL của PL-42 nằm trên nhánh riêng theo minh chứng tương ứng.

#### PL-46 · 23/12/2026 (rà hồi quy ứng viên trên MySQL 8.0.46 & cập nhật kết quả)

**Mốc ứng viên:** `main@b4da148` (nhánh `work/dung/qa-signoff`, đã tích hợp `PL-40`–`PL-45`). **Người thực hiện:** Lê Quang Dũng (`Dunghust-IT`). **Môi trường:** Windows, Python `3.13.12`, **MySQL 8.0.46** (`127.0.0.1:3306`, `BLUEMOON_MYSQL_SSL=1`, `BLUEMOON_MYSQL_SSL_VERIFY=0`, `dev` profile) cùng `mysql.exe` / `mysqldump.exe` Ver `8.0.46`. Các schema thử cô lập `bluemoon_test_*` được dọn sạch sau lượt chạy. Không lưu mật khẩu DB trong repo.

- **Bộ hồi quy đầy đủ (`python -B -m unittest discover -s tests -v`, cấu hình đủ 13 schema thử MySQL):** **65/67 ca đạt**, **2/67 ca thất bại** (`94,252` giây, `0` ca bỏ qua). Toàn bộ ca MySQL cho khởi tạo/API (`PL-02/03`), hộ/căn/chủ hộ (`PL-09`), cư trú/nhập lô (`PL-15/16`), báo cáo hành chính (`PL-36`), giá/lập kỳ/ghi thu/khóa tranh chấp/đối soát lặp/chốt sổ (`PL-10`, `PL-11`, `PL-17`, `PL-18`, `PL-24`, `PL-31`), ticket/chứng từ (`PL-22`), tích hợp đầu cuối (`PL-29`) và các ca SQLite/NFR/RBAC/tài chính đều **Pass**.
- **Hai ca Fail trên MySQL 8.0.46 (`test_backup_regression.py`, chạy lại riêng trên schema trống vẫn **5/7 Pass, 2/7 Fail**):** `test_mysql_package_and_failure_status` và `test_mysql_restores_into_empty_target` cùng trả `FAILED` / HTTP `500 BACKUP_FAILED`. Kiểm tra trực tiếp `mysqldump.exe` ghi nhận nguyên nhân: `mysqldump: [ERROR] unknown option '--no-login-paths'` (`EXIT=2`) do `app/services/mysql_backup.py` truyền cứng cờ `--no-login-paths` (chỉ có trên client MySQL 8.4, không tương thích `mysqldump.exe` 8.0.46 trên Windows). Đã ghi nhận thành **`OBS-15`** trong [issues.md](issues.md).
- **Chạy sống `run.py` trên MySQL 8.0.46 (`bluemoon_test_pl46_e2e`):** `E2E-01` **Pass** (`H1201`: `598.500 / 200.000 / 398.500 đ`, `issued_count=15`, biên lai `BL-F9570926`, quỹ tháng 11 API/CSV `2.450.000 đ`). `E2E-02` **Pass** (ticket `#5`, PDF `SHA-256` khớp, `Cache-Control: private, no-store`, chặn `403` hộ khác/thủ quỹ, xung đột `409` → `APPROVED`, báo cáo `CU_TRI` cập nhật). Khởi động lại giữ nguyên dữ liệu (`TC-28`). `availability_probe.py` đạt **3/3 mẫu (100%)**. Đo thời lượng `TC-26` (15 hộ): health lạnh `2.216,47 ms` (ấm `1,69–8,05 ms`), tìm `H1201` **`107,32 ms`**, phát hành `2026-12` **`195,18 ms`**, báo cáo `2026-10..2026-12` **`110,24 ms`**.
- **Chi tiết theo E2E và phi chức năng:** [staging-e2e.md](../../bluemoon-web/tests/report/staging-e2e.md#bổ-sung-lượt-chạy-ứng-viên-mysql-8046--pl-46) · [nonfunctional.md](../../bluemoon-web/tests/report/nonfunctional.md#5-bổ-sung-kiểm-chứng-mysql-8046--pl-46-mainb4da148).

| Nhóm ca | Trạng thái tại `main@b4da148` (lượt `PL-46`) | Người / Cấu hình / Minh chứng |
| --- | --- | --- |
| `TC-01`–`TC-10` | **Pass** | Dũng · SQLite & MySQL 8.0.46 (`test_auth_regression`, `test_access_acceptance`, `test_household_regression`, `test_ticket_regression`) |
| `TC-11`–`TC-19` | **Pass** | Dũng · SQLite & MySQL 8.0.46 (`test_billing_regression`, `test_finance_acceptance`) |
| `TC-20`–`TC-22` | **Pass** | Dũng · SQLite & MySQL 8.0.46 (`test_finance_reports`, `test_household_regression`, E2E MySQL CSV `2.450.000 đ`) |
| `TC-23`–`TC-24` | **Pass** | Dũng · SQLite & MySQL 8.0.46 (`test_notification_regression`, `test_audit_regression`, `test_mysql_integration`) |
| `TC-25`, `E2E-03` | **SQLite Pass · MySQL 8.0 Fail (`OBS-15`)** | Dũng · SQLite 5/5 đạt; MySQL 8.0.46 fail do `--no-login-paths`. Riêng MySQL 8.4.7 TLS đã đạt ở `PL-42` ([restore-drill.md](../../bluemoon-web/tests/report/restore-drill.md)). |
| `TC-26`, `E2E-01`, `E2E-02` | **Pass** | Dũng · `run.py` + MySQL 8.0.46 (`bluemoon_test_pl46_e2e`) & `test_srs_compliance_and_nfr` (`DI-11` 500 hộ) |
| `TC-27` | **Pass một phần (`OBS-15`)** | MySQL 8.0.46 đạt các luồng nghiệp vụ/tranh chấp; phần backup/restore fail trên client 8.0.46. Phần TLS xác minh CA trên MySQL 8.4.7 theo `PL-21`/`PL-42`. |
| `TC-28` | **Đạt API/khởi động lại · Chưa đủ kiểm chéo UI** | Dũng · Probe 3/3 và restart MySQL 8.0 đạt. Còn thiếu lượt bấm trình duyệt bởi thành viên khác (**`OBS-14`**). |
| `BM-01`–`BM-06` | `BM-01`–`BM-03`: **Đóng (Pass)** · `BM-04`: **Mở (`OBS-15`)** · `BM-05`: **Theo dõi** · `BM-06`: **Mở (`OBS-14`)** | Đối chiếu [issues.md](issues.md) |

#### PL-47 · 23/12/2026

Hoàng Trọng Đức Anh kiểm tra lược đồ bàn giao trên `work/ducanh/docs-schema-delivery`, nền `main@b4da148`. Môi trường Windows, Python 3.14.7, SQLite 3.53.2 và MySQL Server/Client 8.4.7 cục bộ qua TLS có xác minh CA và tên máy chủ. Dùng tệp, schema và thư mục chứng từ thử riêng.

| Phép kiểm | Kết quả trên cả hai hệ |
| --- | --- |
| Khởi tạo sạch và chạy lại | 16 bảng, 128 cột và 19 khóa ngoại. Có 5 tài khoản, 18 căn, 15 hộ, 32 nhân khẩu. Không phát sinh bản ghi khi khởi tạo lại |
| Đối chiếu [ERD và kiểu cột](03-thiet-ke.md#31-thiết-kế-cơ-sở-dữ-liệu) | Hai SVG gồm 10 và 8 thực thể, trùng 2 bảng. Hai khối Mermaid khớp 19 quan hệ, gồm 7 khóa ngoại có thể rỗng. Kiểu khóa con khớp khóa cha, không có dòng mồ côi. SQLite trả `ok` khi kiểm tra toàn vẹn |
| Nâng cấp từ 15 bảng | Giữ nguyên dữ liệu của cả 15 bảng, gồm 180 hóa đơn và 179 giao dịch. Hai phí bắt buộc có giá 6.000 và 7.000 đ/m² từ 01/01/2026, không tạo lịch sử cho quỹ tự nguyện. Chạy lại vẫn có 2 mốc giá |
| Kiểm tra sau nâng cấp | Tập tên cột, kiểu cột và khóa ngoại khớp bản cài sạch của từng hệ. Chỉ mục `uq_payments_active_reference` là duy nhất. Các truy vấn trong [05B §3.4–3.5](05B-huong-dan-cai-dat.md#34-nâng-cấp-cơ-sở-dữ-liệu-có-giao-dịch-chuyển-khoản) chạy đạt |

Để tái lập mẫu nâng cấp, dùng DDL tại `2cc07a7` trong đích trống. Với MySQL, chỉ dùng phần từ lệnh `CREATE TABLE` đầu tiên để tránh chuyển sang tên CSDL cố định của bản cũ. Nạp bộ mẫu hiện tại, bỏ qua riêng bước điền lịch sử giá lúc dựng mẫu 15 bảng. Trước khi nâng cấp, giữ bản sao tạm bằng SQLite Backup API hoặc `mysqldump` và ghi nhận từng dòng của 15 bảng. Chạy `init_db(seed_data=False)` rồi `init_db()`, đối chiếu dữ liệu sau mỗi lần. Các tệp thử được dọn sau khi kiểm tra.

**17/17 ca đạt**, không bỏ qua, trong 25,913 giây. Chạy hai ca [khởi tạo](../../bluemoon-web/tests/test_mysql_bootstrap.py), tám ca `FeePriceHistoryTest` và `TransferIdempotencyTest` trong [hồi quy tài chính](../../bluemoon-web/tests/test_billing_regression.py), bảy ca [sao lưu và phục hồi](../../bluemoon-web/tests/test_backup_regression.py). Đã kiểm cả trường hợp trùng tham chiếu, khôi phục dữ liệu và chứng từ trên đích cô lập.

**Giới hạn.** Lượt PL-46 tại [7a87b01](https://github.com/kastnew/BLueMoon_AMS/commit/7a87b01) ghi nhận hai ca sao lưu thất bại với client 8.0.46. PL-47 dùng client 8.4.7. Thử riêng SQLite 14 bảng tại `327b6cf` gặp lỗi `no such column: id_number_hash` khi tạo chỉ mục. Xem [nhật ký vấn đề](issues.md) trước khi xử lý dữ liệu cũ hơn mốc gốc.

#### Sửa lỗi sau rà soát OBS-18 đến OBS-24 · 25/12/2026

Kiểm tra trên nhánh `work/nam/closing-ticket-fixes`, nền `main@2378fdd`. Môi trường Linux, Python 3.13.13, SQLite 3.51.2, Google Chrome 156.0.8078.47. Chi tiết từng lỗi ở [nhật ký vấn đề](issues.md).

| Mã | Phép kiểm | Mã nguồn `2378fdd` | Sau khi sửa |
| --- | --- | --- | --- |
| OBS-18 | Khóa cùng một tài khoản hai lần | Lần hai không có cảnh báo | Mỗi lần khóa có một cảnh báo ghi thời điểm |
| OBS-19 | Tính thử và phát hành kỳ đã chốt | `200`, `201`, tạo thêm 15 hóa đơn trên bộ mẫu | `409`, số hóa đơn giữ nguyên |
| OBS-20 | Thu tiền mặt và chuyển khoản cho quỹ hết đợt hoặc chưa mở | `201` | `400`, không phát sinh giao dịch. Ngày đầu và ngày cuối đợt vẫn thu được |
| OBS-21 | Trang tổng quan của cư dân | Có thông báo hết hạn và chưa hiệu lực | Chỉ còn thông báo đang hiệu lực |
| OBS-22 | Cư dân bổ sung phiếu BQT trả lại | `404`, chưa có chức năng | `200`, phiếu về Chờ duyệt. Hộ khác nhận `403`, phiếu sai trạng thái nhận `409` |
| OBS-23 | Duyệt hoặc từ chối tài khoản không chờ duyệt | `200` | `409`, tài khoản giữ nguyên |
| OBS-24 | Gửi số tiền `NaN` tới API | `500` | `400`, trường `amount` |

**69 ca, 57 đạt, 12 bỏ qua** vì cần MySQL. Các phép kiểm mới nằm trong [test_billing_regression.py](../../bluemoon-web/tests/test_billing_regression.py), [test_ticket_regression.py](../../bluemoon-web/tests/test_ticket_regression.py), [test_auth_regression.py](../../bluemoon-web/tests/test_auth_regression.py) và [test_notification_regression.py](../../bluemoon-web/tests/test_notification_regression.py). Phần thu phí và ticket chạy thêm trên MySQL 8.4 trong CI của pull request.

Trên Chrome, cư dân gửi bổ sung kèm tệp và thấy phiếu về Chờ duyệt, danh sách quỹ không còn quỹ hết đợt, màn hình lập kỳ báo kỳ đã chốt. Trình duyệt không ghi nhận lỗi JavaScript.

### 4.2 Kiểm tra giao diện và đối soát số liệu

| Mã | Kịch bản trên SQLite demo | Kết quả quan sát | Đánh giá |
| --- | --- | --- | --- |
| SM-01 | Gửi đăng ký từ biểu mẫu khách | Hiển thị xác nhận gửi yêu cầu | Pass |
| SM-02 | Đăng nhập tài khoản BQT | Hiển thị menu quản trị gồm 9 mục | Pass |
| SM-03 | Chọn lập kỳ và xem trước | Có trạng thái kết quả từ API tính thử | Pass |
| SM-04 | Ghi nhận thu tiền mặt và xem biên lai | Trả 201, hiển thị biên lai ở trình duyệt | Pass |
| SM-05 | Mở màn hình báo cáo tài chính | Màn hình và bảng kết quả hiển thị. Tổng tiền được kiểm tra riêng ở SM-06 | Pass, phạm vi hiển thị |
| SM-06 | Đối chiếu quỹ tháng 11/2026 bằng bộ lọc một tháng và khoảng 11/2026–11/2026 | Lần lượt **3.250.000 đ** và **2.450.000 đ**. Chênh **800.000 đ** thuộc tháng 10 | **Fail, BM-01** |
| SM-07 | Tải CSV tài chính theo khoảng | Kiểu nội dung CSV và BOM UTF-8 đúng | Pass, phạm vi tải tệp |

Ca SM-03 chỉ xem trước. Phát hành hóa đơn được kiểm tra bởi AT-03. Ca SM-05 xác minh việc mở màn hình, còn tính đúng số liệu thuộc SM-06. Không quan sát lỗi JavaScript chưa xử lý trong lượt smoke đã hoàn thành.

#### Hồi quy PL-04 theo TC-20

Ngày 17/12/2026, kiểm thử nhánh `work/nam/report-month` từ `origin/main@19c1219` trên Windows với SQLite tạm. Ca TC-20 dùng dữ liệu mẫu và thêm một khoản đã xác nhận **120.000 đ** đúng 00:00 ngày 01/12 cùng một khoản **75.000 đ** chờ đối soát trong tháng 11.

| Bộ lọc | Tổng quỹ qua API và CSV sau sửa |
| --- | ---: |
| Tháng 11/2026 | 2.450.000 đ |
| Khoảng 11/2026–11/2026 | 2.450.000 đ |
| Khoảng 10/2026–11/2026 | 3.250.000 đ |
| Tháng 12/2026 | 120.000 đ |

Ca mới thất bại trên truy vấn cũ với **3.370.000 đ** khi chọn riêng tháng 11 trên bộ dữ liệu có khoản đầu tháng 12. Sau sửa, cả hai cách lọc tháng 11 khớp tổng tiền, số lượt đóng góp và số liệu phí bắt buộc. CSV giữ BOM UTF-8. Bộ `unittest discover` đạt **10/10 ca**. Đợt này xác minh API và CSV trên nhánh. [Ca hồi quy TC-20](../../bluemoon-web/tests/test_finance_reports.py)

#### Kiểm thử bổ sung PL-05 (17/12/2026 · nhánh `work/ngan/ui-core` trên nền `19c1219`, SQLite demo `127.0.0.1:8000`)

- **Hồi quy tự động:** `python -m unittest discover -s tests -v` đạt **9/9 ca** (`16.979s`).
- **Menu theo vai trò và chặn route ngoài quyền (TC-02):** `admin_bqt` hiển thị 9 mục; `thuquy` hiển thị 6 mục (ẩn `tickets`, `accounts`, `system`) và truy cập `#accounts` tự chuyển về `#dashboard`; `cudan1201` hiển thị 6 mục (ẩn `reports`, `accounts`, `system`) và truy cập `#reports` tự chuyển về `#dashboard`.
- **Chống lặp chuyển hướng 401:** hủy phiên máy chủ từ tab khác rồi mở `#billing` phát sinh 3 yêu cầu 401 đồng thời (`/api/invoices`, `/api/payments`, `/api/fee-categories`); SPA chuyển về `#auth-view` một lần với đúng **1** thông báo hết phiên, đăng nhập lại hoạt động bình thường.
- **Lỗi mạng và nút thử lại:** khi dừng máy chủ và chuyển sang `#billing`, màn hình hiển thị banner lỗi kết nối (`[data-error-type="network"]`) kèm nút `Thử lại`; sau khi khởi động lại máy chủ và nhấn `Thử lại`, `#billing` tải thành công với 0 lỗi console chưa xử lý.

#### Kiểm thử giao diện PL-13 theo TC-05–07 và 3 vai trò (18/12/2026 · nhánh `work/ngan/ui-core` trên nền `03cfe1d`, SQLite demo)

- **Hồi quy Python:** `python -m unittest discover -s tests -v` đạt **11/12 ca** (1 ca MySQL `test_mysql_bootstrap_and_api_contract` bỏ qua do chưa đặt `BLUEMOON_TEST_MYSQL_DATABASE`).
- **Khảo sát 3 vai trò và hiển thị CCCD (`http://127.0.0.1:8013/#households`, DB seed sạch, 0 lỗi console chưa xử lý):**
  - **Cư dân (`cudan1201`):** hiển thị khung hộ `H1201` (4 nhân khẩu, CCCD đầy đủ của hộ mình, nút `#res-req-change-btn`), không có tab quản trị.
  - **Thủ quỹ (`thuquy`):** chỉ có 4 tab tra cứu (ẩn `Nhập dữ liệu CSV`), banner chế độ chỉ xem theo Nghị định 13/2023/NĐ-CP, ẩn các nút thêm/sửa/ngừng; cột `Số CCCD (đã ẩn)` ở tab `Nhân khẩu` và modal `Chi tiết` hộ (`H0501`, `H1201`) hiển thị đúng CCCD đã che (`********5011`, `********0001`).
  - **BQT (`admin_bqt`):** hiển thị đủ 5 tab và các nút thao tác; tab `Nhân khẩu` hiển thị CCCD đầy đủ (12 số) đúng dữ liệu API.
- **Phân trang, trạng thái rỗng/tải và giữ bộ lọc khi thử lại (`admin_bqt`):**
  - **Phân trang:** trang 1 hiển thị 12/15 hộ (`1–12`), chuyển trang 2 hiển thị 3/15 hộ (`H2001`, `H2404`, `H3001`).
  - **Trạng thái rỗng có lọc:** nhập `KHONGTONGTAI999` hiển thị `[data-empty-state="households"][data-filtered="true"]` và nút `Xóa bộ lọc`; nhấn `Xóa bộ lọc` khôi phục 15 hộ.
  - **Giữ từ khóa/bộ lọc khi lỗi mạng và thử lại:** đặt `#hh-search = H12` và `#hh-status = ACTIVE`, dừng máy chủ và nhấn `Enter` để tải lại → hiển thị `[data-error-type="network"]` kèm `#hh-retry-btn`, giữ nguyên `H12` và `ACTIVE`; bật lại máy chủ và nhấn `Thử lại` → tải lại đúng 3 hộ (`H1201`, `H1202`, `H1205`). Các tab `Căn hộ` và `Tạm trú / Tạm vắng` tải ổn định.

#### Kiểm thử PL-19 theo TC-11–14 (19/12/2026 · nhánh `work/ngan/ui-billing` trên nền `59c7257`, SQLite demo)

- **Hồi quy Python:** `python -m unittest discover -s tests -v` đạt **27/28 ca không bỏ qua** (6 ca MySQL bỏ qua do chưa đặt biến schema thử). Ca `test_restore_sqlite_backup_created_before_price_history` gặp `WinError 32` khi dọn tệp tạm trong lượt chạy gộp trên Windows (đã ghi nhận tương tự ở PL-15/16); chạy riêng ca đó đạt **1/1** (`0.854s`).
- **Kiểm tra hợp đồng API & thành phần UI (`verify_pl19_api.py`, SQLite tạm):**
  - Tạo khoản thu mới `Phí bảo trì 2027` (`5.000 đ/m²`, hiệu lực từ `01/02/2027`) trả 201; lên lịch đổi giá `Phí quản lý chung cư` từ `7.000` → `8.000 đ/m²` từ `25/12/2026` lưu đủ 2 mốc (`01/01–24/12/2026` và từ `25/12/2026`).
  - Xem trước/phát hành `12/2026`: loại `Phí bảo trì 2027`, H1201 dùng `7.000 đ/m²` (**598.500 đ**, phát hành 30 HĐ, xem trước lại trả `count=0`, `skipped_existing=30`).
  - Xem trước/phát hành `01/2027`: H1201 dùng `8.000 đ/m²` (**684.000 đ**, phát hành 30 HĐ); xem trước `02/2027` đã bao gồm `Phí bảo trì 2027` (`5.000 đ/m²`, **427.500 đ**).
  - Bảng hóa đơn của BQT và cư dân (`cudan1201`) cùng giữ snapshot `12/2026 = 7.000 / 598.500`, `01/2027 = 8.000 / 684.000`; thủ quỹ (`thuquy`) đọc được lịch sử giá (200) và bị chặn khi lên lịch giá (403).
  - Tệp tĩnh `/static/js/views/billing.js` phục vụ đầy đủ thành phần UI PL-19 (`openFeePricesModal`, `iss-included-fees-table`, `iss-excluded-fees-box`, `iss-result-banner`, cột `Đơn giá (đ/m²)`).
- **Giới hạn kiểm thử trình duyệt:** subagent trình duyệt tự động chạm giới hạn quota (HTTP 429) nên chưa chụp/bấm thao tác trực tiếp bằng browser tool; máy chủ thử đang mở tại `http://127.0.0.1:8019` để người dùng kiểm tra giao diện thủ công khi duyệt PR.

#### Kiểm thử luồng thu nhanh và biên lai PL-25 theo TC-15–18 (20/12/2026 · nhánh `work/ngan/ui-billing` trên nền `f3f0484`, SQLite demo)

- **Hồi quy Python (`test_billing_regression` & `test_finance_acceptance`):** chạy **17 ca**: **12 ca đạt** (gồm `TC-11`, `TC-12`, `TC-16`, `TC-17`, `TC-20`, `test_sqlite_collection_atomicity`, `test_sqlite_counter_collection`), **4 ca MySQL bỏ qua**, **1 lỗi dọn tệp tạm Windows `WinError 32`** (`test_restore_sqlite_backup_created_before_price_history`, lỗi nền đã ghi nhận, chạy riêng đạt 1/1).
- **Kiểm tra hợp đồng API & tệp tĩnh (`verify_pl25_api.py`, SQLite tạm):**
  - **Chuyển khoản & đối soát:** cư dân gửi `POST /api/payments/transfer` tạo giao dịch `PENDING_RECONCILIATION` (201), gửi trùng mã tham chiếu trả **409**; Thủ quỹ xác nhận đối soát trả **200** (`CONFIRMED`), xác nhận lặp trả **409**.
  - **Thu nhanh tại quầy:** `POST /api/payments/record` thu đủ trả **201** (`CONFIRMED`), gửi lặp trả **409** kèm `details.remaining_amount=0.00`.
  - **UI khóa gửi, xử lý 409 & trạng thái biên lai (`billing.js`, `utils.js`):** phục vụ HTTP **200**, đủ các cơ chế khóa nút gửi khi đang xử lý (`quick-pay-form`, `data-rec-ok`/`data-rec-no`, `rej-tr-submit`, `res-tr-submit`), giữ nguyên dữ liệu nhập khi gặp `409`/lỗi, chỉ hiển thị nút xem/in biên lai (`#receipt-print-btn`) cho giao dịch `CONFIRMED`, ẩn nút in và gắn nhãn rõ cho khoản `PENDING_RECONCILIATION`/`REJECTED`, cân bằng ngoặc JS hợp lệ.
- **Lưu ý phụ thuộc & môi trường:** nhánh `PL-24` (`work/nam/transfer-idempotency`) đã được merge cùng đợt trên `main`; browser subagent vẫn chạm quota HTTP 429 nên chưa bấm trực tiếp Chrome.

#### Kiểm thử giao diện và hợp đồng API PL-26 theo TC-08–10 (19/12/2026 · nhánh `work/ngan/ui-tickets-import` trên nền `a291557`, SQLite demo)

- **Hồi quy Python:** `python -m unittest discover -s tests -v` chạy **42 ca**: **34 ca đạt**, **7 ca MySQL bỏ qua** (chưa đặt các biến schema thử MySQL cục bộ), **1 ca lỗi dọn tệp tạm Windows `WinError 32`** (`test_restore_sqlite_backup_created_before_price_history`, lỗi nền đã ghi nhận ở PL-15/16/19); chạy riêng ca đó đạt **1/1** (`1.299s`). Ca `test_ticket_workflow_sqlite` của PL-22 đạt.
- **Kiểm tra hợp đồng API & tệp tĩnh (`verify_pl26_api.py`, SQLite tạm):**
  - **Nhập liệu CSV/XLSX (`households.js`):** kiểm tra `POST /api/import/preview` và `POST /api/import/confirm` với dữ liệu trộn dòng hợp lệ và lỗi (`APARTMENT`): CSV 4 dòng (`valid_count=1`, `error_count=3`, `lines=[3,4,5]`), xác nhận lần đầu giữ nguyên mảng `errors` và `message`; xác nhận lặp lại trả HTTP **400** kèm `details.errors` (`error_count=4`). XLSX 2 dòng (`valid_count=1`, `error_count=1`, `line=3`) giữ đồng nhất lỗi ở cả bước xem trước lẫn xác nhận.
  - **Xung đột ticket và chứng từ (`tickets.js`):** gửi `UPDATE_HOUSEHOLD` kèm PDF, đổi SĐT hộ ở nền để tạo xung đột UC009 2b; `POST /api/tickets/{id}/process` với `force_overwrite: "true"` trả **400** (`field=force_overwrite`), với `force_overwrite: false` trả **409**, `GET /api/tickets/{id}` trả `has_conflict=true` và `diff_fields` đầy đủ `old_value`/`new_value`/`current_value`/`changed_since_submit`; gửi `force_overwrite: true` trả **200** (`status=APPROVED`), xử lý lặp trả **409**. Tải chứng từ trả `Cache-Control: private, no-store` cho BQT/hộ gửi và **403** cho `cudan1202`/`thuquy`.
  - **Tệp tĩnh & cân bằng cú pháp JS:** `/static/js/views/households.js` và `/static/js/views/tickets.js` phục vụ HTTP **200** đủ các thành phần UI mới (`data-import-state`, `data-import-errors`, `resetImportPreview`, `err.details`, `downloadTicketAttachment`, `renderTicketProposedHtml`, `data-ticket-diff`, `tk-reload-detail-btn`, `tk-force-wrap`, `Tải lại dữ liệu mới nhất`, `ticketsRequestSeq`, `tk-retry-btn`, `showConflictGuidance`, `reloadTicketDetail`), cân bằng ngoặc hợp lệ.
- **Giới hạn môi trường:** máy cục bộ không có `node` nên chưa chạy `node --check`; subagent trình duyệt tự động vẫn chạm giới hạn quota (HTTP 429) nên chưa kiểm thao tác bấm trực tiếp trên Chrome — cần kiểm tra trực quan khi duyệt PR.

#### Kiểm thử Dashboard và Biểu đồ PL-33 theo TC-14, TC-21 (21/12/2026 · nhánh `work/ngan/ui-reports` trên nền `67e5744`, SQLite demo)

- **Hồi quy Python:** đã chạy `python -m unittest discover -s tests -v` trước đó trên nền `f3f0484` (**39/48 ca đạt**, 8 ca MySQL bỏ qua, 1 lỗi dọn tệp tạm Windows `WinError 32` ở `test_restore_sqlite_backup_created_before_price_history` chạy riêng đạt `1/1`); sau khi đồng bộ lên `origin/main@67e5744`, `charts.js` và `dashboard.js` không có xung đột và kiểm tra hợp đồng API/tệp tĩnh đạt toàn bộ.
- **Kiểm tra hợp đồng API, dữ liệu rỗng & tệp tĩnh (`verify_pl33_api.py`, SQLite tạm):**
  - **3 vai trò trên dữ liệu mẫu:** `/api/reports/dashboard` trả HTTP **200** đúng phạm vi cho `admin_bqt`, `thuquy`, `cudan1201` (`H1201`).
  - **Dữ liệu rỗng (xóa toàn bộ `payments`, `invoices`, `tickets`, `notifications`):** tổng KPI về `"0.00"` / `0` / `0.0%`, `monthly_trend=[]`, `invoice_status={PAID:0, PARTIAL:0, UNPAID:0}`, `recent_payments=[]`, không phát sinh `NaN` hay ngoại lệ.
  - **Phân vai & biểu đồ (`dashboard.js`, `charts.js`):** phục vụ HTTP **200**, đủ hàm bảo vệ `NaN` (`safeNumber`, `safePercentText`, `toSafeNumber`), tên kỳ rõ (`formatPeriodLabel`, `data-period-label`, `formatAxisVnd`), tách phạm vi KPI & biểu đồ giữa BQT (`admin-queue`, `admin-demographics`) và Thủ quỹ (`treasurer-queue`, `treasurer-summary`, ẩn số `Ticket`/`TK chờ`/`Cảnh báo` ngoài quyền), giữ bộ lọc khoảng kỳ/trạng thái giao dịch (`dash-trend-window`, `dash-payment-status`, `dash-clear-pay-filter`), trạng thái rỗng/lỗi mạng/thử lại (`data-chart-empty`, `data-chart-zero`, `dash-retry-btn`), cân bằng ngoặc JS hợp lệ.
- **Giới hạn môi trường:** máy cục bộ không có `node`; browser subagent vẫn chạm giới hạn quota (HTTP 429) nên cần kiểm tra hiển thị trực tiếp ở chiều rộng demo trên Chrome khi duyệt PR.

#### Kiểm thử báo cáo chốt kỳ và bản in theo bộ lọc PL-38 theo TC-19–22 (22/12/2026 · nhánh `work/ngan/ui-reports` trên nền `1821150`, SQLite demo)

- **Hồi quy Python (`test_finance_reports` & `test_finance_acceptance`):** đạt **6/6 ca** (`12.749s`, gồm `TC-11`, `TC-12`, `TC-16`, `TC-17`, `TC-20`).
- **Kiểm tra hợp đồng API, chốt kỳ sau thu bù & bản in (`verify_pl38_api.py`, SQLite tạm):**
  - Chốt sổ `2026-11` (`POST /api/debt-closings/close` → 201), sau đó ghi thu bù `100.000 đ` (`POST /api/payments/record` → 201): `GET /api/reports/financial?billing_month=2026-11` giữ nguyên `closed_snapshots[0].total_remaining` tại thời điểm chốt trong khi `mandatory_remaining` giảm đúng `100.000 đ`, kèm `current_balance_label="Công nợ hiện hành"`, `closing_snapshot_label="Số liệu tại lúc chốt"` và `expense_note`.
  - Xuất CSV tài chính (`GET /api/reports/export?kind=FINANCIAL&billing_month=2026-11`) chứa đủ cả hai nhãn `Công nợ hiện hành`, `Số liệu tại lúc chốt` và ghi chú thiếu nguồn chi xác minh; `GET /api/reports/admin?report_type=QUY_TU_THIEN` trả `verified_expense=null` kèm `expense_note`.
  - Tệp tĩnh `/static/js/views/reports.js`, `/static/js/views/billing.js`, `/static/css/styles.css` phục vụ HTTP **200** đủ thành phần đồng bộ bộ lọc trước khi xuất CSV và trước khi in (`lastLoadedFilterKey`, `lastLoadedAdminKey`, `cls-print-btn`, `fin-print-meta`, `data-balance-section="live|closed"`, `data-closing-snapshot`, `data-closing-live`, `data-verified-expense`, `@media print`), cân bằng ngoặc JS hợp lệ.
- **Giới hạn môi trường:** máy cục bộ không có `node`; browser subagent vẫn chạm quota HTTP 429 nên cần kiểm tra trực tiếp bản in trên Chrome khi duyệt PR.

#### Kiểm thử giao diện sao lưu và phục hồi PL-39 theo TC-24–25 (22/12/2026 · nhánh `work/ngan/ui-system` trên nền `1821150`, SQLite demo)

- **Hồi quy Python (`test_backup_regression` & `test_audit_regression`):** đạt **8/8 ca chạy** (2 ca MySQL bỏ qua do chưa đặt schema thử MySQL cục bộ, tổng `5.881s`).
- **Kiểm tra hợp đồng API sao lưu/phục hồi & tệp tĩnh (`verify_pl39_api.py`, SQLite tạm):**
  - **Phân quyền:** `thuquy` và `cudan1201` gọi `/api/backups` hoặc `/api/audit-logs` bị chặn HTTP **403**.
  - **Vòng đời sao lưu & phục hồi:** `admin_bqt` tạo bản sao thủ công (`201`, `VERIFIED`, `exists_on_disk=true`), kiểm tra toàn vẹn (`200`, `VERIFIED`), tải gói (`200`), phục hồi (`200`, `status="RESTORED_AND_VERIFIED"`).
  - **Chặn gói hỏng / không báo thành công giả:** ghi hỏng tệp sao lưu trên đĩa → `POST /api/backups/{id}/verify` cập nhật `CORRUPTED` (200), `POST /api/backups/{id}/restore` trả HTTP **400**.
  - **Tệp tĩnh `system.js`:** phục vụ HTTP **200**, đủ thành phần hiển thị mốc toàn vẹn gần nhất (`bk-latest-verified`, `data-backup-summary`), cảnh báo gói thất bại/hỏng/thiếu tệp (`data-backup-warning`), banner kết quả thao tác theo trạng thái API (`bk-action-result`, `data-backup-action-state`), khóa nút tải/phục hồi với gói hỏng/thất bại, xác nhận phục hồi (`Xác nhận Phục hồi Cơ sở dữ liệu & Chứng từ`), tải gói qua `fetch` có bắt lỗi (`downloadBackupFile`), xử lý lỗi mạng/thử lại (`bk-retry-btn`, `au-retry-btn`), cân bằng ngoặc JS hợp lệ.
- **Giới hạn môi trường:** máy cục bộ không có `node`; browser subagent vẫn chạm quota HTTP 429 nên cần kiểm tra trực tiếp thao tác sao lưu/phục hồi trên Chrome khi duyệt PR.

#### Kiểm thử giao diện và CSV PL-12 theo TC-20–21 (17/12/2026 · nhánh `work/ngan/ui-reports` trên nền `03cfe1d`, SQLite demo)

- **Hồi quy Python:** `python -m unittest discover -s tests -v` đạt **11/12 ca** (1 ca MySQL `test_mysql_bootstrap_and_api_contract` bỏ qua do chưa đặt `BLUEMOON_TEST_MYSQL_DATABASE`, gồm ca `test_tc20_voluntary_contributions_follow_the_selected_months` đạt).
- **Đối chiếu màn hình và CSV trên trình duyệt (`http://127.0.0.1:8012/#reports`, tài khoản `thuquy`, DB seed sạch, 0 lỗi console chưa xử lý):**
  - **Chế độ một tháng (`2026-11`):** màn hình và tệp `bao_cao_tai_chinh_2026-11.csv` cùng cho phải thu bắt buộc **18.128.500 đ**, đã thu **11.490.000 đ**, còn nợ **6.638.500 đ** (15 dòng nợ) và tổng quỹ tự nguyện **2.450.000 đ**.
  - **Chế độ khoảng một tháng (`2026-11`–`2026-11`):** màn hình và tệp `bao_cao_tai_chinh_2026-11_to_2026-11.csv` khớp hoàn toàn với bộ lọc một tháng (**2.450.000 đ** quỹ tự nguyện và cùng các tổng bắt buộc).
  - **Chế độ khoảng nhiều tháng (`2026-10`–`2026-11`):** màn hình và tệp `bao_cao_tai_chinh_2026-10_to_2026-11.csv` cùng cho **36.257.000 đ** / **27.491.500 đ** / **8.765.500 đ** (19 dòng nợ) và quỹ tự nguyện **3.250.000 đ**.
  - **Khoảng đảo (`2026-12`–`2026-10`):** cả nút `Xem thống kê` và `Xuất CSV đầy đủ` đều báo lỗi `Từ kỳ không được sau Đến kỳ.` ở `#fin-filter-error` và không kích hoạt tải tệp.
  - **Trạng thái tải và lỗi mạng:** khi dừng máy chủ và nhấn `Xem thống kê`, vùng báo cáo hiển thị banner lỗi mạng (`[data-error-type="network"]`) kèm nút `Thử lại`; sau khi khởi động lại máy chủ và nhấn `Thử lại`, số liệu tháng 11 (`2.450.000 đ`) tải lại bình thường.

#### Phạm vi bằng chứng theo mã ca

| Ca đặc tả | Bằng chứng đã ghi nhận | Bước kiểm tiếp theo trên bản demo |
| --- | --- | --- |
| TC-01–10 | AT-01, AT-02, AT-06, AT-08, AT-09 và SM-01–02 bao phủ các luồng đăng ký, phiên, cư trú, nhập liệu và đề xuất | Các biến thể CRUD và bộ lọc chưa có phép đối chiếu đầy đủ ở từng bước |
| TC-11–14 | AT-03 xác nhận chặn sửa hồi tố đơn giá, số tiền xem trước và chặn phát hành lại. AT-05 xác nhận lọc khoảng kỳ. SM-03–04 xác nhận màn hình xem trước và mở biên lai | TC-11 đã đạt ở PL-10. PL-17 kiểm tra khoản hết hiệu lực, khoản bắt đầu ở kỳ sau và chọn giá khi điều chỉnh giữa kỳ |
| TC-15–18 | PL-11, PL-18 và PL-24 kiểm loại phí, số dư, thu đồng thời, mã trùng và đối soát lặp trên SQLite/MySQL | PL-37 chạy lại hai phiên trên cùng hóa đơn và đối chiếu biên lai trên bộ demo |
| TC-19 | PL-31 và PL-32 kiểm chốt khi có giao dịch chờ, chốt lại, thu bù, báo cáo/CSV trước và sau thu bù | PL-37 đối chiếu số chuẩn. PL-38 kiểm nhãn bản chốt và dư hiện hành trong bản in |
| TC-20–22 | Lỗi SM-06 ở mốc nền đã được sửa. PL-04/12/32/34 xác nhận lại quỹ và CSV. PL-36 xác nhận bộ lọc và quyền báo cáo hành chính | Đối chiếu UI, CSV, bản in và bộ lọc ở PL-37/38/40 |
| TC-23–25, E2E-03 | PL-28 kiểm nhật ký. PL-30 kiểm dữ liệu và chứng từ cùng điểm sao lưu. PL-35 kiểm lịch và cảnh báo. PL-39 kiểm phản hồi Web. PL-42 đạt DO-08 và từ chối gói lỗi | PL-42 chờ duyệt |
| TC-26–28, E2E-01/02 | AT-07 có số đo tuần tự 500 hộ. PL-34 chạy hai E2E trên SQLite. Bản tích hợp kiểm lại dữ liệu sau khi khởi động lại. PL-42 kiểm phục hồi trên MySQL và SQLite | PL-40 còn chờ kiểm chéo trên trình duyệt. PL-46/49 chốt kết quả theo SHA |

### 4.3 Danh sách vấn đề và điều kiện nghiệm thu còn lại

| Mã | Mô tả | Căn cứ và mức ưu tiên | Hành động và tiêu chí đóng |
| --- | --- | --- | --- |
| BM-01 | Thống kê quỹ và xuất CSV sai kỳ ở mốc nền | PL-04/12/32 đã tích hợp. PL-34 chạy lại TC-20 đạt qua E2E | Đối chiếu thêm trên bộ demo của PL-37 |
| BM-02 | Lưu giá và lập kỳ theo ngày hiệu lực | PL-10 và PL-17 đã tích hợp. TC-11–14 đạt trên SQLite và MySQL theo §4.1 | Giữ ca hồi quy khi thay đổi giá hoặc lập kỳ |
| BM-03 | Giao dịch ghi sai khoản phí so với hóa đơn | PL-11 đã tích hợp. TC-16, TC-17 phần dữ liệu sai và TC-18 đạt | Ca đồng thời của PL-18 theo TC-17 và phần tương ứng của TC-27 đã đạt cục bộ |
| BM-04 | Xác minh tái lập MySQL, sao lưu và phục hồi trên cấu hình dùng khi nộp | PL-30 và PL-42 đã phục hồi dữ liệu và chứng từ trên đích MySQL riêng. PL-42 kiểm thêm hóa đơn và biên lai | Đối chiếu cấu hình đã kiểm với gói nộp khi chốt SHA |
| BM-05 | Chưa có dữ liệu chi quỹ đã xác minh | Ghi nhận nghiệp vụ, UC016 | Giữ ghi chú nguồn chi. Bổ sung khi BQT cung cấp chứng từ thích hợp |
| BM-06 | Hoàn tất đối chiếu tài chính, kiểm chéo và bàn giao demo cục bộ | PL-34 đã chạy E2E qua API. TC-28 trên gói nộp còn chờ | Dùng tiêu chí TC-26–28 trong 05A. Ghi thao tác, cấu hình, minh chứng và phần còn thiếu ở PL-37/40/41/42/46/49 |

Mốc tích hợp đến PL-36 đã chạy lại hai E2E, xử lý lỗi SM-06 ở mốc nền và có hồi quy SQLite/MySQL. Kết luận nghiệm thu toàn bộ được chốt theo kết quả cài, kiểm chéo và phục hồi trên bản demo nộp. Các vấn đề còn mở theo [nhật ký vấn đề](issues.md).

## 5. Tài liệu bàn giao

- [05A – Đặc tả test case và dữ liệu vào/ra](05A-test-cases.md)
- [05B – Hướng dẫn cài đặt và vận hành demo](05B-huong-dan-cai-dat.md)
- [01 – Kế hoạch và rủi ro dự án](01-tai-lieu-du-an.md) · [02 – Ma trận truy vết](02-phan-tich-yeu-cau.md) · [03 – Thiết kế hệ thống](03-thiet-ke.md)
