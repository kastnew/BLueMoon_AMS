# Nhật ký vấn đề · BlueMoon AMS · Nhóm 20

**Khởi tạo 16/12/2026** · Mốc sản phẩm `main@2cc07a7` · Mốc hồ sơ đối chiếu `bang-phan-cong@1bd1270`

[Kế hoạch Git 8 ngày](BlueMoon_Nhom20_Ke_hoach_Phan_cong_Git_8_ngay.xlsx) · [Checklist đóng góp](20261_IT3180_Nhom_20_Checklist.xlsx) · [Kết quả kiểm thử](05-kiem-thu.md) · [Đặc tả ca kiểm thử](05A-test-cases.md)

## Khi nào ghi nhận

Ghi một dòng khi có ít nhất một trong các trường hợp sau.

- Lỗi nghiệp vụ đã tồn tại, số liệu tài chính sai hoặc nguy cơ mất dữ liệu có căn cứ.
- Vấn đề ảnh hưởng nhiều thành viên hoặc module, hoặc lỗi tích hợp, migration, merge hay triển khai đáng kể.
- Công việc thực tế khác phạm vi dự kiến, quy tắc nghiệp vụ cần nhóm quyết định hoặc vấn đề còn phải theo dõi.

Lỗi cú pháp, tên biến, import, đường dẫn, CSS nhỏ, test thất bại tạm thời và chỉnh sửa nội bộ nhỏ được xử lý trong hạng mục đang làm. Chỉ ghi vào nhật ký nếu chúng có tác động hoặc cần theo dõi theo các tiêu chí trên. Nếu vấn đề đáng kể được sửa trong cùng commit, vẫn ghi một dòng kèm kết quả kiểm tra.

## Vấn đề và điểm cần theo dõi

| Mã | Ngày ghi nhận | Vấn đề và căn cứ | Phụ trách · Việc liên quan | Đã sửa? | Đã kiểm? | Theo dõi / Điều kiện đóng |
| --- | --- | --- | --- | --- | --- | --- |
| BM-01 | 15/12/2026 · cập nhật 18/12/2026 | Lọc quỹ từng tính cả giao dịch ngoài tháng. Bảng có thể giữ trạng thái lỗi khi xuất CSV lại cùng kỳ. | Nam, Ngạn · PL-04, PL-12, PL-32 | PL-04 đã lọc đúng tháng. PL-12 đồng bộ bộ lọc và tải lại bảng sau lỗi trước khi xuất CSV. | **Pass** · TC-20 trên API, CSV và Chrome. Tháng 11 và khoảng 11–11 cùng cho 2.450.000 đ. Đã kiểm tải lại sau lỗi mạng. | **Đã merge main.** PL-12 qua PR #7. Tiếp tục đối soát lịch sử tại PL-32. [Minh chứng](05-kiem-thu.md#41-kiểm-thử-tích-hợp-tự-động) |
| BM-02 | 15/12/2026 · cập nhật 19/12/2026 | Lập kỳ từng lấy giá từ danh mục hiện tại. Sau khi tính thử, đổi kỳ hoặc khoản thu vẫn có thể bấm phát hành. | Nam · PL-10, PL-17 | PL-10 (`8317e63`, PR #5) đã lưu lịch sử và chặn sửa hồi tố. PL-17 chọn giá tại ngày đầu tiên khoản thu có hiệu lực trong tháng và yêu cầu tính thử lại khi đổi bộ lọc. | **Pass** · TC-11–14 trên SQLite và MySQL 8.4.7 theo từng mốc. Chrome đã kiểm đổi bộ lọc và phát hành. [Minh chứng PL-17](05-kiem-thu.md#pl-17--19122026) | **PL-10 đã merge main.** PL-17 đạt kiểm thử trên `work/nam/finance-core`, chờ duyệt. |
| BM-03 | 15/12/2026 · cập nhật 18/12/2026 | Ghi thu tại quầy từng chấp nhận khoản phí gửi lên khác khoản phí trên hóa đơn, làm công nợ và biên lai lệch nhau. | Nam · PL-11 | Đã kiểm tra khớp hộ, hóa đơn và khoản phí trước khi ghi. Tách giao dịch quỹ khỏi hóa đơn. | **Pass** · TC-16, TC-17 dữ liệu sai và TC-18 trên SQLite và MySQL. Yêu cầu sai giữ nguyên công nợ, giao dịch, nhật ký, thông báo và báo cáo. [Minh chứng PL-11](05-kiem-thu.md#pl-11--18122026) | **Đã merge main.** PL-11 qua PR #5. Kiểm ca đồng thời ở PL-18. |
| BM-04 | 15/12/2026 · cập nhật 16/12/2026 | MySQL vướng seed, kiểu bản ghi, SQL và sao lưu. Cần khôi phục cả DB lẫn chứng từ cùng mốc. [05 §4.1](05-kiem-thu.md#41-kiểm-thử-tích-hợp-tự-động) | Đức Anh, Hiếu · PL-02–03, PL-08, PL-21, PL-23, PL-29–30, PL-42 | Đã xử lý PL-02/PL-03 trên `work/ducanh/db-compat` | **Pass** · MySQL 8.4.7 qua TLS và SQLite. 11 ca đạt, gồm cài sạch, đăng nhập, API đọc và rollback khi xung đột. PL-08 đã merge và có ca logout xác nhận ghi thu hồi phiên trên MySQL. | **Mở.** Chạy phần còn lại của TC-27 trên môi trường bàn giao, gồm HTTPS, TLS có xác thực, thu đồng thời và phục hồi. Lưu cấu hình, SHA và log. |
| BM-05 | 15/12/2026 | Báo cáo quỹ từ thiện còn thiếu nguồn chứng từ chi đã xác minh từ BQT. [05 §4.3](05-kiem-thu.md#43-danh-sách-vấn-đề-và-điều-kiện-nghiệm-thu-còn-lại) | Nam, Ngạn · PL-32, PL-38 | Chờ dữ liệu BQT | Chưa kiểm trên bản bàn giao | **Theo dõi.** Kiểm số thu và chú thích thiếu nguồn chi theo UC016. Ghi tiếp khi có nguồn xác minh. |
| BM-06 | 15/12/2026 | AT-07 mới đo tuần tự trên 500 hộ. Còn thiếu số đo tải 1.000 hộ/200 phiên với dữ liệu 5 năm, UAT/SUS, RPO/RTO và uptime. [TC-28](05A-test-cases.md#32-đo-tải-nghiệm-thu-và-uptime) | Dũng điều phối, Hiếu, Nam, Đức Anh · PL-01, PL-37, PL-40, PL-42, PL-49 | Chờ môi trường và lượt đo | Pass · AT-07, phạm vi 500 hộ · TC-28 chưa chạy đủ | **Mở.** Uptime cần 7 ngày trên cấu hình được ghi nhận. Nếu dựng staging muộn, ghi rõ cửa sổ đo thực. |
| OBS-01 | 16/12/2026 | Cần xác minh hai lượt thu trên cùng hóa đơn và hai lượt gửi cùng mã chuyển khoản. Đường kiểm tra trước khi ghi có rủi ro với hai kết nối MySQL. [Logic thu và đối soát](../../bluemoon-web/app/services/billing_service.py) | Nam, Dũng · PL-18, PL-20, PL-24 | Chưa | Rà mã · Chưa chạy ca đồng thời | **Mở.** Chạy TC-15, TC-17 và TC-27 trên dữ liệu thử. Ghi số giao dịch, số dư và kết quả của cả hai yêu cầu. |
| OBS-02 | 16/12/2026 | File khóa Excel `~$` của kế hoạch vào Git tại `0afc018`. Ở `b1ba56b`, Git nhận diện nó được thay bằng file khóa của checklist. | Nam · Phát sinh ngoài kế hoạch | Đã gỡ file khóa khỏi nhánh tại `1bd1270`. | 16/12/2026 · Đã đối chiếu diff, cây tệp của commit và `git ls-files`. File khóa tạo lại khi mở Excel ở trạng thái untracked. | **Đã xử lý việc theo dõi trong Git.** Rà staged diff trước các commit hồ sơ. |
| OBS-03 | 16/12/2026 | Excel giữ khóa ghi khi cập nhật checklist. Chỉ lưu được vào file chính thức sau khi đóng workbook đang mở. | Nam · Phát sinh ngoài kế hoạch | Bản checklist đã chỉnh có trong `1bd1270`. Khi đồng bộ commit này, đóng workbook rồi lưu thành công. | 16/12/2026 · Đã đối chiếu đủ 49 dòng với mẫu và kiểm SHA `1bd1270` trong nhật ký commit. | **Đã xử lý.** Khi cập nhật đồng thời, thống nhất người đang ghi và mốc workbook trước khi lưu. |
| OBS-04 | 17/12/2026 | Đóng trễ hoặc đóng bù nhiều tháng cần tách kỳ hóa đơn `billing_month` và thời điểm ghi nhận tiền `paid_at`. Báo cáo theo kỳ hóa đơn dùng số đã đóng của từng hóa đơn, còn khi đối chiếu tiền nhận theo ngày thì dùng thời điểm ghi nhận | Nam · Trao đổi khi làm PL-04 | Đã làm rõ rằng thu bù giảm dư nợ của kỳ gốc và giữ số liệu đã chốt | Đã đối chiếu BR-05, BR-06, BR-09 và luồng ghi thu theo `invoice_id` | **Theo dõi.** Mỗi giao dịch phí bắt buộc hiện gắn một hóa đơn. Nếu cần xử lý một chuyển khoản cho nhiều kỳ, chốt quy tắc phân bổ riêng. [Luồng ghi thu](../../bluemoon-web/app/services/billing_service.py#L690) |
| OBS-05 | 18/12/2026 | Kích hoạt lại hộ, nhập hộ và tạo hộ đồng thời có thể tạo nhiều hộ hoạt động cùng căn. Xóa hộ cũ có thể đặt nhầm căn thành trống. Chuyển nhân khẩu đang là chủ hộ có thể để hộ cũ trỏ tới người ở hộ khác. | Đức Anh · PL-09 | Đã đưa kiểm tra và cập nhật trạng thái căn vào cùng giao dịch. Đã chặn chuyển chủ hộ sang hộ khác khi chưa chọn người thay. | **Pass** · Hồi quy PL-09 trên SQLite và MySQL 8.4.7. Hai yêu cầu cạnh tranh chỉ có một hộ hoạt động. Hóa đơn cũ giữ nguyên. | **Đã merge main.** Commit `c08af77` đã vào main qua PR #4 (`10168a8`). [05 §4.1](05-kiem-thu.md#pl-09--18122026) |
| OBS-06 | 18/12/2026 | Kiểm tra cư trú từng loại có thể bỏ sót khoảng giao nhau của cùng người. Kết thúc sớm bỏ toàn bộ khoảng cũ khỏi đối chiếu. Hai yêu cầu cùng lúc có thể vượt qua bước kiểm tra. | Đức Anh · PL-15 | Đã khóa nhân khẩu trong giao dịch, kiểm phần khoảng ngày thực tế và lưu ngày cũ, ngày mới cùng lý do thay đổi. | **Pass** · TC-07, SQLite và MySQL 8.4.7. | **Chờ duyệt.** [05 §4.1](05-kiem-thu.md#pl-15-và-pl-16--18122026) |
| OBS-07 | 18/12/2026 | Dòng trống làm lệch vị trí lỗi CSV/XLSX. Ngoại lệ khi kiểm tra dữ liệu có thể bị tính nhầm thành lỗi của một dòng. | Đức Anh · PL-16 | Đã thống nhất cách đọc dòng, kiểm lại trong giao dịch và để lỗi ghi rollback toàn lô. | **Pass** · TC-08, SQLite và MySQL 8.4.7. Lỗi ở dòng ghi thứ hai không để lại bản ghi hoặc lịch sử nhập thành công. | **Chờ duyệt.** [05 §4.1](05-kiem-thu.md#pl-15-và-pl-16--18122026) |

## Ý tưởng cải tiến có căn cứ

| Ngày | Căn cứ | Đề xuất để nhóm xem xét |
| --- | --- | --- |
| 16/12/2026 | OBS-02, OBS-03 | File khóa đã được gỡ tại `1bd1270`. Cân nhắc thêm mẫu bỏ qua file `~$` trong thư mục báo cáo để tránh stage lại. Phối hợp người ghi workbook để tránh khóa ghi hoặc hai bản cập nhật đồng thời. |
| 17/12/2026 | OBS-04 | Khi có nhu cầu nhận một chuyển khoản đóng bù nhiều kỳ, cân nhắc phân bổ một mã tham chiếu cho các hóa đơn được chọn. Cần xác nhận thứ tự phân bổ và cách hiển thị trên biên lai trước khi bổ sung vào kế hoạch. |
| 18/12/2026 | OBS-04 · Rà luồng ghi thu khi làm PL-11 | Thu tại quầy đang chặn khoản phí đã ngừng hiệu lực dù hóa đơn có thể còn nợ. Luồng cư dân gửi chuyển khoản theo hóa đơn dùng số dư của hóa đơn. Cần thống nhất cách thu bù khi khoản phí đã ngừng. [Luồng ghi thu](../../bluemoon-web/app/services/billing_service.py#L777) |

Ghi ý tưởng khi một phát hiện thực tế chỉ ra vấn đề có thể giải quyết hoặc cách làm có thể cải thiện. Giữ ghi chú ngắn kèm căn cứ, lợi ích dự kiến và mã issue nếu có. Ý tưởng được đưa vào kế hoạch sau khi người dùng duyệt.

## Đồng bộ khi có thay đổi

1. Cập nhật dòng issue khi phát hiện, quyết định, sửa hoặc kiểm lại vấn đề. Ghi ngày cập nhật, SHA/PR đã xác minh, ca test, môi trường và kết quả nếu có. Ghi riêng tình trạng sửa và tình trạng kiểm thử. Khi đóng, dẫn tới kết quả kiểm thử hoặc bằng chứng xử lý tương ứng.
2. Đối chiếu mã PL hoặc issue, diff, SHA/PR và minh chứng giữa ba file theo [AGENTS.md](../../AGENTS.md). Cập nhật phần tiến độ thực tế có liên quan trong kế hoạch. Mọi thay đổi nội dung kế hoạch cần được người dùng phê duyệt.
3. Ghi chi tiết kết quả kiểm thử theo SHA và môi trường trong [05 – Tài liệu kiểm thử](05-kiem-thu.md). Tại đây giữ kết luận, việc tiếp theo và đường dẫn minh chứng.
