# 05A – Đặc tả test case và dữ liệu kiểm thử

**IT3180 · Học kỳ 20261 · Nhóm 20 · BlueMoon AMS**  
**Tài liệu đi kèm mục 05** · **Mã nguồn đối chiếu** `2cc07a7`

[Kế hoạch và kết quả](05-kiem-thu.md) · [Yêu cầu và quy tắc nghiệp vụ](02-phan-tich-yeu-cau.md)

## 1. Thiết lập mẫu và quy ước

Khởi tạo SQLite riêng cho mỗi ca hoặc nhóm ca liên hoàn. `admin_bqt`, `thuquy`, `cudan1201` và `cudan1202` là tài khoản mẫu. Dùng kịch bản hoặc fixture mới khi cần kiểm tra quyền trên hai hộ, các khoảng tháng, bản chốt và phục hồi. Ngày và số tiền dưới đây là dữ liệu kiểm thử. Các bản ghi có mô tả “tạo thêm” được nhập riêng trong lần chạy tương ứng.

### 1.1 Dữ liệu đầu vào

| ID | Đối tượng | Đầu vào và bối cảnh |
| --- | --- | --- |
| DI-01 | Tài khoản | BQT và thủ quỹ mẫu ở trạng thái hoạt động, cư dân hộ H1201 và H1202. Tên đăng ký mới `nhom20_qa` dùng mật khẩu mạnh và xác nhận khớp |
| DI-02 | Căn hộ | Hộ H1201, căn 1201, diện tích 85,50 m². Thêm căn thử bằng mã mới, tầng hợp lệ và diện tích dương. Ca sai dùng mã trùng hoặc diện tích bằng 0 |
| DI-03 | Cư trú | Với cùng nhân khẩu, lập hồ sơ từ 05–15/12/2026. Thử khoảng trùng 10–18/12, gia hạn đến 20/12 và kết thúc sớm theo ngày hợp lệ |
| DI-04 | Lô nhập | Một dòng căn mới hợp lệ, một dòng sai tầng hoặc trùng mã. Dùng mẫu CSV và .xlsx tương ứng với loại dữ liệu |
| DI-05 | Lập kỳ | Phí quản lý 7.000 đ/m². Kỳ chưa phát hành ở bộ dữ liệu mới, ví dụ 12/2026. Kiểm tra thêm loại có ngày bắt đầu sau kỳ chọn |
| DI-06 | Thanh toán | Hóa đơn 598.500 đ, ghi 200.000 đ. Ca quá số dư thử 398.501 đ sau lần thu trên. Thử khoản quỹ 100.000 đ ở một ca riêng |
| DI-07 | Thống kê | Từ seed sạch, các đóng góp tháng 11/2026 là 300.000, 200.000, 1.000.000, 200.000, 250.000 và 500.000 đ. Tháng 10 có 300.000 và 500.000 đ |
| DI-08 | Báo cáo cư trú | Nhân khẩu đủ 18 tuổi đúng ngày mốc, người chưa đủ 18, người thiếu ngày sinh. Tạo dữ liệu riêng nếu seed không có ca biên mong muốn |
| DI-09 | Ticket | H1201 đề nghị sửa hồ sơ, tệp thử PDF hợp lệ. BQT cập nhật cùng trường sau lúc gửi để kiểm tra xung đột |
| DI-10 | Phục hồi | DB seed sạch, bản sao lưu đã kiểm tra, sau đó thêm căn thử chưa có trong bản sao |
| DI-11 | Hiệu năng | Thêm 500 căn và 500 hộ hoạt động, mã từ `HS0001` đến `HS0500`, diện tích 80 m² |

### 1.2 Dữ liệu đầu ra chuẩn

| ID | Đầu ra | Phép đối chiếu |
| --- | --- | --- |
| DO-01 | Trạng thái sau đăng ký và phê duyệt | `PENDING` → `ACTIVE`, menu theo quyền và hộ |
| DO-02 | Phí quản lý căn 1201 | 85,50 × 7.000 = **598.500 đ**, tương ứng chuỗi tiền `598500.00` |
| DO-03 | Thu một phần | Sau khi xác nhận 200.000 đ, số đã thu **200.000 đ**, còn **398.500 đ**, trạng thái `PARTIAL` |
| DO-04 | Tổng quỹ tháng 11/2026 | **2.450.000 đ**. Tổng riêng tháng 10 là **800.000 đ** |
| DO-05 | CSV tài chính | UTF-8 BOM, nhãn kỳ đúng, có phần phí bắt buộc, quỹ tự nguyện và hộ còn nợ |
| DO-06 | Lô nhập mẫu | Phản hồi ghi số dòng hợp lệ và lỗi. Xác nhận nhập tạo đúng bản ghi hợp lệ và một mục lịch sử nhập |
| DO-07 | Báo cáo cư trú/cử tri | Người đủ tuổi xuất hiện, người thiếu ngày sinh được đánh dấu cần xác minh, trường nhạy cảm được che khi loại báo cáo yêu cầu |
| DO-08 | Bản sao lưu | Bản sao được kiểm tra toàn vẹn. Sau phục hồi, DB trở về trạng thái đã sao lưu |

Nguồn đối chiếu dữ liệu mẫu và phép tính. [Seed SQLite](../../bluemoon-web/app/db/seed.py) · [Bộ test nghiệp vụ](../../bluemoon-web/tests/test_bluemoon_api.py)

## 2. Đặc tả ca chức năng

| Mã / use case | Bối cảnh và dữ liệu | Các bước kiểm thử | Kết quả mong đợi | Kết quả liên quan tại mốc hồ sơ |
| --- | --- | --- | --- | --- |
| TC-01 · UC001 | Khách, DI-01 | 1. Gửi đăng ký. 2. Thử đăng nhập trước duyệt. 3. Thử gửi lại cùng tên | Đăng ký nhận 201 và chờ duyệt. Phiên trước duyệt bị từ chối. Trùng tên trả 409 | AT-01, SM-01 |
| TC-02 · UC002 | Tài khoản hoạt động | 1. Thử đăng nhập đúng. 2. Với tài khoản thử khác, thử sai liên tiếp 5 lần. 3. Thử đúng sau khi bị khóa. 4. Kiểm tra cảnh báo với BQT | Đăng nhập đúng tạo phiên. Tài khoản sai đủ ngưỡng bị khóa và có vết cảnh báo | AT-01, SM-02 |
| TC-03 · UC003 | Tài khoản có hai phiên thử | 1. Sửa liên hệ. 2. Thử mật khẩu mới yếu. 3. Đổi sang mật khẩu hợp lệ. 4. Kiểm tra phiên hiện tại và phiên trước đó | Lưu liên hệ hợp lệ, từ chối mật khẩu yếu. Phiên được cấp lại và phiên cũ hết hiệu lực | AT-01, AT-09 |
| TC-04 · UC004 | BQT, hồ sơ đang `PENDING` | 1. Duyệt và gán vai trò/hộ. 2. Đăng nhập bằng tài khoản đã duyệt. 3. Kiểm tra ràng buộc giữ BQT hoạt động cuối | DO-01. Chặn thao tác làm mất BQT hoạt động cuối | AT-01 |
| TC-05 · UC005 | BQT, DI-02 | 1. Thêm căn và hộ thử. 2. Thử tạo dữ liệu trùng hoặc diện tích không hợp lệ. 3. Đổi diện tích căn đã lập kỳ và đọc lại hóa đơn cũ | Hồ sơ hợp lệ được lưu, lỗi đầu vào được báo. Hóa đơn cũ giữ diện tích và giá trị đã ghi | AT-02 kiểm tra giữ số tiền cũ. Các biến thể dữ liệu là ca kiểm tra trước bàn giao |
| TC-06 · UC006 | Hai cư dân, BQT và thủ quỹ ở DI-01 | 1. Cư dân xem hộ mình. 2. Kiểm tra quyền đọc hộ khác. 3. Thủ quỹ tra cứu nhân khẩu hộ để thu phí | Cư dân chỉ thấy hộ mình. Yêu cầu ngoài phạm vi bị từ chối. CCCD được che ở chi tiết thủ quỹ | AT-02 |
| TC-07 · UC005–006 | BQT và DI-03 | 1. Tạo hồ sơ hợp lệ. 2. Tạo khoảng trùng. 3. Gia hạn. 4. Kết thúc sớm. 5. Rà bộ lọc | Lưu đúng lịch, báo xung đột khi trùng, cập nhật mốc thời gian và trạng thái | AT-08 |
| TC-08 · UC007 | BQT, lô DI-04 | 1. Tải mẫu. 2. Xem trước hai dòng. 3. Xác nhận. 4. Kiểm lịch sử nhập | DO-06 cho CSV. Biểu mẫu và nhập .xlsx đọc được tiêu đề/dữ liệu mẫu | AT-02, AT-08 |
| TC-09 · UC008 | Hai hộ thử và DI-09 | 1. Cư dân gửi đề xuất và tệp. 2. Kiểm tra trạng thái và dữ liệu hộ. 3. Kiểm tra quyền người gửi/khác hộ đối với chứng từ | Ticket chờ, hồ sơ gốc giữ nguyên trước duyệt, chứng từ chỉ đọc trong phạm vi quyền | AT-02, AT-06 |
| TC-10 · UC009 | Ticket chờ, BQT và DI-09 | 1. Mở bảng đối chiếu. 2. Cập nhật hồ sơ gốc sau khi gửi. 3. Kiểm tra xung đột. 4. Chọn cách xử lý được xác nhận | Phát hiện chênh lệch hồ sơ, chỉ áp dụng khi quyết định hợp lệ, lưu audit và kết quả | AT-02, AT-06 |
| TC-11 · UC010 | BQT và khoản phí đã có hóa đơn | 1. Tạo khoản bắt buộc và quỹ. 2. Kiểm tra thông tin ngày/đơn giá. 3. Thử đổi đơn giá của khoản đã phát hành | Lưu danh mục hợp lệ, chặn dữ liệu sai và khóa sửa hồi tố đơn giá | AT-03 kiểm tra chặn đổi đơn giá đã phát hành |
| TC-12 · UC011 | DI-02 và DI-05 | 1. Xem trước theo kỳ. 2. Đối chiếu DO-02. 3. Thêm phí bắt đầu sau kỳ chọn. 4. Kiểm tra phí tương lai có bị đưa vào kỳ hay không | Phí hợp lệ cho 598.500 đ. Phí chưa hiệu lực bị loại khỏi kỳ xét | Phép tính đạt theo AT-03. Nhánh hiệu lực cần chạy hồi quy sau BM-02 |
| TC-13 · UC011 | Kỳ và danh mục chưa có hóa đơn | 1. Phát hành. 2. Kiểm tra dữ liệu hóa đơn. 3. Phát hành lại cùng kỳ và loại phí | 201 lần đầu. Cùng hộ/loại/kỳ có một hóa đơn. Lần phát hành lại đã đủ trả 409 | AT-03. SM-03 kiểm tra riêng màn hình xem trước |
| TC-14 · UC012 | Cư dân có hóa đơn nhiều kỳ | 1. Lọc khoảng kỳ. 2. Xem số đã nộp và còn lại. 3. Mở biên lai giao dịch đã xác nhận | Kết quả bao gồm đúng hai mốc lọc, biên lai đúng giao dịch | AT-05 kiểm tra lọc. SM-04 kiểm tra biên lai sau thu |
| TC-15 · UC013–014 | Hóa đơn DO-02 chưa thanh toán, DI-06 | 1. Cư dân gửi mã chuyển khoản và số tiền. 2. Xem số đã nộp khi chờ. 3. Thủ quỹ xác nhận. 4. Đọc lại hóa đơn | Trạng thái chờ, sau duyệt số tiền và dư nợ theo DO-03 | AT-03 |
| TC-16 · UC014 | Thủ quỹ, hóa đơn còn nợ | 1. Chọn hộ và hóa đơn. 2. Thu tiền mặt số hợp lệ. 3. Mở biên lai. 4. Đối chiếu số tiền thực thu | Biên lai đúng số tiền, hộ, mã giao dịch và trạng thái | SM-04 |
| TC-17 · UC014 | Dư nợ DO-03 và dữ liệu danh mục | 1. Thử giá trị vượt dư. 2. Kiểm tra loại phí khai báo khớp với hóa đơn được chọn. 3. Đọc lại hóa đơn và giao dịch sau trường hợp bị từ chối | Báo lỗi, dữ liệu tài chính giữ nguyên sau khi từ chối | AT-03 kiểm tra vượt dư. Điều kiện khớp loại phí cần chạy hồi quy sau BM-03 |
| TC-18 · UC014 | Quỹ đang hoạt động, 100.000 đ ở DI-06 | 1. Chọn đóng góp quỹ. 2. Nhập số tiền. 3. Kiểm tra giao dịch và danh sách hóa đơn | Giao dịch quỹ có số tiền và quỹ tương ứng. Danh sách nghĩa vụ bắt buộc giữ nguyên | AT-03 |
| TC-19 · UC015 | Kỳ có hóa đơn và một giao dịch chờ | 1. Xem trước. 2. Chốt khi chưa xác nhận giấy tờ chờ. 3. Đối soát hoặc xác nhận tiếp tục theo quyền. 4. Chốt và thử lại | Chặn lúc còn giao dịch chờ. Có duy nhất một bản chốt và giữ số tổng tại thời điểm chốt | AT-03, AT-05 |
| TC-20 · UC016 | Seed sạch và DI-07 | 1. Chọn tháng 11/2026. 2. Chọn lại bằng từ kỳ 11/2026 đến kỳ 11/2026. 3. So tổng quỹ với DO-04 | Hai bộ lọc cùng cho 2.450.000 đ. CSV và màn hình thống nhất theo phạm vi đã chọn | **Fail ở SM-06**, lần lượt 3.250.000 đ và 2.450.000 đ |
| TC-21 · UC016 | BQT hoặc thủ quỹ, báo cáo tài chính | 1. Chọn kỳ/khoảng đã biết. 2. Xuất CSV. 3. Kiểm tra encoding, đề mục và số liệu | DO-05. Giá trị bảng phải khớp kết quả của cùng bộ lọc | AT-04 và SM-07 xác nhận tải/encoding. Kiểm tra tổng quỹ thuộc TC-20 |
| TC-22 · UC016 | BQT, thủ quỹ, DI-08 | 1. Xem báo cáo cử tri bằng BQT. 2. Kiểm tra thiếu ngày sinh và giới hạn dữ liệu. 3. Kiểm tra quyền xem báo cáo hành chính của thủ quỹ | DO-07 và xử lý phạm vi quyền | AT-04, AT-05 |
| TC-23 · UC017–018 | Thông báo theo vai trò và ngày | 1. Phát hành cho đối tượng chọn. 2. Đọc từ đối tượng khác nhau. 3. Thử thu hồi hoặc để hết hiệu lực | Nhìn thấy đúng phạm vi và thời gian, ẩn khi thu hồi hoặc hết hạn | AT-04, AT-05 |
| TC-24 · UC019 | Có sự kiện cảnh báo trong DB thử | 1. BQT lọc audit. 2. Xác nhận đã xử lý có ghi chú. 3. Kiểm tra log gốc | Có log xác nhận mới và lưu thông tin log gốc | AT-04 |
| TC-25 · UC020 | SQLite và DI-10 | 1. Tạo bản sao. 2. Xác minh. 3. Ghi thêm căn thử. 4. Phục hồi bản sao. 5. Đọc lại dữ liệu | DO-08. Kiểm tra thêm rằng tác vụ tự động có thể tạo bản sao theo điều kiện hạn | AT-04, AT-05 |

## 3. Đặc tả ca phi chức năng và nghiệm thu

| Mã / yêu cầu | Bối cảnh và dữ liệu | Các bước | Kết quả mong đợi | Trạng thái |
| --- | --- | --- | --- | --- |
| TC-26 · NFR-01 | SQLite, DI-11 | 1. Tìm `HS0500`. 2. Phát hành kỳ mới cho 500 hộ trở lên. 3. Gọi báo cáo khoảng kỳ. 4. Đo tuần tự | Tra cứu ≤ 2 giây, lập kỳ ≤ 30 giây, báo cáo ≤ 10 giây với dữ liệu mẫu đang có | Pass, AT-07 |
| TC-27 · NFR-02/03/05 | MySQL tập trung được cấp, schema sạch và cấu hình TLS đã chốt | 1. Cài sạch và khởi tạo. 2. Chạy đăng ký, đăng nhập/đăng xuất, lập kỳ, thu và báo cáo. 3. Tạo và phục hồi bản sao trên một DB thử | Dùng MySQL xuyên suốt, đúng số liệu và quyền, xác minh kết nối/bản sao và đo RTO | Chờ môi trường và BM-04 |
| TC-28 · NFR-04/05/06 | Bản bàn giao, người dùng thử và dữ liệu tải tách biệt | 1. UAT các vai trò theo bốn luồng. 2. Thu số bước và SUS. 3. Tải 1.000 hộ, 200 người dùng đồng thời với dữ liệu nhiều năm. 4. Quan sát lịch sao lưu và thời gian phục hồi | Ghi kết quả thực tế đối chiếu SUS ≥ 70, mục tiêu thời gian, RPO ≤ 24 giờ, RTO ≤ 2 giờ và quy mô đã chốt | Chưa chạy đầy đủ, BM-06 |

## 4. Kịch bản demo liên phân hệ

| Kịch bản | Vai trò và dữ liệu | Thao tác | Đối chiếu |
| --- | --- | --- | --- |
| E2E-01 – Bốn luồng đề bài | Khách, BQT, thủ quỹ và H1201 | Gửi đăng ký → duyệt → lập kỳ → thu → xem báo cáo và xuất CSV | DO-01, DO-02, DO-03, DO-04 và tổng báo cáo khớp bộ dữ liệu. Tách khoản đóng góp kỳ khác |
| E2E-02 – Cư trú | Cư dân H1201, BQT | Gửi đề xuất có chứng từ → rà đối chiếu → duyệt → tra cứu hồ sơ và báo cáo | Dữ liệu thay đổi đúng hộ, có lịch sử và quyền đọc |
| E2E-03 – Phục hồi | BQT, SQLite thử nghiệm | Tạo bản sao → xác minh → thay đổi dữ liệu → phục hồi → mở lại màn hình | Dữ liệu sau phục hồi khớp bản sao đã chọn |

Các kịch bản liên phân hệ dùng để chạy lại trên gói nộp. Những phần đã chạy độc lập được ghi trong các bảng AT và SM của [báo cáo kết quả](05-kiem-thu.md).
