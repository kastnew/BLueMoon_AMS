# Nhật ký vấn đề · BlueMoon AMS · Nhóm 20

**Khởi tạo 16/12/2026** · Mốc sản phẩm `main@2cc07a7` · Mốc hồ sơ `bang-phan-cong@0afc018`

[Kế hoạch Git 8 ngày](BlueMoon_Nhom20_Ke_hoach_Phan_cong_Git_8_ngay.xlsx) · [Checklist đóng góp](20261_IT3180_Nhom_20_Checklist.xlsx) · [Kết quả kiểm thử](05-kiem-thu.md) · [Đặc tả ca kiểm thử](05A-test-cases.md)

## Vấn đề và điểm cần theo dõi

| Mã | Ngày ghi nhận | Vấn đề và căn cứ | Phụ trách · Việc liên quan | Đã sửa? | Đã kiểm? | Theo dõi / Điều kiện đóng |
| --- | --- | --- | --- | --- | --- | --- |
| BM-01 | 15/12/2026 | Tháng 11/2026 lệch **800.000 đ** giữa bộ lọc một tháng và khoảng 11–11. SM-06 ghi 3.250.000 đ và 2.450.000 đ. [05 §4.2](05-kiem-thu.md#42-kiểm-tra-giao-diện-và-đối-soát-số-liệu) | Nam, Ngạn · PL-04, PL-12, PL-32 | Chưa | **Fail** · SM-06, SQLite | **Mở.** Chạy lại TC-20. Màn hình và CSV cùng cho 2.450.000 đ với cả hai bộ lọc. |
| BM-02 | 15/12/2026 | Lập kỳ lọc trạng thái hoạt động. Cần áp dụng ngày hiệu lực và lưu lịch sử đơn giá theo TC-11–12. Trường hợp kỳ chưa lập có hai mức giá cần chốt quy tắc trước khi sửa. [05 §4.3](05-kiem-thu.md#43-danh-sách-vấn-đề-và-điều-kiện-nghiệm-thu-còn-lại) | Nam · PL-10, PL-17 | Chưa | Rà mã · Chưa chạy đủ TC-11–12 | **Mở.** Kiểm ngày bắt đầu/kết thúc, giữ giá hóa đơn đã lập và áp dụng đúng mức giá cho kỳ mới. |
| BM-03 | 15/12/2026 | Thu tại quầy có kiểm hộ của hóa đơn. Cần kiểm thêm loại phí gửi lên khớp loại phí trên hóa đơn. [05 §4.3](05-kiem-thu.md#43-danh-sách-vấn-đề-và-điều-kiện-nghiệm-thu-còn-lại) | Nam · PL-11 | Chưa | Rà mã · Chưa chạy ca sai loại phí | **Mở.** Yêu cầu sai loại phí bị từ chối. Số đã thu, nợ, nhật ký và báo cáo giữ nguyên. |
| BM-04 | 15/12/2026 | MySQL còn vướng seed, kiểu bản ghi, SQL và sao lưu. Cần khôi phục cả DB lẫn chứng từ cùng mốc. [05 §4.3](05-kiem-thu.md#43-danh-sách-vấn-đề-và-điều-kiện-nghiệm-thu-còn-lại) | Đức Anh, Hiếu · PL-02–03, PL-08, PL-21, PL-23, PL-29–30, PL-42 | Chưa | SQLite có bằng chứng một phần · TC-27 chưa chạy | **Mở.** Test cài sạch, HTTPS, MySQL/TLS và phục hồi ở đích thử. Lưu cấu hình, SHA và log. |
| BM-05 | 15/12/2026 | Báo cáo quỹ từ thiện còn thiếu nguồn chứng từ chi đã xác minh từ BQT. [05 §4.3](05-kiem-thu.md#43-danh-sách-vấn-đề-và-điều-kiện-nghiệm-thu-còn-lại) | Nam, Ngạn · PL-32, PL-38 | Chờ dữ liệu BQT | Chưa kiểm trên bản bàn giao | **Theo dõi.** Kiểm số thu và chú thích thiếu nguồn chi theo UC016. Ghi tiếp khi có nguồn xác minh. |
| BM-06 | 15/12/2026 | AT-07 mới đo tuần tự trên 500 hộ. Còn thiếu số đo tải 1.000 hộ/200 phiên với dữ liệu 5 năm, UAT/SUS, RPO/RTO và uptime. [TC-28](05A-test-cases.md#32-đo-tải-nghiệm-thu-và-uptime) | Dũng điều phối, Hiếu, Nam, Đức Anh · PL-01, PL-37, PL-40, PL-42, PL-49 | Chờ môi trường và lượt đo | Pass · AT-07, phạm vi 500 hộ · TC-28 chưa chạy đủ | **Mở.** Uptime cần 7 ngày trên cấu hình được ghi nhận. Nếu dựng staging muộn, ghi rõ cửa sổ đo thực. |
| OBS-01 | 16/12/2026 | Cần xác minh hai lượt thu trên cùng hóa đơn và hai lượt gửi cùng mã chuyển khoản. Đường kiểm tra trước khi ghi có rủi ro với hai kết nối MySQL. [Logic thu và đối soát](../../bluemoon-web/app/services/billing_service.py) | Nam, Dũng · PL-18, PL-20, PL-24 | Chưa | Rà mã · Chưa chạy ca đồng thời | **Mở.** Chạy TC-15, TC-17 và TC-27 trên dữ liệu thử. Ghi số giao dịch, số dư và kết quả của cả hai yêu cầu. |
| OBS-02 | 16/12/2026 | File khóa tạm Excel bắt đầu bằng `~$` đã vào lịch sử tại `0afc018` và đang được gỡ trong bản làm việc. | Nam · Phát sinh ngoài kế hoạch | Đã gỡ trong bản làm việc | Đã đối chiếu Git · Chờ kiểm diff trước commit | **Mở.** Xác nhận commit gỡ file tạm. Kiểm danh sách file staged khi cập nhật các workbook. |

## Cập nhật sau mỗi commit

1. Đọc SHA, tác giả, nhánh và diff. Dùng `git show --format=fuller --stat --name-status <SHA>` để rà đầu việc. Kiểm lại nội dung diff ở các file có thay đổi.
2. Cập nhật **kế hoạch 8 ngày** tại mã PL liên quan. Ghi phần đã làm, phần còn lại, trạng thái, % và PR/minh chứng. Với việc phát sinh, ghi mã issue và chỉ sửa lịch/phân công nếu việc đó ảnh hưởng kế hoạch.
3. Ghi commit thật vào **checklist đóng góp**, kể cả phát sinh ngoài kế hoạch. Khi merge, bổ sung dữ liệu PR đã xác minh và đếm lại non-merge commit trên `main` theo tác giả/email. Mỗi SHA chỉ góp một lần vào số liệu.
4. Cập nhật **nhật ký vấn đề** nếu phát hiện, sửa hoặc kiểm lại vấn đề. Kể cả khi phát hiện và sửa trong cùng commit, ghi ngày, mã việc, SHA sửa, kết quả kiểm và trạng thái. Ghi riêng câu hỏi chờ quyết định và test chưa chạy. Khi đóng, gắn log hoặc ca kiểm đã đạt. Nếu cùng commit xử lý nhiều vấn đề, mỗi dòng trỏ tới cùng SHA.
5. Trước khi bàn giao, đối chiếu **mã PL hoặc issue ↔ SHA/PR ↔ ca kiểm thử** giữa ba file. Ghi kết quả chạy chi tiết theo SHA và môi trường trong [05 – Tài liệu kiểm thử](05-kiem-thu.md).
