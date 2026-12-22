# 05A – Đặc tả test case và dữ liệu kiểm thử

**IT3180 · Học kỳ 20261 · Nhóm 20 · BlueMoon AMS Web v1.0**

**Tài liệu đi kèm mục 05**

[Tài liệu yêu cầu (SRS)](02-phan-tich-yeu-cau.md) · [Tài liệu thiết kế (SDD)](03-thiet-ke.md) · [Kế hoạch và kết quả kiểm thử](05-kiem-thu.md)

## 1. Thiết lập mẫu và quy ước

Khởi tạo bộ dữ liệu tổng hợp riêng cho từng ca. Các bước trong cùng ca dùng chung dữ liệu. Khi một ca có nhiều biến thể độc lập, khôi phục trạng thái ban đầu trước mỗi biến thể. Chạy bản demo trên loopback với MySQL cục bộ hoặc SQLite theo 05B. TC-27 chỉ rõ phép kiểm áp dụng cho từng cấu hình. Mốc, cấu hình, đầu ra quan sát và đánh giá của từng lần chạy được ghi trong [mục 05](05-kiem-thu.md).

### 1.1 Dữ liệu đầu vào

| Mã | Đối tượng | Đầu vào và bối cảnh |
| --- | --- | --- |
| DI-01 | Tài khoản | BQT và thủ quỹ đang hoạt động, hai cư dân thuộc H1201 và H1202. Tên đăng ký mới `nhom20_qa` dùng mật khẩu mạnh và xác nhận khớp |
| DI-02 | Căn hộ | Hộ H1201, căn 1201, diện tích 85,50 m². Thêm căn thử bằng mã mới, tầng hợp lệ và diện tích dương. Ca sai dùng mã trùng hoặc diện tích bằng 0 |
| DI-03 | Cư trú | Với cùng nhân khẩu, lập hồ sơ từ 05–15/12/2026. Thử khoảng trùng 10–18/12, gia hạn đến 20/12 và kết thúc sớm theo ngày hợp lệ |
| DI-04 | Lô nhập | Một dòng căn mới hợp lệ, một dòng sai tầng hoặc trùng mã. Dùng mẫu CSV và `.xlsx` tương ứng |
| DI-05 | Hiệu lực lập kỳ | H1201 hoạt động và chưa có hóa đơn các tháng 11/2026–01/2027. Phí quản lý 7.000 đ/m² hiệu lực từ 01/12 đến 31/12/2026. Khoản A hiệu lực 01–30/11/2026, khoản B bắt đầu hiệu lực ngày 01/01/2027. Cả ba là phí bắt buộc ở trạng thái hoạt động |
| DI-06 | Thanh toán | Hóa đơn 598.500 đ. Thử chuyển khoản 200.000 đ với mã tham chiếu thử duy nhất. Thử nộp 398.501 đ khi dư nợ còn 398.500 đ. Đóng góp quỹ 100.000 đ thuộc một ca riêng |
| DI-07 | Thống kê | Sáu khoản quỹ xác nhận trong tháng 11/2026 gồm 300.000, 200.000, 1.000.000, 200.000, 250.000 và 500.000 đ. Có 800.000 đ xác nhận trong tháng 10, một khoản xác nhận lúc 00:00 ngày 01/12 theo giờ nghiệp vụ và một khoản chờ đối soát trong tháng 11 |
| DI-08 | Báo cáo cư trú | Nhân khẩu đủ 18 tuổi đúng ngày tham chiếu, người chưa đủ 18 tuổi và người thiếu ngày sinh |
| DI-09 | Phiếu đề xuất | H1201 đề nghị sửa hồ sơ, có tệp PDF hợp lệ. BQT thay đổi cùng trường sau lúc gửi để kiểm tra xung đột |
| DI-10 | Phục hồi | Trước bản sao B1, tạo phiếu H1201 với tệp PDF A và lưu mã phiếu cùng SHA-256 của A. Sau B1, tạo căn thử và một phiếu khác có tệp B. Chuẩn bị đích phục hồi riêng với cơ sở dữ liệu và kho tệp trống |
| DI-11 | Hiệu năng | Thêm 500 căn và 500 hộ hoạt động, mã từ `HS0001` đến `HS0500`, diện tích 80 m² |
| DI-12 | Lịch sử giá | Phí quản lý có mức 7.000 đ/m² dùng khi phát hành hóa đơn tháng 12/2026 cho H1201. Sau đó ghi nhận mức kế tiếp 8.000 đ/m² từ 16/12/2026, kết thúc mức cũ ngày 15/12. Hai mức thuộc cùng loại phí. Tháng 01/2027 chưa có hóa đơn |
| DI-13 | Thu đồng thời | Hóa đơn DO-03 đã nộp 200.000 đ, còn 398.500 đ. Có hai phiên thủ quỹ độc lập. Mỗi cặp yêu cầu là hai lần thu tiền mặt riêng trên cùng hóa đơn |
| DI-14 | Chốt kỳ và thu bù | Kỳ thử có một hóa đơn DO-03 và một khoản chuyển khoản 50.000 đ đang chờ. Từ chối khoản chờ sau khi thử điều kiện chốt. Chuẩn bị thu bù 100.000 đ sau khi chốt |
| DI-15 | Nghiệm thu demo cục bộ | Gói ứng dụng, dữ liệu giả lập có nhiều hộ và nhiều kỳ, tài khoản theo vai trò, kho chứng từ và đích sao lưu riêng. Chuẩn bị một hóa đơn còn nợ cho hai phiên thu, một hóa đơn để đọc lại sau khi khởi động lại và gói DI-10 cho ca phục hồi |

### 1.2 Dữ liệu đầu ra chuẩn

| Mã | Đầu ra | Giá trị để đối chiếu |
| --- | --- | --- |
| DO-01 | Đăng ký và phê duyệt | `PENDING` → `ACTIVE`. Người dùng thấy menu theo quyền và phạm vi hộ được gán |
| DO-02 | Phí quản lý căn 1201 | 85,50 × 7.000 = **598.500 đ**, tương ứng `598500.00` |
| DO-03 | Thu một phần | Sau khi xác nhận 200.000 đ, đã nộp **200.000 đ**, còn **398.500 đ**, trạng thái `PARTIAL` |
| DO-04 | Tổng quỹ tháng 11/2026 (đối chiếu `DI-07`) | **2.450.000 đ** trên bộ lọc 1 tháng (`11/2026`), bộ lọc khoảng (`11/2026–11/2026`) và tệp CSV xuất ra. Khoản 800.000 đ của tháng 10, khoản tại mốc 00:00 ngày 01/12 và khoản chờ đối soát trong tháng 11 đều nằm ngoài tổng |
| DO-05 | CSV tài chính | UTF-8 BOM, nhãn kỳ đúng, gồm phí bắt buộc, quỹ tự nguyện và hộ còn nợ. Số liệu khớp màn hình với cùng bộ lọc |
| DO-06 | Lô nhập mẫu | Có số dòng hợp lệ và lỗi. Xác nhận nhập lưu đúng dòng hợp lệ và một mục lịch sử nhập |
| DO-07 | Báo cáo cử tri | Người đủ tuổi xuất hiện. Người thiếu ngày sinh được đánh dấu cần xác minh. Trường nhạy cảm được che khi loại báo cáo yêu cầu |
| DO-08 | Phục hồi B1 (đối chiếu `DI-10`) | Trên đích phục hồi (CSDL và kho chứng từ trống trước phục hồi), phiếu trước B1 vẫn mở/tải được tệp A với đúng `SHA-256(A)`. Căn thử, phiếu thứ hai và tệp B tạo sau B1 không tồn tại |
| DO-09 | Giá theo kỳ sau lần điều chỉnh (đối chiếu `DI-12` cùng `DO-02`) | Hóa đơn tháng 12 đã phát hành giữ giá **7.000 đ/m²** và **598.500 đ** (chặn sửa hồi tố kỳ đã phát hành). Hóa đơn tháng 01 mới dùng **8.000 đ/m²** và **684.000 đ** (85,50 × 8.000) |
| DO-10 | Công nợ sau chốt (đối chiếu `DI-14`) | Chặn chốt khi còn giao dịch chờ. Bản chốt giữ **598.500 đ phải thu**, **200.000 đ đã thu** và **398.500 đ còn nợ**. Sau thu bù 100.000 đ, hóa đơn hiện hành còn **298.500 đ**, số đã thu hiện hành là **300.000 đ** |
| DO-11 | Thu đồng thời trên cùng hóa đơn (đối chiếu `DI-13`) | Biến thể 1 (150.000 đ + 200.000 đ): 2 giao dịch xác nhận, 2 biên lai, đã thu **550.000 đ**, còn **48.500 đ**. Biến thể 2 (300.000 đ + 300.000 đ): 1 giao dịch 300.000 đ có biên lai, yêu cầu còn lại bị từ chối theo dư nợ, đã thu **500.000 đ**, còn **98.500 đ** |
| DO-12 | Nghiệm thu demo cục bộ (đối chiếu `DI-15`) | Tra cứu, lập kỳ và báo cáo trả đúng số liệu, hai phiên ghi thu không làm dư nợ âm. Người kiểm chéo hoàn thành luồng nghiệp vụ và có thể đăng nhập, đọc lại số đã ghi sau khi khởi động lại. Cặp dữ liệu và chứng từ phục hồi khớp mốc B1 |

### 1.3 Quy trình reset dữ liệu và phân tách mốc chạy kiểm thử

- **Reset kiểm thử tự động (`unittest` / `TestClient`):** Tạo thư mục tạm cô lập riêng cho từng ca hoặc từng biến thể độc lập (gồm tệp SQLite tạm, thư mục sao lưu và kho tệp tạm), khởi tạo lược đồ và nạp seed sạch trước khi thực thi, sau đó xóa sạch thư mục tạm sau khi kết thúc ca. Không dùng chung tệp CSDL giữa các ca làm thay đổi dữ liệu hoặc tổng tiền.
- **Reset kiểm thử thủ công / local:** Dừng ứng dụng đang chạy, xóa tệp SQLite thử nghiệm (hoặc đổi đường dẫn CSDL sang tệp mới) cùng tệp chứng từ/sao lưu tạm từ lượt chạy trước, rồi khởi động lại ứng dụng để nạp lại dữ liệu mẫu sạch.
- **Reset cho phục hồi (`DI-10`):** Sao lưu mốc `B1` (CSDL và kho chứng từ) trước khi tạo căn/phiếu/tệp phát sinh sau `B1`, và phục hồi `B1` vào đích thử riêng có CSDL và kho chứng từ trống trước khi kiểm tra `SHA-256(A)` và đối chiếu `DO-08`.
- **Phân tách mốc 9 ca SQLite và SM-06 với đợt chạy mới:** Lưu cố định **Mốc nền (`2cc07a7`)** gồm **9 ca SQLite (`Pass`)** và **SM-06 (`Fail` – `3.250.000 đ` trên bộ lọc một tháng so với `2.450.000 đ` trên khoảng `11/2026–11/2026`, lệch `800.000 đ`)**; mọi lần chạy sau khi sửa lỗi hoặc chạy lại trên môi trường/dữ liệu mới phải ghi thành **đợt chạy mới** tách biệt (kèm mã đợt, ngày chạy, commit/môi trường và kết quả) để không ghi đè mốc nền.

## 2. Đặc tả ca chức năng

| Mã / use case | Bối cảnh và dữ liệu | Các bước kiểm thử | Kết quả mong đợi |
| --- | --- | --- | --- |
| TC-01 · UC001 | Khách, DI-01 | Gửi đăng ký, thử đăng nhập trước duyệt, gửi lại cùng tên | Đăng ký trả 201 và chờ duyệt. Đăng nhập trước duyệt bị từ chối. Tên trùng trả 409 |
| TC-02 · UC002 | Hai tài khoản thử đang hoạt động | Đăng nhập đúng bằng tài khoản thứ nhất. Với tài khoản thứ hai, đăng nhập sai 5 lần liên tiếp rồi thử đúng. BQT xem cảnh báo | Tài khoản thứ nhất có phiên. Tài khoản thứ hai bị khóa và có nhật ký cảnh báo |
| TC-03 · UC003 | Một tài khoản có hai phiên | Sửa liên hệ, thử mật khẩu mới yếu, đổi sang mật khẩu hợp lệ và kiểm tra hai phiên | Lưu liên hệ hợp lệ, từ chối mật khẩu yếu, cấp lại phiên cho thiết bị thao tác và thu hồi phiên cũ trên thiết bị còn lại |
| TC-04 · UC004 | BQT và hồ sơ đang `PENDING` | Duyệt và gán vai trò hoặc hộ, đăng nhập bằng tài khoản đã duyệt, thử thao tác làm mất BQT hoạt động cuối | DO-01. Hệ thống chặn thao tác làm mất BQT hoạt động cuối |
| TC-05 · UC005 | BQT, DI-02 và hóa đơn đã phát hành | Thêm căn và hộ, thử mã trùng hoặc diện tích không hợp lệ, đổi diện tích căn đã lập kỳ và đọc lại hóa đơn cũ | Hồ sơ hợp lệ được lưu. Đầu vào sai bị từ chối. Hóa đơn cũ giữ diện tích và số tiền đã ghi |
| TC-06 · UC006 | BQT, thủ quỹ và hai cư dân ở DI-01 | Cư dân xem hộ mình và thử tra hộ khác bằng quyền của mình. Thủ quỹ tra cứu nhân khẩu hộ để thu phí | Kết quả cư dân giới hạn theo hộ được gán. Yêu cầu ngoài phạm vi bị từ chối. CCCD được che ở chi tiết dành cho thủ quỹ |
| TC-07 · UC005–006 | BQT, DI-03 | Tạo hồ sơ hợp lệ, thử khoảng trùng, gia hạn, kết thúc sớm và kiểm tra bộ lọc | Khoảng trùng báo xung đột. Hồ sơ, mốc thời gian, trạng thái và bộ lọc phản ánh thay đổi hợp lệ |
| TC-08 · UC007 | BQT, DI-04 | Tải mẫu, xem trước hai dòng, xác nhận nhập và kiểm lịch sử. Lặp lại với CSV và `.xlsx` trên dữ liệu riêng | DO-06 cho cả hai định dạng |
| TC-09 · UC008 | Hai hộ và DI-09 | Cư dân gửi đề xuất có tệp. Xem trạng thái và hồ sơ hộ. Kiểm tra quyền tải chứng từ của người gửi, BQT và cư dân hộ khác | Phiếu chờ duyệt, hồ sơ gốc được giữ trước duyệt. Người gửi và BQT tải được tệp. Cư dân hộ khác bị từ chối |
| TC-10 · UC009 | BQT và phiếu chờ theo DI-09 | Mở đối chiếu, thay đổi hồ sơ gốc sau lúc gửi, thử duyệt khi chưa xác nhận xử lý xung đột rồi thực hiện quyết định hợp lệ | Hệ thống phát hiện hồ sơ thay đổi, yêu cầu xác nhận xử lý, lưu nhật ký và chỉ cập nhật hồ sơ theo quyết định hợp lệ |
| TC-11 · UC010, BR-04–05 | BQT, DI-05 và DI-12 | Tạo danh mục, kiểm tra thời hạn, điều chỉnh giá và đọc lại lịch sử theo [§2.1](#21-lịch-sử-giá-và-lập-kỳ) | Lưu danh mục hợp lệ, từ chối dữ liệu sai và bảo toàn nội dung hóa đơn đã phát hành |
| TC-12 · UC011, BR-04–05 | DI-02, DI-05 và DI-12 | Xem trước và phát hành theo thời hạn, kiểm tra lại kỳ sau khi điều chỉnh giữa tháng theo [§2.1](#21-lịch-sử-giá-và-lập-kỳ) | Chọn đúng khoản và đơn giá theo kỳ. DO-02 và DO-09 |
| TC-13 · UC011 | Kỳ và danh mục chưa có hóa đơn | Phát hành, xem dữ liệu hóa đơn rồi yêu cầu phát hành lại cùng kỳ và loại phí | 201 lần đầu. Chỉ có một hóa đơn cho mỗi hộ, kỳ và loại phí. Lần phát hành lại khi cả đợt đã đủ trả 409 |
| TC-14 · UC012 | Cư dân có hóa đơn nhiều kỳ | Lọc khoảng kỳ, xem số đã nộp và còn lại, mở biên lai giao dịch đã xác nhận | Kết quả bao gồm hai tháng biên và biên lai đúng giao dịch |
| TC-15 · UC013–014, BR-08 | Hóa đơn DO-02 chưa thanh toán, DI-06 | Gửi thông tin chuyển khoản, gửi lại trong trạng thái chờ và sau xác nhận theo [§2.2](#22-chuyển-khoản-và-ghi-thu) | Mã tham chiếu chỉ gắn một giao dịch. Khi chờ, số đã nộp bằng 0. Sau xác nhận, chỉ có một biên lai và số liệu theo DO-03 |
| TC-16 · UC014 | Thủ quỹ, hóa đơn còn nợ | Chọn hộ và hóa đơn, thu tiền mặt, mở biên lai và đối chiếu số tiền thực thu | Biên lai đúng số tiền, hộ, mã giao dịch và trạng thái |
| TC-17 · UC014, BR-06, NFR-03 | Dư nợ DO-03 và DI-13 | Thử số tiền vượt dư, sai loại phí và hai yêu cầu đồng thời theo [§2.2](#22-chuyển-khoản-và-ghi-thu) | Các yêu cầu hợp lệ cập nhật đủ số tiền. Tổng thu không vượt dư nợ ban đầu. Yêu cầu bị từ chối không tạo biên lai hay thay đổi số tiền |
| TC-18 · UC014 | Quỹ đang hoạt động, DI-06 | Ghi đóng góp 100.000 đ và kiểm tra giao dịch cùng danh sách hóa đơn. Thử chọn quỹ kèm mã hóa đơn | Giao dịch hợp lệ ghi đúng số tiền và quỹ. Yêu cầu kèm mã hóa đơn bị từ chối. Nghĩa vụ bắt buộc của hộ được giữ nguyên |
| TC-19 · UC015, BR-09 | DI-14 | Thử chốt khi còn giao dịch chờ, xử lý khoản chờ, chốt rồi thu bù theo [§2.3](#23-chốt-sổ-và-thu-bù) | Kỳ chỉ có một bản chốt. Số liệu bản chốt và số dư hiện hành đáp ứng DO-10 |
| TC-20 · UC016, BR-07 | DI-07 | So hai cách lọc cùng tháng, xuất hai CSV và kiểm tra số theo [§2.4](#24-thống-kê-quỹ-theo-kỳ) | Cả hai màn hình và hai CSV cùng phản ánh DO-04 |
| TC-21 · UC016 | BQT hoặc thủ quỹ, báo cáo tài chính | Chọn khoảng đã biết, xuất CSV, đối chiếu mã hóa, tiêu đề, phần nội dung và số liệu | DO-05 |
| TC-22 · UC016 | BQT, thủ quỹ, DI-08 | BQT xem báo cáo cử tri và kiểm tra ngày tham chiếu, dữ liệu thiếu cùng trường cần che. Thủ quỹ thử mở báo cáo hành chính | DO-07. Yêu cầu của thủ quỹ bị từ chối |
| TC-23 · UC017–018 | Thông báo theo vai trò và ngày | Phát hành cho đối tượng chọn, đọc bằng các vai trò, thu hồi hoặc kiểm tra tại thời điểm hết hạn | Đúng đối tượng nhìn thấy thông báo trong thời hạn. Thông báo hết hạn hoặc thu hồi được ẩn |
| TC-24 · UC019 | Có sự kiện cảnh báo trong cơ sở dữ liệu thử | BQT lọc nhật ký, xác nhận đã xử lý có ghi chú và đọc lại sự kiện gốc | Có nhật ký xác nhận mới. Sự kiện gốc giữ nguyên |
| TC-25 · UC020 | SQLite và DI-10, môi trường phục hồi riêng | Kiểm tra bản sao tự động, khôi phục cơ sở dữ liệu và chứng từ theo [§2.5](#25-phục-hồi-dữ-liệu-và-chứng-từ) | DO-08. Tệp và dữ liệu khớp cùng điểm sao lưu |

### 2.1 Lịch sử giá và lập kỳ

| Ca | Các bước kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| TC-11 · Nhập danh mục | Tạo một phí bắt buộc theo diện tích và một quỹ tự nguyện. Thử đơn giá âm và thử ngày kết thúc trước ngày bắt đầu trong các yêu cầu riêng | Lưu đúng loại, đơn giá và hiệu lực của danh mục hợp lệ. Từ chối dữ liệu sai và giữ nguyên danh mục |
| TC-11 · Lịch sử giá | Với DI-12, lưu hóa đơn tháng 12 đã phát hành làm bản đối chiếu. Thử sửa hồi tố giá của kỳ này. Ghi nhận mức mới 8.000 đ/m² từ 16/12 và xem lại hai mốc giá cùng hóa đơn tháng 12 | Sửa hồi tố bị từ chối. Lịch sử xác định được cả mức 7.000 đ/m² đến 15/12 và mức 8.000 đ/m² từ 16/12. Hóa đơn tháng 12 giữ đơn giá, diện tích và số tiền lúc phát hành |
| TC-12 · Hiệu lực | Với DI-05, xem trước toàn bộ phí bắt buộc lần lượt cho tháng 11, 12/2026 và 01/2027. Trong tháng 12, thử chỉ định riêng khoản A rồi khoản B khi phát hành. Phát hành tháng 12 với toàn bộ phí và đọc danh sách hóa đơn của H1201 | Tháng 11 chỉ có khoản A. Tháng 12 chỉ có phí quản lý theo DO-02. Tháng 01 chỉ có khoản B. Thao tác chỉ định riêng A hoặc B cho tháng 12 bị từ chối và không sinh hóa đơn |
| TC-12 · Kỳ chưa lập có hai mức giá | Trên bộ dữ liệu riêng, tạo phí quản lý bắt đầu 01/12 ở mức 7.000 đ/m² và lên lịch 8.000 đ/m² từ 16/12 trước khi lập hóa đơn tháng 12. Xem trước và phát hành kỳ tháng 12 rồi tháng 01 cho H1201 | Kỳ tháng 12 dùng giá tại 01/12, thành tiền 598.500 đ. Kỳ tháng 01 dùng giá tại 01/01, thành tiền 684.000 đ. |
| TC-12 · Điều chỉnh giữa kỳ | Với DI-12, sau khi lưu mức mới từ 16/12, xem trước và thử phát hành lại cùng loại phí cho tháng 12. Xem trước và phát hành tháng 01. Đọc lại hóa đơn của cả hai kỳ | Tháng 12 vẫn có một hóa đơn tháng 12 với giá trị cũ. Tháng 01 sinh một hóa đơn đúng DO-09 |

Tình huống đổi giá giữa kỳ ở đây dùng hóa đơn tháng 12 đã phát hành trước ngày đổi giá. Điều kiện này cho phép kiểm tra quy tắc giữ nguyên hóa đơn và áp dụng mức mới ở kỳ tiếp theo.

### 2.2 Chuyển khoản và ghi thu

1. **TC-15.** Dùng cư dân H1201 gửi thông tin chuyển khoản 200.000 đ cho hóa đơn DO-02. Ghi mã tham chiếu và ID giao dịch. Gửi lại cùng hóa đơn, số tiền và mã tham chiếu khi yêu cầu đầu đang chờ. Kết quả mong đợi là hệ thống báo trùng, danh sách giữ một giao dịch chờ và số đã nộp vẫn bằng 0. Thủ quỹ xác nhận giao dịch đầu rồi cư dân gửi lại lần nữa. Hệ thống vẫn báo trùng, có một giao dịch đã xác nhận, một biên lai, và công nợ đúng DO-03.
   - **Hai lượt khai báo đồng thời.** Dùng hai phiên độc lập, gửi cùng mã với khác biệt hoa thường và khoảng trắng hai đầu. Giữ lượt thứ nhất trước commit đến khi lượt thứ hai bắt đầu ghi. Mong đợi một HTTP 201, một HTTP 409 và đúng một giao dịch chờ. Kiểm tra báo cáo giữ nguyên và API biên lai trả 409.
   - **Hai lượt đối soát đồng thời.** Thử xác nhận hai lần và thử một lượt từ chối cùng một lượt xác nhận. Mong đợi một HTTP 200, một HTTP 409. Đối chiếu trạng thái cuối, số tiền, biên lai, nhật ký và thông báo. Nếu từ chối trước, có thể khai báo lại mã với giao dịch mới.
   - **Rollback và nâng cấp.** Mô phỏng lỗi sau bước ghi thông báo. Giao dịch phải quay về trạng thái chờ và số dư giữ nguyên. Chạy nâng cấp trên dữ liệu cũ có và không có mã trùng. Trường hợp trùng phải dừng và giữ nguyên các dòng giao dịch.
2. **TC-17, dữ liệu sai.** Trên hóa đơn DO-03, thử nộp 398.501 đ, số tiền bằng 0 hoặc âm, chọn khoản phí bắt buộc khác, chọn hộ khác hoặc bỏ trống mã hóa đơn. Hệ thống từ chối các yêu cầu sai. Đối chiếu hóa đơn, giao dịch, biên lai, nhật ký, thông báo và báo cáo để xác nhận dữ liệu giữ nguyên.
3. **TC-17, hai yêu cầu cùng lúc.** Dùng DI-13 với hai kết nối độc lập. Chuẩn bị cả hai yêu cầu ghi thu rồi phát đi từ cùng một mốc đồng bộ. Lưu bằng chứng hai yêu cầu đến máy chủ trước khi yêu cầu đầu tiên hoàn tất. Lặp lại nếu thời gian xử lý không chồng lấn. Khôi phục hóa đơn ban đầu trước mỗi biến thể dưới đây.

| Biến thể | Yêu cầu 1 | Yêu cầu 2 | Kết quả mong đợi |
| --- | ---: | ---: | --- |
| Cả hai khoản nằm trong dư nợ | 150.000 đ | 200.000 đ | Hai giao dịch xác nhận và hai biên lai. Đã thu **550.000 đ**, còn **48.500 đ** |
| Tổng hai khoản vượt dư nợ | 300.000 đ | 300.000 đ | Một giao dịch 300.000 đ có biên lai. Yêu cầu còn lại bị từ chối theo dư nợ tại lần ghi. Đã thu **500.000 đ**, còn **98.500 đ** |

4. **TC-17, trạng thái lúc chờ trên Web.** Giữ yêu cầu ghi thu từ trình duyệt khi đang nhập 300.000 đ trên hóa đơn DO-03. Kiểm tra thông báo “Đang xử lý khoản thu” hiện trên hộp thoại, nút xác nhận tạm khóa và bấm lại chỉ có một yêu cầu. Ghi 300.000 đ từ phiên thứ hai, sau đó để yêu cầu của trình duyệt tiếp tục. Hộp thoại hiển thị dư nợ mới 98.500 đ, tắt thông báo chờ và cho sửa số tiền. Nhập 98.500 đ rồi xác nhận. Biên lai mở và hóa đơn hết dư nợ.
5. **TC-17, thanh toán đủ từ phiên khác.** Lặp lại bước giữ yêu cầu trên một hóa đơn còn dư nợ. Thanh toán đủ từ phiên thứ hai rồi để yêu cầu đang chờ tiếp tục. Hộp thoại báo hóa đơn đã thanh toán đủ, hiển thị dư nợ 0 đ và giữ nút xác nhận của hóa đơn ở trạng thái khóa.

### 2.3 Chốt sổ và thu bù

1. **TC-19.** Mở số liệu trước chốt trên DI-14. Thử chốt khi còn chuyển khoản chờ và chưa xác nhận tiếp tục. Hệ thống từ chối và chưa tạo bản chốt.
2. Từ chối giao dịch đang chờ để giữ số liệu ban đầu. Chốt kỳ, lưu bản chốt và thử chốt lại. Kiểm tra kỳ chỉ có một bản chốt với bộ số DO-10.
3. Thu bù 100.000 đ vào hóa đơn của kỳ đã chốt và mở biên lai. Xem đồng thời bản chốt và báo cáo dư nợ hiện hành. Bản chốt giữ nguyên ba số ban đầu. Hóa đơn còn 298.500 đ. Màn hình và tệp xuất ghi rõ số liệu thuộc bản chốt hay dư nợ hiện hành.

### 2.4 Thống kê quỹ theo kỳ

1. **TC-20.** Từ DI-07, mở báo cáo theo một tháng `11/2026` và ghi lại tổng thu quỹ trên màn hình. Xuất CSV với bộ lọc đó.
2. Áp dụng bộ lọc khoảng `11/2026–11/2026`. Ghi lại tổng trên màn hình và xuất CSV thứ hai. Nếu giao diện dùng chung bộ chọn, thực hiện hai dạng bộ lọc qua hợp đồng API trong SDD để kiểm tra đủ hai đường nhập.
3. Mở và đọc hai CSV. Kiểm tra kỳ hiển thị, phần tổng hợp quỹ và tổng thu quỹ. Hai màn hình và hai tệp cùng cho **2.450.000 đ**. Khoản của tháng 10, khoản tại mốc 00:00 ngày 01/12 và khoản chờ trong tháng 11 không góp vào tổng.

**Thử khôi phục khi xuất CSV.** Xem báo cáo tháng 11, ngắt kết nối rồi tải lại cùng bộ lọc để màn hình hiện lỗi. Khôi phục kết nối và chọn xuất CSV. Hệ thống tải lại bảng cùng kỳ trước khi tải tệp. Bảng và CSV khớp DO-04.

### 2.5 Phục hồi dữ liệu và chứng từ

1. **TC-25.** Với DI-10, tạo hoặc chờ lịch tạo B1 sau khi tệp A có thể tải từ chi tiết phiếu. Xác minh bản sao và ghi thời điểm dữ liệu của B1.
2. Tạo căn và phiếu có tệp B sau B1. Phục hồi B1 vào đích thử riêng có cơ sở dữ liệu và kho chứng từ trống. Kiểm tra việc phục hồi thực sự lấy tệp từ bản sao.
3. Đăng nhập lại, đọc phiếu H1201 và tải tệp A qua giao diện hoặc API của đích phục hồi. So mã phiếu và SHA-256 với giá trị đã ghi trước B1. Kiểm tra căn và phiếu tạo sau B1. Kết quả đạt DO-08 và bản sao tự động có dấu thời gian, trạng thái kiểm tra toàn vẹn.

## 3. Đặc tả ca phi chức năng và nghiệm thu

| Mã / yêu cầu | Bối cảnh và dữ liệu | Các bước | Kết quả mong đợi |
| --- | --- | --- | --- |
| TC-26 · NFR-01 | Bộ demo có nhiều hộ và tối thiểu hai kỳ dùng để đối chiếu | Tìm một hộ theo mã, phát hành kỳ đủ điều kiện, gọi báo cáo theo khoảng từ hai kỳ và ghi thời lượng từng thao tác. Có thể chạy thêm DI-11 để khảo sát 500 hộ | Tìm đúng hộ, phát hành đúng số hóa đơn dự kiến, báo cáo và CSV khớp dữ liệu chuẩn của khoảng đã chọn |
| TC-27 · NFR-02, NFR-03, NFR-05 | Web cục bộ, đích dữ liệu/chứng từ thử theo DI-15 và lượt chạy MySQL khi xác minh cấu hình đó | Chạy luồng nghiệp vụ, lặp lại TC-17 và diễn tập phục hồi theo [§3.1](#31-xác-minh-cấu-hình-vận-hành). Kiểm HTTPS và MySQL TLS nếu dùng profile tương ứng | Vai trò đọc đúng phạm vi, số dư đúng khi thu đồng thời và dữ liệu cùng chứng từ từ mốc B1. Kết quả HTTPS/TLS có minh chứng riêng theo cấu hình |
| TC-28 · NFR-04, NFR-06 | Gói demo, người dùng kiểm chéo và DI-15 | Cài, thao tác và khởi động lại theo [§3.2](#32-nghiệm-thu-bản-demo-cục-bộ) | Hoàn thành luồng theo vai trò, hiển thị trạng thái rõ, số liệu giữ đúng sau lần khởi động lại |

### 3.1 Xác minh cấu hình vận hành

1. **Kết nối Web cục bộ.** Mở ứng dụng qua địa chỉ loopback theo 05B, đăng nhập và đọc một hóa đơn bằng phiên vừa lập. Nếu chạy profile HTTPS, kiểm chứng thư hợp lệ cho tên máy và các cờ `Secure`, `HttpOnly`, `SameSite` theo SDD.
2. **Kết nối MySQL.** Chạy nghiệp vụ với một schema mẫu MySQL 8.x cục bộ, ghi backend và kết quả. Nếu dùng TLS, xác nhận cấu hình chứng thư và thông tin phiên kết nối ứng dụng. Kết quả CI trên một cấu hình khác được ghi rõ môi trường.
3. **Cạnh tranh khi thu phí.** Chạy hai biến thể đồng thời của TC-17. Đối chiếu phản hồi, hóa đơn và biên lai với số mong đợi. Ghi backend thực tế. Đối chiếu thêm với hồi quy MySQL nếu lượt demo dùng SQLite.
4. **Phục hồi dữ liệu và chứng từ.** Với DI-10, sao lưu ở B1 và diễn tập TC-25 trên một đích thử. Kiểm đăng nhập, hóa đơn, giao dịch, phiếu và SHA-256 của tệp A. Thử gói lỗi và xác nhận đích không đổi. Ghi backend, kết quả và thời gian thực tế nếu đo được. Một lượt phục hồi SQLite chỉ xác nhận cấu hình SQLite.

### 3.2 Nghiệm thu bản demo cục bộ

| Phép kiểm tra | Cách thực hiện | Điều kiện đạt |
| --- | --- | --- |
| Cài và mở ứng dụng | Cài từ gói theo 05B trong thư mục thử mới. Mở trình duyệt, gọi `GET /api/health` và đăng nhập theo vai trò | Phản hồi sức khỏe thành công. Menu và dữ liệu đúng quyền truy cập |
| Kiểm chéo thao tác | Một thành viên khác chạy E2E-01 qua trình duyệt. Kiểm màn hình Thu phí nhanh và các trạng thái xác nhận, dữ liệu rỗng hoặc lỗi có thể thao tác lại. Ghi kết quả và nhận xét | Hoàn thành bốn luồng của đề. Tìm được thao tác và hiểu thông báo tại kích thước cửa sổ demo |
| Khởi động lại | Ghi lại mã hóa đơn, biên lai và số dư. Dừng, khởi động lại với cùng cấu hình, đăng nhập lại và đọc các bản ghi đó | Mã bản ghi và số liệu khớp trước và sau khi khởi động lại |

## 4. Kịch bản demo liên phân hệ

| Kịch bản | Vai trò và dữ liệu | Thao tác | Đối chiếu |
| --- | --- | --- | --- |
| E2E-01 – Bốn luồng đề bài | Khách, BQT, thủ quỹ, H1201 diện tích 85,50 m². Dùng kỳ chưa phát hành, một bộ dữ liệu tài chính riêng và các giao dịch quỹ của DI-07 | 1. Khách gửi đăng ký và BQT duyệt. 2. BQT **tạo khoản thu bắt buộc mới** với giá 7.000 đ/m² và khoảng hiệu lực bao phủ kỳ thử. 3. Thủ quỹ chọn đúng khoản vừa tạo, xem trước rồi phát hành. 4. Thu tiền mặt 200.000 đ và mở biên lai. 5. Xem báo cáo phí của kỳ vừa lập, rồi đối chiếu và xuất CSV quỹ tháng 11 | DO-01 đến DO-05. Hóa đơn và biên lai liên kết với khoản thu vừa tạo. Dòng H1201 ghi 598.500 đ phải thu, 200.000 đ đã thu và 398.500 đ còn lại. Nếu có nhiều hộ, tổng khoản thu phải khớp với các hóa đơn đã phát hành và tổng giao dịch xác nhận |
| E2E-02 – Cư trú | Cư dân H1201 và BQT | Gửi đề xuất có chứng từ, rà đối chiếu, duyệt rồi tra cứu hồ sơ và báo cáo | Dữ liệu thay đổi đúng hộ, có lịch sử và quyền đọc |
| E2E-03 – Phục hồi | BQT, DI-10 và đích phục hồi riêng | Tạo bản sao, xác minh, bổ sung bản ghi và chứng từ khác, phục hồi vào đích thử rồi mở lại hồ sơ | Dữ liệu và tệp khớp cùng mốc B1 theo DO-08 |
