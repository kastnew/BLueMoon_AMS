# 01 – Tài liệu dự án

**Đại học Bách khoa Hà Nội · Viện Công nghệ thông tin và Truyền thông**  
**Học phần** IT3180 – Nhập môn Công nghệ phần mềm · **Học kỳ** 20261 · **Nhóm** 20  
**Đề tài** Xây dựng phần mềm quản lý và thu phí ở chung cư BlueMoon  
**Phiên bản hồ sơ** 1.0 · **Mốc đối chiếu** 15/12/2026 · **Mã nguồn sản phẩm** `2cc07a7`

## Mục lục

1. [Kế hoạch phát hiện yêu cầu](#1-kế-hoạch-phát-hiện-yêu-cầu)
2. [Tuyên ngôn dự án](#2-tuyên-ngôn-dự-án)
3. [Kế hoạch dự án phần mềm](#3-kế-hoạch-dự-án-phần-mềm)
4. [Kế hoạch quản lý rủi ro](#4-kế-hoạch-quản-lý-rủi-ro)
5. [Tài liệu tham khảo](#5-tài-liệu-tham-khảo)

## 1. Kế hoạch phát hiện yêu cầu

### 1.1 Phạm vi và phương pháp

Nhóm dùng đề bài, mẫu sổ thu đóng góp và báo cáo khảo sát nội bộ để mô hình hóa quy trình. Các tình huống dưới đây là kịch bản phân tích dự án. Khi có buổi xác nhận với đại diện nghiệp vụ, kết quả sẽ được ghi kèm ngày, người tham gia và quyết định được thống nhất. [Đề bài, trang 1–3](<../topic_and_references/topic_and_report_format/20261 - Chu de BTL.pdf>) · [Khảo sát nội bộ](../../docs/04_Tai_lieu_Tim_hieu_Khao_sat_Yeu_cau_BlueMoon.md)

| Hoạt động | Người tham gia theo kế hoạch | Đầu vào và cách thực hiện | Sản phẩm |
| --- | --- | --- | --- |
| Đọc đề, nhận diện tác nhân và dữ liệu | Cả nhóm | Đọc tình huống BlueMoon và mẫu sổ thu. Tách phí bắt buộc, đóng góp tự nguyện và thu hộ | Danh sách nguồn, phạm vi V1/V2 |
| Mô phỏng công việc cuối tháng | PM, Tech Lead, Backend, QA, UI/UX | Diễn tập vai BQT, thủ quỹ và cư dân với dữ liệu mẫu. Ghi đầu vào, công cụ, khó khăn và đầu ra của từng bước | As-Is, Visionary, Raw Log |
| Chốt yêu cầu và tiêu chí | PM điều phối, cả nhóm rà soát | Nhóm các mong muốn theo Epic. Gắn mức ưu tiên, use case và cách kiểm chứng | Product Backlog, SRS, ma trận truy vết |
| Xác nhận qua demo | QA điều phối, thành viên đóng vai người sử dụng | Dùng cùng một bộ dữ liệu để đối chiếu thao tác, hóa đơn, biên lai, công nợ và báo cáo | Kịch bản demo, kết quả kiểm thử và vấn đề cần chốt |

### 1.2 Client’s Wish List

| Mã nguồn | Bên liên quan | Mong muốn được tổng hợp |
| --- | --- | --- |
| RAW-001, 002, 004, 010 | Cư dân | Xem hồ sơ hộ, gửi đề nghị cập nhật nhân khẩu và khai báo tạm trú |
| RAW-003, 005, 006 | Cư dân | Biết phải đóng khoản nào, kỳ nào, đã nộp và còn nợ bao nhiêu |
| RAW-007–009 | Cư dân | Nhận thông báo và theo dõi phản ánh hoặc đề nghị đã gửi |
| RAW-011–012, 022 | BQT, thủ quỹ | Tra cứu căn hộ, hộ và nhân khẩu từ một nguồn dữ liệu |
| RAW-013, 023, 025 | BQT, thủ quỹ | Thiết lập đơn giá, nhân diện tích với đơn giá và thu đóng góp theo số tiền tự nguyện |
| RAW-024, 026 | Thủ quỹ | Ghi thời điểm thu, theo dõi công nợ và chốt số liệu cuối kỳ |
| RAW-014–017 | BQT | Phân quyền tài khoản, lưu vết thao tác, công bố nội quy và xử lý yêu cầu |
| RAW-020–021 | BQT | Có bản sao lưu, khả năng phục hồi và log cảnh báo |
| RAW-027–030 | Cơ quan tiếp nhận | Có báo cáo cư trú, danh sách theo độ tuổi và số liệu quỹ phù hợp mục đích |
| Đề bài, trang 3 | BQT | Tính phí gửi xe từ phương tiện đăng ký và ghi nhận tiền điện, nước, internet từ thông báo của đơn vị cung cấp |
| RAW-018–019 | BQT | Ghi nhận khách vãng lai và sự cố an ninh trong giai đoạn phát triển sau |

### 1.3 As-Is Scenario

| Bước | Vai trò | Đầu vào | Xử lý và công cụ | Đầu ra hoặc vấn đề |
| --- | --- | --- | --- | --- |
| 1. Rà hộ | BQT | Sổ hộ, danh sách căn, diện tích | Cập nhật sổ hoặc bảng tính rời | Khó truy nguyên thông tin mới nhất |
| 2. Lập bảng phí | BQT, thủ quỹ | Danh sách hộ, đơn giá, kỳ thu | Tính bằng Excel và kiểm tra thủ công | Có thể sai diện tích, mức phí hoặc bỏ sót hộ |
| 3. Thông báo | BQT | Danh sách phải thu và hạn | Gửi thông báo theo quy trình hiện có | Việc đối chiếu thông báo với bảng phí mất thời gian |
| 4. Nhận tiền | Thủ quỹ | Tiền mặt hoặc thông tin chuyển khoản | Ghi sổ, xác nhận và cấp biên lai | Phải so lại mã hộ, kỳ thu và số tiền |
| 5. Tổng hợp | BQT, thủ quỹ | Biên lai, bảng phí, danh sách đóng góp | Đối chiếu và tổng hợp theo kỳ hoặc đợt | Khó làm lại báo cáo khi dữ liệu ở nhiều nơi |
| 6. Cung cấp thông tin cư trú | BQT | Yêu cầu của cơ quan chức năng và sổ cư trú | Tra cứu hộ, nhân khẩu và hồ sơ biến động | Mất công lọc theo thời gian và mục đích |

### 1.4 Visionary Scenario

| Bước | Vai trò | Hệ thống và đầu ra mong muốn |
| --- | --- | --- |
| 1. Chuẩn hóa danh sách | BQT | Nhập căn, hộ và nhân khẩu. Xem lỗi trước khi xác nhận nhập tệp |
| 2. Phát hành khoản phải thu | BQT, thủ quỹ | Chọn kỳ và khoản bắt buộc. Đối chiếu diện tích, đơn giá, số hộ và tổng phải thu trước khi phát hành |
| 3. Ghi nhận và tra cứu | Thủ quỹ, cư dân | Thu theo hóa đơn hoặc theo đợt tự nguyện. Cư dân xem số đã nộp của hộ mình |
| 4. Đóng kỳ | Thủ quỹ | Kiểm tra giao dịch chờ đối soát, chốt số liệu và nhắc hộ còn dư nợ |
| 5. Báo cáo | BQT | Lọc đúng kỳ, đối chiếu biên lai và danh sách nợ. Cung cấp báo cáo cư trú theo mục đích được yêu cầu |
| 6. Xử lý thay đổi | Cư dân, BQT | Cư dân gửi yêu cầu, BQT đối chiếu hồ sơ và duyệt trước khi hệ thống cập nhật |

### 1.5 Raw Log và câu hỏi nghiệp vụ

| Mã | Vấn đề cần chốt | Quy tắc sử dụng trong hồ sơ | Căn cứ hoặc bước xác nhận |
| --- | --- | --- | --- |
| RL-01 | Đăng ký và tài khoản được cấp | Tách tài khoản nội bộ do BQT quản lý khỏi yêu cầu đăng ký chờ duyệt. Quyền chỉ có hiệu lực sau khi tài khoản hoạt động | Đề bài và UC001–UC004 |
| RL-02 | Đơn giá phí bắt buộc | Tính theo diện tích và đơn giá áp dụng cho kỳ. Lưu đơn giá trên hóa đơn. Mức 6.000 và 7.000 đ/m² là dữ liệu demo | Đề bài và UC010–UC011 |
| RL-03 | Thu tự nguyện | Ghi khoản đã đóng theo quỹ và thời điểm ghi nhận. Dư nợ chỉ tính từ hóa đơn bắt buộc | Đề bài và UC014–UC016 |
| RL-04 | Số liệu sau chốt sổ | Giữ số liệu tại thời điểm chốt, cho phép thu bổ sung và hiển thị dư nợ hiện tại | UC015 và thiết kế `debt_closings` |
| RL-05 | Nguồn tiền chi quỹ | Báo cáo ghi rõ khi thiếu số chi đã xác minh | Xác nhận nguồn với BQT hoặc thủ quỹ nếu mở rộng báo cáo thu–chi |
| RL-06 | Nền tảng bàn giao | Ứng dụng Web Python/Starlette chạy trên máy demo. MySQL 8.x cục bộ lưu dữ liệu dùng chung. SQLite hỗ trợ kiểm thử và chạy demo nhanh với dữ liệu mẫu | Trình bày lựa chọn Web với giảng viên và tái lập cấu hình theo hướng dẫn 05B |
| RL-07 | Phí ô tô | Giữ nguyên vấn đề cần xác nhận vì đề ghi “1.200.000 nghìn đồng”. Đơn vị phải được xác nhận trước khi cấu hình V2 | Đề bài, trang 3 |

### 1.6 Yêu cầu phi chức năng thô

| Mã | Mục tiêu thiết kế | Cách kiểm chứng |
| --- | --- | --- |
| NFR-01 | Tra cứu, lập kỳ và báo cáo phản hồi ổn định trên bộ dữ liệu demo có nhiều hộ và nhiều kỳ | Chạy ba thao tác trên máy demo, ghi quy mô, số liệu và thời gian thực tế |
| NFR-02 | Xác thực, khóa sau 5 lần sai và giới hạn dữ liệu theo vai trò/hộ | Ca đăng nhập, khóa, thu hồi phiên và truy cập theo vai trò |
| NFR-03 | Đối chiếu chính xác tiền, ghi thu và cập nhật hóa đơn trong cùng giao dịch | So hóa đơn, giao dịch, biên lai và báo cáo. Kiểm tra rollback và lập kỳ trùng |
| NFR-04 | Giao diện tiếng Việt, quy trình thu chuẩn gồm chọn hộ, chọn khoản và xác nhận | Một thành viên kiểm chéo thao tác theo các vai trò demo và ghi vướng mắc |
| NFR-05 | Sao lưu khi tới hạn trong lúc ứng dụng chạy. BQT kiểm tra và phục hồi dữ liệu, chứng từ cùng mốc | Kiểm lịch, cảnh báo và một lần diễn tập từ gói hợp lệ trên đích riêng. Kiểm tra xử lý gói lỗi |
| NFR-06 | Cài đặt và khởi động lại ứng dụng cục bộ với dữ liệu giả lập; dữ liệu đã ghi vẫn đọc được sau khi khởi động lại | Chạy theo 05B, kiểm tra sức khỏe ứng dụng, đăng nhập và đọc lại một hóa đơn mẫu |

## 2. Tuyên ngôn dự án

### 2.1 Thông tin chung và mục tiêu

**Tên dự án** BlueMoon AMS – Quản lý và thu phí chung cư BlueMoon.  
**Thời gian kế hoạch** 01/10–30/12/2026.  
**Mục tiêu** Đưa dữ liệu căn hộ, hộ, nhân khẩu và thu phí về cùng quy trình. Hoàn thiện bốn luồng nghiệm thu gồm đăng ký tài khoản, tạo khoản thu, thu phí và thống kê đóng góp. Từng luồng có yêu cầu, thiết kế, màn hình và ca kiểm thử liên kết với nhau.

### 2.2 Đội ngũ thực hiện

| Thành viên | Vai trò | Trách nhiệm |
| --- | --- | --- |
| Phạm Duy Hiếu | PM, Scrum Master, Developer | Điều phối, xác thực và phân quyền, thông báo, audit, CI và bàn giao |
| Hoàng Trọng Đức Anh | Backend & Database Engineer | Căn hộ, hộ, nhân khẩu, cư trú, đồng thiết kế schema/API và phần phương tiện ở V2 |
| Lê Quang Dũng | QA & Documentation Lead | Kế hoạch, ca kiểm thử và dữ liệu mẫu, bằng chứng chạy, theo dõi lỗi, hồ sơ và slide |
| Nguyễn Lê Nam | Tech Lead, Backend & Database Engineer | Kiến trúc, phí, thanh toán, công nợ, schema/API và SDD. Thiết kế thu hộ và gửi xe ở V2 |
| Nguyễn Trung Ngạn | Frontend, UI/UX & Reporting | Giao diện nghiệp vụ, dashboard, báo cáo, xuất tệp và kịch bản demo |

### 2.3 Các bên liên quan, phạm vi và giả định

| Bên liên quan | Trách nhiệm hoặc nhu cầu |
| --- | --- |
| Ban quản trị | Quản lý tài khoản và cư trú, định nghĩa khoản thu và xem báo cáo |
| Thủ quỹ | Lập kỳ, thu phí, đối soát, cấp biên lai và chốt sổ |
| Cư dân | Xem hồ sơ và khoản thu của hộ, gửi yêu cầu, nhận thông báo |
| Cơ quan chức năng | Tiếp nhận báo cáo do BQT chuẩn bị khi có yêu cầu |
| Giảng viên | Đánh giá mức đáp ứng đề bài và bộ hồ sơ theo các mốc học phần |

V1 bao gồm ba phân hệ trong tuyên ngôn nội bộ, gồm người dùng và hệ thống, căn hộ và cư trú, tài chính và báo cáo. Phí gửi xe và thu hộ điện, nước, internet thuộc V2. Khách vãng lai và sự cố an ninh là hướng mở rộng do nhóm đề xuất. Dữ liệu nghiệm thu học phần dùng bộ mẫu có thể tái tạo. Thông tin hỗ trợ triển khai thực tế, biểu mẫu chính thức và nguồn chi quỹ phụ thuộc vào BQT. Mức 100 triệu đồng trong tuyên ngôn nội bộ là dự toán của tình huống học tập. [Tuyên ngôn nội bộ](../../docs/01_Tai_lieu_Tuyen_ngon_Du_an_BlueMoon.md)

**Định hướng triển khai cập nhật ngày 16/12/2026.** Nhóm 20 chỉ triển khai ứng dụng Web trong giai đoạn hiện tại. BQT, thủ quỹ và cư dân thao tác qua trình duyệt. Công việc phát triển Desktop được tạm gác. [Thiết kế](03-thiet-ke.md) · [Hướng dẫn chạy demo Web](05B-huong-dan-cai-dat.md)

### 2.4 Sản phẩm bàn giao, truyền thông và xác nhận

| Sản phẩm | Nội dung | Người điều phối |
| --- | --- | --- |
| Hồ sơ 01, 02 | Charter, kế hoạch, rủi ro, khai phá yêu cầu và SRS | Hiếu, Dũng |
| Hồ sơ 03 | Kiến trúc, mô hình dữ liệu, lớp, trình tự, API, giao diện | Nam, Đức Anh, Ngạn |
| Hồ sơ 04 | Mã nguồn Web theo commit, schema, dữ liệu mẫu và hướng dẫn khởi chạy qua trình duyệt | Hiếu, Nam, Đức Anh |
| Hồ sơ 05 | Test plan, ca kiểm thử, kết quả, lỗi và hướng dẫn cài đặt | Dũng |
| Hồ sơ 06 | Báo cáo tổng hợp, slide và nội dung bảo vệ | Cả nhóm |

PM cập nhật đầu việc khi lập sprint, điều phối review khi kết thúc sprint và tập hợp nội dung ở các mốc 30/11, 15/12, 30/12. Khi đổi yêu cầu, người phụ trách ghi nguồn thay đổi, ảnh hưởng lên SRS, schema/API, ca kiểm thử và người xác nhận. Khi bàn giao, PM rà danh mục và link, Tech Lead đối chiếu mã nguồn với SDD, QA đối chiếu kết quả với phiên bản. Mốc UAT và phê duyệt được ghi nhận bằng biên bản khi có xác nhận.

## 3. Kế hoạch dự án phần mềm

### 3.1 WBS theo sản phẩm bàn giao

![H?nh 01.1. WBS theo sản phẩm bàn giao](figures/01-wbs.svg)

*H?nh 01.1. WBS theo sản phẩm bàn giao*

<details>
<summary>M? Mermaid</summary>

```mermaid
flowchart LR
    P["BlueMoon AMS"]
    P --> A["1. Quản lý dự án"]
    P --> B["2. Sản phẩm phần mềm"]
    P --> C["3. Kiểm thử và bàn giao"]
    A --> A1["1.1 Charter, WBS, rủi ro"]
    A --> A2["1.2 Elicitation, backlog, SRS"]
    B --> B1["2.1 Tài khoản và hệ thống"]
    B --> B2["2.2 Căn hộ và cư trú"]
    B --> B3["2.3 Thu phí và báo cáo"]
    B --> B4["2.4 SDD, dữ liệu, giao diện"]
    C --> C1["3.1 Kế hoạch, ca và kết quả kiểm thử"]
    C --> C2["3.2 Bộ chạy demo và hướng dẫn"]
    C --> C3["3.3 Báo cáo tổng hợp và trình bày"]
    classDef root fill:#153457,color:#fff,stroke:#153457
    classDef branch fill:#eaf3fc,stroke:#5482a8,color:#132d44
    class P root
    class A,B,C branch
```

</details>

Theo quy trình, nhóm thu thập yêu cầu → thiết kế → hiện thực → kiểm thử → bàn giao. Trong từng sprint, nhóm lấy một lát nghiệp vụ qua đủ giao diện, API, dữ liệu và kiểm thử. Các lỗi nghiệp vụ và chênh lệch tài liệu quay lại backlog để được rà soát trong vòng tiếp theo.

### 3.2 Product Backlog và kế hoạch sprint

| PBI | Epic và user story | Tiêu chí chấp nhận | Mức / sprint |
| --- | --- | --- | --- |
| PBI-01 | Tài khoản. BQT cần duyệt đăng ký và cấp quyền cho người dùng | Tài khoản chờ chưa dùng được. Tài khoản đã duyệt nhận đúng quyền theo vai trò (UC001–004) | Must / S1 |
| PBI-02 | Hồ sơ. BQT cần quản lý căn hộ, hộ, nhân khẩu và cư trú | Tra đúng hộ và tìm được lịch sử cư trú. Ngày và định danh được kiểm tra (UC005–006) | Must / S1 |
| PBI-03 | Nhập liệu. BQT cần chuyển dữ liệu bảng tính | Xem trước lỗi và chỉ cập nhật dữ liệu khi xác nhận lô hợp lệ (UC007) | Should / S1 |
| PBI-04 | Khoản thu. BQT cần thiết lập phí và quỹ | Lưu tên, loại, đơn giá và thời gian áp dụng (UC010) | Must / S2 |
| PBI-05 | Lập kỳ. Thủ quỹ cần biết mỗi hộ phải thu bao nhiêu | Phí theo diện tích × đơn giá, giữ bản ghi đơn giá và tránh phát hành trùng (UC011–012) | Must / S2 |
| PBI-06 | Thu phí. Thủ quỹ cần ghi nhận số tiền nhận được | Cập nhật đúng hóa đơn, cấp biên lai, ghi riêng khoản tự nguyện (UC013–014) | Must / S2 |
| PBI-07 | Chốt sổ. Thủ quỹ cần khóa số liệu của kỳ | Ghi ảnh chụp số liệu và hiển thị riêng dư nợ hiện tại (UC015) | Should / S2 |
| PBI-08 | Báo cáo. BQT cần nắm số đã thu và dữ liệu cư trú | Bộ lọc kỳ cho tổng đúng và kết quả xuất khớp màn hình. Báo cáo cư trú theo đúng đối tượng (UC016) | Must / S2 |
| PBI-09 | Maker–Checker. Cư dân cần đề nghị thay đổi hồ sơ | Duyệt hợp lệ mới cập nhật. Hồ sơ nguồn thay đổi phải được đối chiếu (UC008–009) | Should / S3 |
| PBI-10 | Thông báo. BQT cần công bố nội quy và nhắc phí | Người xem nhận đúng đối tượng trong thời gian hiệu lực (UC017–018) | Should / S3 |
| PBI-11 | Giám sát. BQT cần theo dõi thao tác và phục hồi dữ liệu | Có log, kiểm tra bản sao lưu và phục hồi được bộ dữ liệu kiểm thử (UC019–020) | Should / S3 |
| PBI-12 | Phương tiện. BQT cần tính phí gửi xe theo tháng | Hóa đơn dựa trên phương tiện đăng ký và đơn giá đã xác nhận | V2 |
| PBI-13 | Thu hộ. Thủ quỹ cần ghi nhận thông báo điện, nước, internet | Lưu nguồn thông báo và số tiền theo hộ, loại dịch vụ và kỳ | V2 |
| PBI-14 | Vận hành khác. BQT cần quản lý khách và sự cố | Lưu hồ sơ và tra cứu theo thời gian | Roadmap mở rộng |

| Sprint | Mục tiêu | Sprint Backlog và đầu mối | Điều kiện review |
| --- | --- | --- | --- |
| S1 | Truy cập đúng quyền và có dữ liệu để thu phí | PBI-01: Hiếu phụ trách duyệt và phiên. PBI-02–03: Đức Anh phụ trách schema, lọc và nhập. Ngạn dựng giao diện, Dũng kiểm tra theo vai trò | Demo đăng ký → duyệt → đăng nhập → tra cứu và cập nhật cư trú |
| S2 | Có thể thu, đối soát và báo cáo cùng một kỳ | PBI-04–07: Nam phụ trách quy tắc phí, thanh toán và công nợ. PBI-08: Nam và Ngạn nối dữ liệu báo cáo với UI/CSV. Dũng chuẩn hóa số kiểm tra | Đối chiếu hóa đơn, biên lai, số dư và tổng quỹ theo điều kiện đã chọn |
| S3 | Theo dõi thay đổi và vận hành bản demo | PBI-09: Đức Anh, Nam và Ngạn nối ticket với hồ sơ/giao diện. PBI-10–11: Hiếu và Nam xử lý thông báo, audit, sao lưu. Dũng ghi kết quả | Duyệt yêu cầu, nhận thông báo và diễn tập phục hồi dữ liệu |

### 3.3 Bảng công việc và lịch trình

| WBS | Gói công việc | Phụ trách theo vai trò | Thời gian kế hoạch | Phụ thuộc | Đầu ra/điều kiện kết thúc |
| --- | --- | --- | --- | --- | --- |
| 1.1 | Khởi tạo, charter, WBS, rủi ro | Hiếu, Dũng | 01–08/10 | — | Chốt phạm vi và đầu mối |
| 1.2 | Elicitation, Product Vision, backlog, SRS | Dũng, cả nhóm | 05–25/10 | 1.1 | Bảng có nguồn, mã UC và ưu tiên |
| 2.4 | Thiết kế tổng thể UI, API và dữ liệu | Nam, Đức Anh, Ngạn | 16–25/10 | 1.2 | Sơ đồ tầng, schema và màn hình |
| 2.1–2.2 | S1 – Đăng nhập, phân quyền, cư trú | Hiếu, Đức Anh, Ngạn | 26/10–14/11 | 2.4 | Duyệt tài khoản, CRUD và tra cứu |
| 2.3 | S2 – Lập kỳ, thu phí, báo cáo | Nam, Ngạn, Dũng | 05–25/11 | 2.4, dữ liệu căn/hộ từ S1 | Chạy được luồng qua hóa đơn, biên lai và báo cáo |
| 2.1 và 2.2 | S3 – Thông báo, ticket, sao lưu | Hiếu, Đức Anh, Nam | 19–28/11 | S1, S2 | Duyệt yêu cầu, cảnh báo và diễn tập sao lưu |
| 3.1 | Kiểm thử tích hợp, UAT 1 và UAT 2 | Dũng, cả nhóm | 26/11–15/12 | S1–S3 | Báo cáo kết quả, lỗi, biên bản nếu đã xác nhận |
| 3.2–3.3 | Sửa lỗi, kiểm thử lại và đóng gói demo Web cùng hồ sơ | Hiếu, Nam, Dũng, Ngạn, Đức Anh | 16–30/12 | 3.1 | Gói Web chạy được qua trình duyệt, mã nguồn và hồ sơ cùng phiên bản |

![H?nh 01.2. Gantt kế hoạch học kỳ](figures/01-gantt.svg)

*H?nh 01.2. Gantt kế hoạch học kỳ*

<details>
<summary>M? Mermaid</summary>

```mermaid
gantt
    title Lịch trình kế hoạch học kỳ 20261
    dateFormat YYYY-MM-DD
    axisFormat %d/%m
    section Chuẩn bị
    Khởi tạo và khai phá yêu cầu  :2026-10-01, 2026-10-16
    SRS và thiết kế               :2026-10-16, 2026-10-26
    section Hiện thực
    S1 Tài khoản và cư trú        :2026-10-26, 2026-11-15
    S2 Tài chính và báo cáo       :2026-11-05, 2026-11-26
    S3 Ticket và hệ thống         :2026-11-19, 2026-11-29
    section Kiểm thử và bàn giao
    Kiểm thử và hiệu chỉnh        :2026-11-26, 2026-12-16
    UAT 1 theo kế hoạch          :milestone, 2026-11-30, 0d
    UAT 2 theo kế hoạch          :milestone, 2026-12-15, 0d
    Hoàn thiện gói nộp            :2026-12-16, 2026-12-30
    Bàn giao theo kế hoạch       :milestone, 2026-12-30, 0d
```

</details>

Một hạng mục đủ điều kiện đóng khi có mã PBI/UC, người phụ trách, đường dẫn mã hoặc tài liệu, kết quả kiểm thử và SHA/PR làm bằng chứng. Kế hoạch Git theo dõi SHA, tác giả, PR và đầu việc tương ứng. Số commit không phải merge trên `main` lấy từ lịch sử tại mốc nộp. Các đầu việc cuối tập trung đối chiếu số liệu nhiều kỳ, cài và kiểm chéo bản demo, diễn tập phục hồi, ghi bằng chứng và hoàn tất hồ sơ. [Báo cáo kiểm thử](05-kiem-thu.md) · [Kế hoạch Git 8 ngày](BlueMoon_Nhom20_Ke_hoach_Phan_cong_Git_8_ngay.xlsx) · [Mẫu checklist đóng góp](../topic_and_references/topic_and_report_format/20261_IT3180_Nhom_XX_Checklist_Template.xlsx)

## 4. Kế hoạch quản lý rủi ro

### 4.1 Quy tắc đánh giá

Xác suất P và tác động I có ba mức. P1 là ít khả năng, P2 là có khả năng, P3 là khả năng cao. I1 là xử lý trong đầu việc, I2 là ảnh hưởng sprint hoặc một đầu ra, I3 là ảnh hưởng tính đúng số liệu hoặc khả năng bàn giao. Ưu tiên tính theo P × I. Điểm 1–2 theo dõi, 3–4 lên phương án, 6 xử lý trước bàn giao, 9 xử lý ngay.

| P \ I | 1 | 2 | 3 |
| --- | ---: | ---: | ---: |
| 1 | 1 | 2 | 3 |
| 2 | 2 | 4 | 6 |
| 3 | 3 | 6 | 9 |

### 4.2 Danh mục rủi ro

| Mã | Rủi ro và dấu hiệu | P × I | Người theo dõi | Phòng ngừa và phương án ứng phó |
| --- | --- | ---: | --- | --- |
| R01 | Nền tảng Web khác định hướng Java desktop trong đề | 3×3 | Hiếu, Nam | Trình bày lựa chọn Web với giảng viên và dùng kịch bản demo để chứng minh các luồng nghiệp vụ đáp ứng đề |
| R02 | MySQL có schema nhưng lỗi khởi tạo hoặc không chạy đủ luồng | 3×3 | Nam, Đức Anh | Kiểm tra cài sạch, dữ liệu mẫu, đăng xuất, lập kỳ, thu, báo cáo, backup/restore trên MySQL trước khi xác nhận hỗ trợ |
| R03 | Sai số hoặc sai kỳ trong báo cáo quỹ | 3×3 | Nam, Ngạn, Dũng | Dùng dữ liệu nhiều tháng có tổng chuẩn. Rà hóa đơn, khoản đã thu, CSV và biểu đồ trên cùng bộ lọc |
| R04 | Dữ liệu cư trú thiếu hoặc trùng định danh | 2×2 | Đức Anh | Dùng mẫu nhập chuẩn, thử preview, thông báo theo dòng và lưu dấu vết lô nhập |
| R05 | Nhầm quyền giữa BQT, thủ quỹ và cư dân | 2×3 | Hiếu, Dũng | Rà quyền API và phạm vi hộ. Diễn tập với ít nhất hai hộ mẫu |
| R06 | Mất dữ liệu hoặc phục hồi không đồng bộ | 2×3 | Nam, Hiếu | Sao lưu, xác minh và diễn tập restore. Đo riêng thời gian và kiểm tra cả tài liệu đính kèm nếu có |
| R07 | Thời gian phản hồi tăng khi dữ liệu lớn | 2×2 | Nam, Dũng | Đo thao tác trên bộ demo. Dùng bộ 500 hộ khi cần khảo sát thêm. Kiểm riêng hai phiên ghi thu trên cùng hóa đơn để đối chiếu số tiền |
| R08 | SRS, UML, API và test dùng lệch mã use case | 2×3 | Dũng, Nam | Dùng danh mục UC trong SRS nộp và ma trận truy vết. Đối chiếu commit trước khi cập nhật |
| R09 | Quy tắc chi quỹ hoặc phí xe chưa được xác nhận | 2×2 | Hiếu, Nam | Lưu câu hỏi trong Raw Log. Ghi điều kiện trước khi triển khai hoặc báo cáo số chi |
| R10 | Chậm tiến độ hoặc thiếu người ở mốc bảo vệ | 2×2 | Hiếu | Ghép cặp bàn giao giữa backend, UI và QA. Ưu tiên luồng đề bắt buộc, giao người thay thế |
| R11 | Kiểm chéo và khả năng tái lập demo thiếu bằng chứng | 2×2 | Dũng, Ngạn | Dùng cùng kịch bản theo vai trò, ghi bước thao tác, phản hồi và kết quả đọc lại dữ liệu sau khi khởi động lại |
| R12 | Vượt phạm vi do triển khai sớm V2 hoặc thêm tích hợp | 2×2 | Hiếu | Ghi V2 trong backlog riêng. Chỉ bổ sung khi luồng V1 và hồ sơ đã đạt tiêu chí |

PM rà bảng ở cuối sprint và khi chuẩn bị bàn giao. R01–R03 là các vấn đề hiện hữu tại mốc hồ sơ. R04–R12 được kiểm tra lại theo kết quả thử nghiệm và biên bản ở từng mốc. [Kế hoạch rủi ro nội bộ](../../docs/03_Tai_lieu_Quan_ly_Rui_ro_Du_an_BlueMoon.md)

## 5. Tài liệu tham khảo

- Đề bài, yêu cầu giao nộp và mẫu checklist. [Hướng dẫn thư mục BTL](<../topic_and_references/references/00 - Huong dan thu muc bai tap lon.docx>)
- Tham khảo cấu trúc Project Charter, WBS, kế hoạch Agile và thu thập yêu cầu ở Nhóm 12. [Tài liệu dự án Nhóm 12](<../topic_and_references/references/01 - Tai lieu du an/>)
- Hồ sơ liên kết của Nhóm 20. [Phân tích yêu cầu](02-phan-tich-yeu-cau.md) · [Thiết kế](03-thiet-ke.md) · [Kiểm thử](05-kiem-thu.md)
