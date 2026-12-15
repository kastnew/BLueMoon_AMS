# 02 – Phân tích và đặc tả yêu cầu phần mềm

**Đại học Bách khoa Hà Nội · Viện Công nghệ thông tin và Truyền thông**  
**Học phần** IT3180 – Nhập môn Công nghệ phần mềm · **Học kỳ** 20261 · **Nhóm** 20  
**Đề tài** Xây dựng phần mềm quản lý và thu phí ở chung cư BlueMoon  
**Phiên bản SRS** 1.0 · **Mốc đối chiếu** 15/12/2026 · **Mã nguồn sản phẩm** `2cc07a7`

## Mục lục

1. [Giới thiệu](#1-giới-thiệu)
2. [Mô tả tổng quan](#2-mô-tả-tổng-quan)
3. [Đặc tả các chức năng](#3-đặc-tả-các-chức-năng)
4. [Các yêu cầu khác](#4-các-yêu-cầu-khác)
5. [Ma trận truy vết](#5-ma-trận-truy-vết)

## 1. Giới thiệu

### 1.1 Mục đích

Tài liệu đặc tả tác nhân, quy trình, dữ liệu và tiêu chí nghiệm thu của BlueMoon AMS. Ban quản trị (BQT) và thủ quỹ dùng tài liệu để đối chiếu nghiệp vụ. Nhóm phát triển dùng mã use case xuyên suốt thiết kế, mã nguồn và kiểm thử.

### 1.2 Bối cảnh và phạm vi

Chung cư BlueMoon có 30 tầng tại ngã tư Văn Phú. BQT lập danh sách thu theo hộ hằng tháng, quản lý phí dịch vụ, phí quản lý, các đợt đóng góp và thông tin người cư trú. Quy trình hiện tại dùng sổ giấy và Excel. Vấn đề chính là đối chiếu diện tích, đúng hộ, kỳ thu, số đã nộp và danh sách cư trú từ các bảng rời. [Đề bài, trang 1–3](<../topic_and_references/topic_and_report_format/20261 - Chu de BTL.pdf>)

| Phạm vi | Nội dung |
| --- | --- |
| Đề bài V1.0 | Đăng ký/cấp tài khoản, đăng nhập, hồ sơ và đổi mật khẩu. Quản lý căn hộ, hộ, nhân khẩu và biến động. Tạo khoản thu, thu phí, tìm kiếm và thống kê |
| Mở rộng V1 của Nhóm 20 | Vai trò BQT/thủ quỹ/cư dân, nhập CSV/Excel, công nợ và chốt sổ, yêu cầu có phê duyệt, thông báo trong ứng dụng, audit, backup/restore |
| Đề bài V2.0 | Phí gửi xe theo phương tiện đăng ký, xe máy 70.000 đ/xe/tháng. Cần xác nhận cách ghi đơn vị của phí ô tô ở đề. Phí điện, nước, internet thu hộ theo thông báo nhà cung cấp |
| Roadmap bổ sung | Khách vãng lai và sự cố an ninh theo yêu cầu khai phá của nhóm |

Đề dự kiến ứng dụng Java desktop và MySQL tập trung. Bản hiện thực đối chiếu là Python Web với SQLite mặc định. Nhóm có schema và adapter MySQL, còn kết quả vận hành MySQL là hạng mục xác minh bàn giao. Trạng thái triển khai và thay đổi kiến trúc được ghi trong SDD. [Thiết kế](03-thiet-ke.md)

### 1.3 Từ điển thuật ngữ

| Thuật ngữ | Diễn giải |
| --- | --- |
| Căn hộ / hộ / nhân khẩu | Đơn vị sử dụng có diện tích / nhóm người gắn với căn hộ / từng thành viên thuộc hộ |
| Kỳ thu | Tháng kế toán định dạng `YYYY-MM`, hiển thị `mm/yyyy` ở các bảng nghiệp vụ |
| Phí bắt buộc | Khoản phải thu định kỳ theo diện tích và đơn giá, được theo dõi công nợ |
| Quỹ tự nguyện | Đợt đóng góp theo số tiền người nộp chọn, được ghi nhận theo quỹ |
| Hóa đơn / biên lai | Khoản phải thu đã phát hành / chứng từ giao dịch thu đã được xác nhận |
| RBAC | Kiểm soát quyền theo vai trò và phạm vi dữ liệu |
| Maker–Checker | Cư dân đề nghị. BQT kiểm tra và quyết định trước khi áp dụng |
| Chốt sổ | Lưu tổng phải thu, đã thu và còn nợ tại thời điểm chốt |
| UAT, RPO, RTO | Kiểm thử nghiệm thu, mức mất dữ liệu tối đa chấp nhận được và thời gian phục hồi mục tiêu |

### 1.4 Tài liệu tham khảo

- Nguồn nghiệp vụ và kế hoạch thu thập yêu cầu của nhóm. [Tài liệu dự án](01-tai-lieu-du-an.md) · [Khảo sát nội bộ](../../docs/04_Tai_lieu_Tim_hieu_Khao_sat_Yeu_cau_BlueMoon.md)
- Cấu trúc SRS, tác nhân, đặc tả use case và dữ liệu đầu vào. [Mẫu SRS của giảng viên](<../topic_and_references/references/02 - Phan tich yeu cau/Mau_Tai lieu yeu cau phan mem SRS.docx>) · [Báo cáo Nhóm 12, chương 2–3](<../topic_and_references/references/06 - Ket qua BTL cuoi cung/BAO_CAO_BTL.pdf>)
- Cơ sở đối chiếu mã UC của bản triển khai. [README](../../README.md) · [SRS nội bộ](../../docs/05_Tai_lieu_Dac_ta_Yeu_cau_Phan_mem_SRS_BlueMoon.md)

## 2. Mô tả tổng quan

### 2.1 Tác nhân và quyền

| Tác nhân | Trách nhiệm và phạm vi |
| --- | --- |
| Khách | Gửi yêu cầu đăng ký, đăng nhập bằng tài khoản đã hoạt động |
| BQT (`ADMIN_BQT`) | Quản lý tài khoản, cư trú, danh mục khoản thu, ticket, báo cáo hành chính, thông báo và vận hành. Thực hiện nghiệp vụ thu khi cần |
| Thủ quỹ (`THU_QUY`) | Tra cứu phục vụ thu phí, lập kỳ, thu và đối soát, chốt sổ và xem báo cáo tài chính. CCCD được che trong kết quả cư trú dành cho thủ quỹ |
| Cư dân (`CU_DAN`) | Xem dữ liệu hộ mình, phí, lịch sử, biên lai và thông báo thuộc phạm vi được nhận. Gửi đề xuất hoặc thông tin chuyển khoản |
| Cơ quan chức năng | Tác nhân tiếp nhận báo cáo hành chính do BQT xuất và cung cấp theo yêu cầu |
| Bộ lập lịch hệ thống | Kiểm tra thời điểm sao lưu và thực hiện theo cấu hình của ứng dụng |

### 2.2 Biểu đồ use case tổng quan

![H?nh 02.1. Use case tổng quan](figures/02-use-case-tong-quan.svg)

*H?nh 02.1. Use case tổng quan*

<details>
<summary>M? Mermaid</summary>

```mermaid
flowchart LR
    G["«Tác nhân» Khách"]
    R["«Tác nhân» Cư dân"]
    T["«Tác nhân» Thủ quỹ"]
    A["«Tác nhân» Ban quản trị"]
    O["«Bên tiếp nhận» Cơ quan chức năng"]
    subgraph SYS["Hệ thống BlueMoon AMS"]
      U1(["UC001–004 · Tài khoản và hồ sơ"])
      U2(["UC005–007 · Căn hộ, hộ và cư trú"])
      U3(["UC008–009 · Gửi và duyệt yêu cầu"])
      U4(["UC010–015 · Lập kỳ, thu phí và chốt sổ"])
      U5(["UC016 · Báo cáo tài chính và hành chính"])
      U6(["UC017–020 · Thông báo, audit và backup"])
    end
    G --- U1
    R --- U1 & U2 & U3 & U4 & U6
    T --- U1 & U2 & U4 & U5 & U6
    A --- U1 & U2 & U3 & U4 & U5 & U6
    U5 -. "BQT cung cấp báo cáo" .-> O
    classDef usecase fill:#eaf3fc,stroke:#5482a8,color:#132d44
    class U1,U2,U3,U4,U5,U6 usecase
```

</details>

### 2.3 Biểu đồ phân rã

**Nhóm cư trú và Maker–Checker**

![H?nh 02.2. Phân rã cư trú và Maker–Checker](figures/02-use-case-cu-tru.svg)

*H?nh 02.2. Phân rã cư trú và Maker–Checker*

<details>
<summary>M? Mermaid</summary>

```mermaid
flowchart LR
    A["Ban quản trị"] --- C(["UC005 · Sửa hồ sơ và ghi biến động"])
    A --- I(["UC007 · Nhập CSV hoặc Excel"])
    A --- D(["UC009 · Duyệt hoặc trả lời ticket"])
    T["Thủ quỹ"] --- L(["UC006 · Tra cứu cư trú theo phạm vi"])
    R["Cư dân"] --- L
    R --- M(["UC008 · Gửi yêu cầu và chứng từ"])
    A --- L
    M -. "Tạo yêu cầu chờ" .-> D
    D -. "Áp dụng khi được duyệt" .-> C
```

</details>

**Nhóm khoản thu, thanh toán và thống kê**

![H?nh 02.3. Phân rã thu phí và báo cáo](figures/02-use-case-thu-phi.svg)

*H?nh 02.3. Phân rã thu phí và báo cáo*

<details>
<summary>M? Mermaid</summary>

```mermaid
flowchart LR
    A["Ban quản trị"] --- A10(["UC010 · Danh mục phí và quỹ"])
    T["Thủ quỹ"] --- A11(["UC011 · Tính phí và phát hành"])
    T --- A14(["UC014 · Thu và đối soát"])
    T --- A15(["UC015 · Chốt kỳ và nhắc nợ"])
    T --- A16(["UC016 · Thống kê và xuất"])
    A --- A11 & A14 & A15 & A16
    R["Cư dân"] --- A12(["UC012 · Xem phí và biên lai"])
    R --- A13(["UC013 · Gửi thông tin chuyển khoản"])
    A13 -. "Chờ xác nhận" .-> A14
    A11 -. "Hóa đơn theo kỳ" .-> A12
```

</details>

**Nhóm tài khoản, thông báo và hệ thống**

![H?nh 02.4. Phân rã tài khoản và hệ thống](figures/02-use-case-tai-khoan.svg)

*H?nh 02.4. Phân rã tài khoản và hệ thống*

<details>
<summary>M? Mermaid</summary>

```mermaid
flowchart LR
    G["Khách"] --- A1(["UC001 · Đăng ký"])
    G --- A2(["UC002 · Đăng nhập và đăng xuất"])
    U["Người dùng đã xác thực"] --- A3(["UC003 · Hồ sơ và đổi mật khẩu"])
    U --- A18(["UC018 · Xem thông báo và nội quy"])
    A["Ban quản trị"] --- A4(["UC004 · Duyệt và phân quyền"])
    A --- A17(["UC017 · Phát hành thông báo"])
    A --- A19(["UC019 · Tra cứu nhật ký"])
    A --- A20(["UC020 · Sao lưu và phục hồi"])
    B["Bộ lập lịch"] --- A20
    A1 -. "Chờ duyệt" .-> A4
    A17 -. "Hiển thị theo đối tượng" .-> A18
```

</details>

### 2.4 Phân rã chức năng và phân tích IPO

| Phân hệ | Chức năng cấp dưới | Mã UC |
| --- | --- | --- |
| Tài khoản và vận hành | Đăng ký, xác thực, hồ sơ, phân quyền, thông báo, nhật ký, sao lưu | UC001–004, UC017–020 |
| Căn hộ và cư trú | Quản lý căn/hộ/nhân khẩu, tạm trú/tạm vắng, tra cứu, nhập liệu, đề xuất và duyệt | UC005–009 |
| Tài chính và báo cáo | Danh mục, lập kỳ, công nợ, chuyển khoản, thu/đối soát, chốt và xuất báo cáo | UC010–016 |

| Mã IPO | Đầu vào | Xử lý chính | Đầu ra |
| --- | --- | --- | --- |
| IPO-01 | Thông tin đăng ký hoặc xác thực | Kiểm tra dữ liệu, duyệt tài khoản, tạo phiên, chọn menu theo vai trò | Tài khoản/phiên và quyền truy cập |
| IPO-02 | Căn, diện tích, mã hộ, danh sách nhân khẩu | Kiểm tra khóa định danh và phạm vi vai trò. Lưu hồ sơ và biến động | Danh sách, hồ sơ theo hộ, lịch sử |
| IPO-03 | Phiếu tạm trú/tạm vắng, ngày và địa chỉ | Kiểm tra khoảng ngày, trùng lịch, gia hạn hoặc kết thúc sớm | Hồ sơ theo hiệu lực |
| IPO-04 | Khoản thu, diện tích, đơn giá, kỳ | Xem trước, làm tròn tiền, kiểm tra trùng, phát hành hóa đơn | Số phải thu theo hộ và thông báo |
| IPO-05 | Hóa đơn hoặc quỹ, số tiền, phương thức | Xác thực giao dịch, đối soát nếu cần và ghi giao dịch theo đơn vị công việc | Biên lai, trạng thái và dư nợ |
| IPO-06 | Kỳ báo cáo, loại báo cáo, ngày tham chiếu | Tổng hợp theo kỳ hoặc lọc hồ sơ cư trú, che trường cần giới hạn | Bảng kết quả, tệp CSV hoặc bản in |
| IPO-07 | Ticket, nội dung đề nghị và chứng từ | Lưu trạng thái chờ, đối chiếu cũ/mới/hiện tại, duyệt hoặc phản hồi | Ticket và dữ liệu áp dụng khi được duyệt |
| IPO-08 | Thông báo, sự kiện, thông số sao lưu | Lọc người nhận và ngày hiệu lực, tạo log và sao lưu | Bảng tin, nhật ký, tệp sao lưu được kiểm tra |

### 2.5 Quy trình nghiệp vụ

**Lập kỳ, ghi nhận thu và chốt sổ**

![H?nh 02.5. Quy trình thu phí và chốt sổ](figures/02-quy-trinh-thu-phi.svg)

*H?nh 02.5. Quy trình thu phí và chốt sổ*

<details>
<summary>M? Mermaid</summary>

```mermaid
flowchart TD
    A["BQT cấu hình phí và quỹ"] --> B["Thủ quỹ chọn kỳ và xem bảng tính"]
    B --> C{"Diện tích, đơn giá và kỳ hợp lệ?"}
    C -- "Cần chỉnh" --> A
    C -- "Hợp lệ" --> D["Phát hành hóa đơn, gửi thông báo"]
    D --> E{"Hình thức nộp"}
    E -- "Tại quầy" --> H["Xác nhận số tiền"]
    E -- "Chuyển khoản" --> F["Cư dân gửi thông tin, chờ đối soát"]
    F --> G{"Thủ quỹ xác minh"}
    G -- "Từ chối" --> J["Thông báo kết quả"]
    G -- "Chấp thuận" --> H
    H --> I["Ghi giao dịch, cập nhật dư nợ, cấp biên lai"]
    I --> K["Rà giao dịch chờ, chốt kỳ và lập báo cáo"]
    A -. "Đợt tự nguyện" .-> H
```

</details>

**Cập nhật cư trú qua yêu cầu**

![H?nh 02.6. Quy trình duyệt hồ sơ cư trú](figures/02-quy-trinh-cu-tru.svg)

*H?nh 02.6. Quy trình duyệt hồ sơ cư trú*

<details>
<summary>M? Mermaid</summary>

```mermaid
flowchart TD
    R["Cư dân xem hồ sơ hộ và gửi đề xuất"] --> P["Hệ thống lưu ticket chờ duyệt"]
    P --> C["BQT đối chiếu đề xuất với hồ sơ hiện tại"]
    C --> Q{"Quyết định"}
    Q -- "Cần thông tin hoặc từ chối" --> F["Lưu phản hồi và thông báo"]
    Q -- "Chấp thuận" --> X{"Hồ sơ gốc còn khớp?"}
    X -- "Có" --> A["Áp dụng và ghi nhật ký trong giao dịch"]
    X -- "Có thay đổi" --> D["Đối chiếu lại và xác nhận quyết định xử lý"]
    D --> A
    A --> F
```

</details>

## 3. Đặc tả các chức năng

### 3.1 Quy ước dữ liệu và quy tắc nghiệp vụ chung

| Mã | Phát biểu |
| --- | --- |
| BR-01 | Dữ liệu nghiệp vụ chỉ truy cập sau xác thực. Quyền và phạm vi hộ được kiểm tra ở phía máy chủ |
| BR-02 | Mã căn và mã hộ duy nhất. Tầng 1–30, diện tích dương. Tại một thời điểm một căn có tối đa một hộ đang hoạt động theo quy tắc nghiệp vụ |
| BR-03 | CCCD nếu được khai có 12 chữ số và duy nhất. Luồng tạo/cập nhật yêu cầu CCCD từ đủ 14 tuổi. Tạm trú/tạm vắng kiểm tra khoảng ngày của cùng nhân khẩu |
| BR-04 | Phí kỳ = diện tích × đơn giá áp dụng, làm tròn hai chữ số thập phân theo `ROUND_HALF_UP`. Mức tham chiếu trong đề là 2.500–16.500 đ/m²/tháng cho phí dịch vụ và từ 7.000 đ/m² cho phí quản lý. Dữ liệu demo dùng 6.000 và 7.000 đ/m² |
| BR-05 | Mỗi bộ hộ–loại phí–kỳ có tối đa một hóa đơn. Diện tích và đơn giá được chụp ở lúc phát hành. Nợ kỳ trước dùng để tham chiếu, số phải thu gốc vẫn gắn với hóa đơn của kỳ phát sinh |
| BR-06 | Thu phí bắt buộc cần hóa đơn của đúng hộ và loại phí. Số thu dương, tối đa bằng dư nợ. Cập nhật giao dịch, hóa đơn, audit và thông báo trong cùng giao dịch xử lý |
| BR-07 | Quỹ tự nguyện ghi số thực thu và thông tin đợt, tách khỏi nợ bắt buộc. Báo cáo theo tháng hoặc khoảng tháng phải dùng cùng quy tắc bao gồm các mốc |
| BR-08 | Giao dịch chuyển khoản chờ đối soát chưa làm tăng số đã đóng. Việc xác nhận có người xử lý và cập nhật đúng hóa đơn khi giao dịch gắn hóa đơn |
| BR-09 | Ảnh chụp lúc chốt kỳ được giữ nguyên khi thu bù. Báo cáo phải cho biết đang hiển thị ảnh chụp kỳ chốt hay số dư hiện tại |
| BR-10 | Ticket cập nhật chỉ áp dụng khi BQT chấp thuận và xác nhận áp dụng. Hồ sơ thay đổi kể từ lúc gửi phải được đối chiếu trong màn hình duyệt |
| BR-11 | Báo cáo hành chính do BQT xuất theo mục đích. Danh sách cử tri tính tuổi tại ngày mốc và đánh dấu trường hợp thiếu ngày sinh cần xác minh |

BR-04, BR-06 và BR-07 là tiêu chí đặc tả. Mã nguồn tại mốc hồ sơ còn cần hoàn chỉnh lọc hiệu lực đơn giá, kiểm tra quan hệ giữa loại phí và hóa đơn trong luồng thu, và tổng hợp quỹ đúng kỳ. [SDD – ràng buộc hiện thực](03-thiet-ke.md) · [Kiểm thử – vấn đề cần xử lý](05-kiem-thu.md)

### 3.2 UC001 – Đăng ký tài khoản

| Trường | Đặc tả |
| --- | --- |
| Tác nhân, tiền điều kiện | Khách mở biểu mẫu đăng ký |
| Dữ liệu | Tên đăng nhập từ 4 ký tự, họ tên, mật khẩu và xác nhận là trường bắt buộc. Mã hộ/căn, email và điện thoại là trường tùy chọn |
| Luồng chính | 1. Khách nhập và gửi biểu mẫu. 2. Hệ thống kiểm tra dữ liệu, lưu thông tin đăng ký `PENDING`. 3. BQT kiểm tra và duyệt qua UC004 |
| Luồng thay thế | Báo lỗi khi trùng tên, mật khẩu yếu, xác nhận lệch hoặc mã hộ/căn đã nhập không hợp lệ |
| Hậu điều kiện | Có hồ sơ chờ duyệt và audit. Quyền truy cập có hiệu lực sau phê duyệt |

### 3.3 UC002 – Đăng nhập, đăng xuất và tạo menu theo vai trò

| Trường | Đặc tả |
| --- | --- |
| Tác nhân, tiền điều kiện | Khách có tài khoản hoạt động. Đăng xuất áp dụng cho phiên hiện tại |
| Dữ liệu | Tên đăng nhập và mật khẩu |
| Luồng chính | 1. Kiểm tra mật khẩu và trạng thái. 2. Tạo cookie phiên ký. 3. Tải hồ sơ và menu theo vai trò. 4. Đăng xuất thu hồi phiên và trở về màn hình khách |
| Luồng thay thế | Báo lỗi chung nếu tên hoặc mật khẩu sai. Sau 5 lần sai liên tiếp khóa tài khoản và ghi cảnh báo. Phiên hết hạn yêu cầu đăng nhập lại |
| Hậu điều kiện | Phiên hợp lệ cho phép truy cập trong phạm vi. Phiên đã thu hồi hết hiệu lực phía máy chủ |

### 3.4 UC003 – Hồ sơ cá nhân và đổi mật khẩu

| Trường | Đặc tả |
| --- | --- |
| Tác nhân, tiền điều kiện | BQT, thủ quỹ hoặc cư dân đã đăng nhập |
| Dữ liệu | Họ tên, email, số điện thoại. Mật khẩu cũ, mới và xác nhận khi đổi mật khẩu |
| Luồng chính | 1. Người dùng xem/sửa hồ sơ. 2. Hệ thống kiểm tra và lưu trường liên hệ. 3. Khi đổi mật khẩu, xác thực mật khẩu cũ, cập nhật hash và cấp lại phiên hiện tại |
| Luồng thay thế | Báo lỗi trường liên hệ hoặc chính sách mật khẩu. Mật khẩu cũ sai thì giữ thông tin hiện tại |
| Hậu điều kiện | Hồ sơ đã cập nhật. Phiên cũ của thiết bị khác mất hiệu lực khi đổi mật khẩu |

### 3.5 UC004 – Quản lý tài khoản và phân quyền

| Trường | Đặc tả |
| --- | --- |
| Tác nhân, tiền điều kiện | BQT có phiên hợp lệ |
| Dữ liệu | Tài khoản, vai trò, trạng thái, hộ gắn với cư dân và quyết định duyệt |
| Luồng chính | 1. BQT lọc danh sách hoặc mở yêu cầu chờ. 2. Kiểm tra hồ sơ, gán vai trò và hộ thích hợp. 3. Lưu tạo mới, duyệt, chỉnh sửa hoặc vô hiệu hóa |
| Luồng thay thế | Từ chối yêu cầu nếu dữ liệu không đạt. Chặn thao tác làm mất BQT hoạt động cuối cùng |
| Hậu điều kiện | Tài khoản phản ánh quyền mới và có audit. Thay đổi trạng thái hoặc quyền ảnh hưởng phiên theo quy tắc thu hồi |

### 3.6 UC005 – Quản lý căn hộ, hộ, nhân khẩu và biến động

| Trường | Đặc tả |
| --- | --- |
| Tác nhân, tiền điều kiện | BQT. Căn phải tồn tại trước khi thêm hộ và hộ phải tồn tại trước khi thêm nhân khẩu |
| Dữ liệu | Mã căn, tầng, diện tích, mã hộ, chủ hộ, nhân khẩu, CCCD, loại cư trú, khoảng ngày, địa chỉ |
| Luồng chính | 1. BQT thêm/sửa hồ sơ hoặc ghi nhận biến động. 2. Kiểm tra đơn nhất và liên kết. 3. Với hồ sơ cư trú, kiểm tra lịch và lưu. 4. Có thao tác gia hạn, kết thúc sớm và lọc hiệu lực |
| Luồng thay thế | Báo trùng mã, CCCD, hộ hoạt động, khoảng cư trú hoặc dữ liệu thiếu. Với bản ghi đang được sử dụng, dùng trạng thái nghiệp vụ thay xóa cứng khi quy tắc yêu cầu |
| Hậu điều kiện | Hồ sơ, lịch sử cư trú và audit phản ánh thay đổi. Hóa đơn đã phát hành giữ diện tích đã ghi |

### 3.7 UC006 – Tra cứu căn hộ, hộ, nhân khẩu và cư trú

| Trường | Đặc tả |
| --- | --- |
| Tác nhân, tiền điều kiện | BQT, thủ quỹ, cư dân có phiên hợp lệ. Cư dân có phạm vi hộ |
| Dữ liệu | Mã căn/mã hộ, tên, CCCD đầy đủ khi tra theo định danh, trạng thái, trang và bộ lọc cư trú |
| Luồng chính | 1. Nhập từ khóa hoặc chọn hộ. 2. Máy chủ lọc theo vai trò, giới hạn trang. 3. Hiển thị danh sách và chi tiết được cấp quyền |
| Luồng thay thế | Danh sách rỗng nếu không có kết quả. Từ chối truy cập chéo hộ. Che CCCD ở thông tin trả cho thủ quỹ |
| Hậu điều kiện | Dữ liệu đọc được dùng cho thu phí hoặc nghiệp vụ cư trú |

### 3.8 UC007 – Nhập dữ liệu từ CSV hoặc Excel

| Trường | Đặc tả |
| --- | --- |
| Tác nhân, tiền điều kiện | BQT đã đăng nhập. Dữ liệu có biểu mẫu đúng loại |
| Dữ liệu | Loại `APARTMENT`, `HOUSEHOLD` hoặc `RESIDENT`, tên tệp và nội dung CSV/.xlsx |
| Luồng chính | 1. Tải mẫu. 2. Nạp tệp và xem trước. 3. Kiểm tra dòng hợp lệ/lỗi. 4. Xác nhận, hệ thống kiểm lại, nhập dòng hợp lệ trong giao dịch và lưu lịch sử |
| Luồng thay thế | Báo thiếu cột, loại sai, dữ liệu sai hoặc trùng theo từng dòng. Nếu lỗi lưu làm giao dịch thất bại thì hoàn tác giao dịch |
| Hậu điều kiện | Dòng hợp lệ đã nhập và có tổng số hợp lệ/lỗi, thời gian và người thực hiện |

### 3.9 UC008 – Cư dân gửi yêu cầu hoặc phản ánh

| Trường | Đặc tả |
| --- | --- |
| Tác nhân, tiền điều kiện | Cư dân đã đăng nhập và gắn với hộ |
| Dữ liệu | Tiêu đề, loại, nội dung, dữ liệu đề xuất nếu có, chứng từ JPG/PNG/PDF tối đa 5 MB |
| Luồng chính | 1. Cư dân chọn loại hồ sơ hoặc phản ánh phí. 2. Gửi đề xuất từ phạm vi hộ. 3. Hệ thống lưu ticket `PENDING`, ghi dữ liệu gốc khi có phần thay đổi và thông báo BQT |
| Luồng thay thế | Báo lỗi nếu loại, dữ liệu hoặc tệp đính kèm không hợp lệ. Từ chối đề xuất tham chiếu ngoài hộ |
| Hậu điều kiện | Có ticket để theo dõi. Hồ sơ nghiệp vụ chỉ cập nhật khi qua UC009 |

### 3.10 UC009 – BQT xử lý yêu cầu

| Trường | Đặc tả |
| --- | --- |
| Tác nhân, tiền điều kiện | BQT, ticket ở trạng thái đang xử lý được |
| Dữ liệu | Quyết định `APPROVED`, `REJECTED` hoặc `NEED_INFO`, phản hồi và lựa chọn áp dụng |
| Luồng chính | 1. BQT xem đề xuất, chứng từ và dữ liệu cũ/mới/hiện tại. 2. Chọn quyết định. 3. Nếu duyệt và áp dụng, hệ thống cập nhật hồ sơ tương ứng trong giao dịch. 4. Lưu phản hồi, audit và thông báo |
| Luồng thay thế | Hồ sơ đã thay đổi trả xung đột để BQT đối chiếu và quyết định. Ticket đã xử lý kết thúc được bảo vệ khỏi xử lý lần nữa |
| Hậu điều kiện | Trạng thái ticket và kết quả áp dụng được ghi nhận |

### 3.11 UC010 – Quản lý danh mục khoản thu

| Trường | Đặc tả |
| --- | --- |
| Tác nhân, tiền điều kiện | BQT tạo/sửa/ngừng hiệu lực. Người dùng có phiên truy vấn danh mục theo nghiệp vụ |
| Dữ liệu | Tên, `BAT_BUOC_DIEN_TICH` hoặc `TU_NGUYEN`, đơn giá, ngày bắt đầu/kết thúc và ngày hạn |
| Luồng chính | 1. BQT chọn loại. 2. Nhập thông tin và xác nhận. 3. Hệ thống kiểm tra, ghi danh mục và audit |
| Luồng thay thế | Báo lỗi ngày, loại hoặc đơn giá sai. Mức giá đã có hóa đơn được bảo vệ trước thao tác sửa hồi tố |
| Hậu điều kiện | Khoản thu dùng cho kỳ phù hợp hoặc khoản đóng góp của đợt |

### 3.12 UC011 – Tính phí và phát hành khoản phải thu

| Trường | Đặc tả |
| --- | --- |
| Tác nhân, tiền điều kiện | BQT hoặc thủ quỹ, có hộ hoạt động và khoản bắt buộc |
| Dữ liệu | Kỳ thu, loại phí hoặc toàn bộ phí bắt buộc, diện tích, đơn giá, hạn |
| Luồng chính | 1. Chọn kỳ và xem trước. 2. Tính số tiền và nợ kỳ trước tham chiếu. 3. Kiểm tra tính hợp lệ và bản ghi đã phát hành. 4. Ghi hóa đơn và thông báo |
| Luồng thay thế | Báo lỗi kỳ hoặc diện tích. Bỏ qua hóa đơn đã có. Khi toàn bộ hóa đơn đã tồn tại, phản hồi xung đột |
| Hậu điều kiện | Mỗi hóa đơn mới có kỳ, diện tích, đơn giá và số tiền theo BR-04–05 |

### 3.13 UC012 – Tra cứu phí, công nợ và lịch sử

| Trường | Đặc tả |
| --- | --- |
| Tác nhân, tiền điều kiện | BQT, thủ quỹ hoặc cư dân. Quyền đọc theo phạm vi hộ |
| Dữ liệu | Hộ, kỳ hoặc khoảng kỳ, loại phí, trạng thái và tiêu chí giao dịch |
| Luồng chính | 1. Lọc và phân trang. 2. Xem phí kỳ, đã nộp, dư nợ và nợ kỳ trước. 3. Chọn giao dịch hợp lệ để xem biên lai |
| Luồng thay thế | Khoảng kỳ đảo chiều báo lỗi. Truy cập ngoài phạm vi bị từ chối. Giao dịch chưa xác nhận chưa có biên lai thu hoàn tất |
| Hậu điều kiện | Kết quả phản ánh các bản ghi đã lưu và số dư hiện tại |

### 3.14 UC013 – Gửi thông tin chuyển khoản

| Trường | Đặc tả |
| --- | --- |
| Tác nhân, tiền điều kiện | Cư dân thuộc hộ có khoản phải thu hoặc quỹ đang mở |
| Dữ liệu | Hóa đơn hoặc quỹ, số tiền và mã tham chiếu ngân hàng |
| Luồng chính | 1. Cư dân chọn khoản và gửi thông tin. 2. Hệ thống kiểm tra, lưu giao dịch `PENDING_RECONCILIATION`. 3. Thủ quỹ xử lý qua UC014 |
| Luồng thay thế | Báo lỗi mã trùng, khoản thu sai hoặc số tiền ngoài phạm vi |
| Hậu điều kiện | Đã tạo giao dịch chờ. Số đã đóng chỉ thay đổi khi đối soát xác nhận |

### 3.15 UC014 – Thu tại quầy và đối soát

| Trường | Đặc tả |
| --- | --- |
| Tác nhân, tiền điều kiện | Thủ quỹ hoặc BQT được cấp quyền |
| Dữ liệu | Hộ, hóa đơn hoặc quỹ, số thực thu, phương thức và mã tham chiếu khi chuyển khoản |
| Luồng chính | 1. Chọn hộ và khoản. 2. Kiểm tra số dư và đối chiếu nếu chuyển khoản. 3. Xác nhận thu và ghi thời điểm. 4. Lưu giao dịch, cập nhật hóa đơn, audit, thông báo và biên lai |
| Luồng thay thế | Báo lỗi nếu tiền ≤ 0, vượt dư nợ, trùng mã tham chiếu hoặc sai quan hệ. Khi từ chối đối soát, cập nhật trạng thái và lý do. Rollback nếu giao dịch lưu thất bại |
| Hậu điều kiện | Giao dịch đã xác nhận có biên lai. Tiền đóng góp tự nguyện ghi riêng theo quỹ |

### 3.16 UC015 – Chốt công nợ và nhắc nợ

| Trường | Đặc tả |
| --- | --- |
| Tác nhân, tiền điều kiện | Thủ quỹ hoặc BQT, kỳ có hóa đơn |
| Dữ liệu | Kỳ thu và xác nhận tiếp tục nếu còn giao dịch chờ |
| Luồng chính | 1. Xem tổng và danh sách nợ. 2. Kiểm tra giao dịch chờ của kỳ. 3. Chốt ảnh chụp số liệu và gửi nhắc nợ. 4. Xuất danh sách theo kỳ |
| Luồng thay thế | Báo xung đột khi chốt lại hoặc còn giao dịch chờ mà chưa có xác nhận. Báo lỗi nếu kỳ chưa có hóa đơn |
| Hậu điều kiện | Có bản ghi chốt duy nhất của kỳ. Thu bổ sung cập nhật dư nợ hiện tại |

### 3.17 UC016 – Thống kê và báo cáo

| Trường | Đặc tả |
| --- | --- |
| Tác nhân, tiền điều kiện | BQT xem tài chính và hành chính. Thủ quỹ xem tài chính. Cơ quan chức năng nhận bản do BQT cung cấp |
| Dữ liệu | Kỳ hoặc khoảng kỳ, loại báo cáo hành chính, ngày tham chiếu hoặc khoảng ngày, tham số độ tuổi/quỹ |
| Luồng chính | 1. Chọn bộ lọc. 2. Tổng hợp khoản bắt buộc, quỹ tự nguyện và danh sách nợ. Với hành chính, lọc cư trú hoặc tính tuổi tại ngày mốc. 3. Xem kết quả và xuất CSV hoặc in khi có chức năng |
| Luồng thay thế | Báo lỗi kỳ/ngày không hợp lệ. Hiển thị thiếu ngày sinh cần xác minh. Nếu thiếu chứng từ chi, chỉ hiển thị số thu đã xác nhận và ghi chú thiếu nguồn chi |
| Hậu điều kiện | Báo cáo phản ánh đúng bộ lọc, quyền và mục đích. Thống kê quỹ được đối chiếu với giao dịch đã xác nhận trong khoảng đã chọn |

### 3.18 UC017 – Công bố thông báo, nội quy và sự kiện

| Trường | Đặc tả |
| --- | --- |
| Tác nhân, tiền điều kiện | BQT, hoặc hệ thống sau sự kiện nghiệp vụ thành công |
| Dữ liệu | Tiêu đề, nội dung, loại, đối tượng, ngày hiệu lực, đối tượng liên quan |
| Luồng chính | 1. BQT tạo/sửa thông báo hoặc hệ thống tạo khi phát hành phí, thu tiền, nhắc nợ, xử lý ticket. 2. Lưu trạng thái và đối tượng. 3. BQT có thể thu hồi |
| Luồng thay thế | Báo ngày hiệu lực hoặc đối tượng sai. Hạn chế tạo lại thông báo do cùng một sự kiện |
| Hậu điều kiện | Chỉ thông báo đã phát hành, đúng người nhận và hiệu lực được hiển thị ở UC018 |

### 3.19 UC018 – Xem thông báo và nội quy

| Trường | Đặc tả |
| --- | --- |
| Tác nhân, tiền điều kiện | BQT, thủ quỹ, cư dân có phiên hợp lệ |
| Dữ liệu | Loại, từ khóa, phân trang |
| Luồng chính | 1. Mở bảng tin. 2. Hệ thống lọc theo vai trò, người/hộ, trạng thái và ngày hiệu lực. 3. Người dùng xem danh sách và nội dung |
| Luồng thay thế | Thông báo thu hồi, hết hạn hoặc ngoài phạm vi bị ẩn ở luồng đọc thông thường |
| Hậu điều kiện | Người dùng nhận đúng thông tin được công bố cho mình |

### 3.20 UC019 – Audit và xử lý cảnh báo

| Trường | Đặc tả |
| --- | --- |
| Tác nhân, tiền điều kiện | BQT đã đăng nhập |
| Dữ liệu | Người thao tác hoặc từ khóa, loại hành động, mốc ngày, cờ cảnh báo và ghi chú xử lý |
| Luồng chính | 1. Rà nhật ký. 2. Lọc và mở cảnh báo. 3. Xác nhận xử lý, hệ thống ghi thêm nhật ký xác nhận |
| Luồng thay thế | Người ngoài vai trò quản trị bị từ chối. Mã log sai trả lỗi tìm kiếm |
| Hậu điều kiện | Có vết thao tác và bản ghi xử lý. Giá trị audit gốc được giữ trong luồng ứng dụng |

### 3.21 UC020 – Sao lưu và phục hồi

| Trường | Đặc tả |
| --- | --- |
| Tác nhân, tiền điều kiện | BQT hoặc bộ lập lịch. Có thư mục dữ liệu, nơi sao lưu và quyền truy cập phù hợp |
| Dữ liệu | Loại sao lưu, bản sao lưu cần kiểm tra hoặc phục hồi |
| Luồng chính | 1. Tạo bản sao lưu thủ công hoặc tự động khi đến hạn. 2. Kiểm tra toàn vẹn và checksum. 3. BQT chọn bản hợp lệ. 4. Tạo bản an toàn trước phục hồi và phục hồi dữ liệu |
| Luồng thay thế | Báo tệp thiếu hoặc bản sao hỏng và giữ dữ liệu đang dùng. Ghi cảnh báo nếu lịch sao lưu thất bại |
| Hậu điều kiện | Có trạng thái kiểm tra và kết quả phục hồi. Mốc hồ sơ xác nhận luồng này trên SQLite |

## 4. Các yêu cầu khác

### 4.1 Chức năng chung và tính dễ dùng

- Biểu mẫu chỉ rõ trường bắt buộc. Phản hồi lỗi chỉ ra dữ liệu cần sửa. Bảng có lọc, phân trang và kết quả rỗng rõ ràng.
- Trình bày tiền theo VNĐ, căn phải ở bảng số. Kỳ nghiệp vụ hiển thị tháng/năm. Dữ liệu xuất CSV sử dụng UTF-8 BOM để mở tiếng Việt.
- Luồng thu phí nhanh ưu tiên chọn hộ → chọn khoản → xác nhận số tiền. Số thao tác của người dùng mới, hiệu quả hướng dẫn và SUS được xác định trong UAT.
- Đầu ra đề xuất trong tài liệu nội bộ gồm Excel/PDF. Bản đối chiếu dùng CSV cho xuất dữ liệu, in qua trình duyệt ở màn hình hỗ trợ và Excel cho nhập liệu.

### 4.2 Yêu cầu phi chức năng và tiêu chí đo

| Mã | Yêu cầu | Cách đánh giá và tình trạng |
| --- | --- | --- |
| NFR-01 | Tìm hộ ≤ 2 giây, lập kỳ 500 hộ ≤ 30 giây, báo cáo ≤ 10 giây | Ca tích hợp SQLite đạt các ngưỡng trên mẫu hiện có. Tải đồng thời và bộ lịch sử đầy đủ đo riêng |
| NFR-02 | Kiểm tra vai trò và phạm vi hộ, 5 lần sai thì khóa, có thu hồi phiên | Ca tích hợp kiểm tra luồng đã nêu. HTTPS và xác thực kết nối MySQL cần kiểm chứng theo môi trường bàn giao |
| NFR-03 | Giá trị tiền chính xác và ghi nhận thu nguyên tử | Dùng `Decimal`, đối chiếu với hóa đơn và biên lai, kiểm tra giao dịch sai và hồi quy thống kê |
| NFR-04 | Các thao tác cốt lõi bằng tiếng Việt, mục tiêu thu nhanh trong ba bước và SUS ≥ 70 | Đã kiểm tra một số luồng Chrome. UAT là phép đo riêng cho thao tác thực tế và SUS |
| NFR-05 | Sao lưu mỗi ngày, RPO ≤ 24 giờ và RTO ≤ 2 giờ theo mục tiêu | Đã kiểm tra việc tạo và phục hồi SQLite trong ca tích hợp. Cần đo lịch tự động, RPO/RTO và backend dữ liệu chính thức |
| NFR-06 | Hướng đến 1.000 hộ, 200 người dùng đồng thời, 5 năm dữ liệu, uptime mục tiêu 99% | Năng lực này cần phép đo tải, lịch sử đủ dài và quan sát vận hành riêng |

## 5. Ma trận truy vết

| Nguồn | PBI | Use case | Ca/nhóm kiểm thử |
| --- | --- | --- | --- |
| Đề bài 3.1, RAW-014, 021 | PBI-01 | UC001–004 | TC-01–04, AT-01, AT-09 |
| Đề bài phần cư trú, RAW-010–012, 022 | PBI-02 | UC005–006 | TC-05–07, AT-02, AT-08 |
| Quy trình chuyển dữ liệu, RAW-011–012 | PBI-03 | UC007 | TC-08, AT-02, AT-08 |
| Đề bài 3.2, RAW-013, 025 | PBI-04 | UC010 | TC-11, AT-03 |
| Đề bài 3.2, RAW-003, 005, 006, 023 | PBI-05 | UC011–012 | TC-12–14, AT-03, AT-07 |
| Đề bài 3.3, RAW-025–026 | PBI-06 | UC013–014 | TC-15–18, AT-03 |
| RAW-024 | PBI-07 | UC015 | TC-19, AT-03, AT-05 |
| Đề bài 3.4, RAW-027–030 | PBI-08 | UC016 | TC-20–22, AT-04, AT-05, AT-07 |
| RAW-001–002, 004, 008–010, 017 | PBI-09 | UC008–009 | TC-09–10, AT-02, AT-06 |
| RAW-007, 016 | PBI-10 | UC017–018 | TC-23, AT-04, AT-05 |
| RAW-015, 020, 021 | PBI-11 | UC019–020 | TC-24–25, AT-04, AT-05 |
| Đề bài V2, RAW-018–019 | PBI-12–14 | Roadmap | Lập bộ ca theo quyết định phạm vi V2 |

Chi tiết đầu vào, đầu ra và trạng thái thực nghiệm theo [Báo cáo kiểm thử](05-kiem-thu.md) và [Đặc tả ca kiểm thử](05A-test-cases.md).
