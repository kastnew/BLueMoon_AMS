# 03 – Tài liệu thiết kế phần mềm

**Đại học Bách khoa Hà Nội · Viện Công nghệ thông tin và Truyền thông**  
**Học phần** IT3180 – Nhập môn Công nghệ phần mềm · **Học kỳ** 20261 · **Nhóm** 20  
**Đề tài** Xây dựng phần mềm quản lý và thu phí ở chung cư BlueMoon  
**Phiên bản SDD** 1.0 · **Phạm vi thiết kế** BlueMoon AMS Web v1.0

## Mục lục

1. [Giới thiệu](#1-giới-thiệu)
2. [Thiết kế kiến trúc](#2-thiết-kế-kiến-trúc)
3. [Thiết kế chi tiết](#3-thiết-kế-chi-tiết)
4. [Thiết kế vận hành và định hướng mở rộng](#4-thiết-kế-vận-hành-và-định-hướng-mở-rộng)

## 1. Giới thiệu

### 1.1 Mục đích và phạm vi

Tài liệu quy định cách thiết kế BlueMoon AMS Web để đáp ứng UC001–UC020 trong SRS. Kiến trúc, mô hình dữ liệu, giao diện và hợp đồng API là căn cứ triển khai. Các quy tắc giao dịch, kiểm soát truy cập và phục hồi xác định cách bảo vệ dữ liệu trong vận hành.

### 1.2 Thuật ngữ

| Thuật ngữ | Nội dung |
| --- | --- |
| ASGI, Starlette, Uvicorn | Giao diện ứng dụng máy chủ Python, framework định tuyến, và máy chủ chạy ứng dụng |
| SPA | Giao diện HTML/CSS/JavaScript với điều hướng bằng hash ngay trong một trang |
| API / Service / DAO | Route tiếp nhận yêu cầu, lớp xử lý quy tắc nghiệp vụ và phần truy xuất dữ liệu |
| RBAC / phiên ký | Kiểm tra vai trò và phạm vi dữ liệu. Cookie chứa payload phiên do máy chủ ký |
| Lược đồ / ảnh chụp nghiệp vụ | Định nghĩa các bảng và ràng buộc / giá trị được ghi tại thời điểm lập hóa đơn hoặc chốt kỳ |

### 1.3 Nguồn tham khảo

- Nghiệp vụ và phạm vi của Nhóm 20. [SRS](02-phan-tich-yeu-cau.md) · [Tài liệu dự án](01-tai-lieu-du-an.md)
- Bố cục kiến trúc, gói, cơ sở dữ liệu, lớp, API và GUI. [Mẫu SDD](<../topic_and_references/references/03 - Thiet ke/Mau_Tai lieu thiet ke phan mem SDD.docx>) · [SDD Nhóm 12](<../topic_and_references/references/03 - Thiet ke/SDD_BlueMoon_Nhom12_copy.docx>) · [Báo cáo Nhóm 12, chương 4](<../topic_and_references/references/06 - Ket qua BTL cuoi cung/BAO_CAO_BTL.pdf>)

## 2. Thiết kế kiến trúc

### 2.1 Lựa chọn kiến trúc

BlueMoon AMS được thiết kế theo kiến trúc Web phân tầng **UI → API → Service → DAO**. Giao diện HTML, CSS và JavaScript gọi REST API cùng nguồn với máy chủ Python/Starlette chạy trên Uvicorn. Một ứng dụng máy chủ phục vụ các phân hệ tài khoản, cư trú và tài chính. Cách tổ chức này giúp giữ quy tắc phân quyền và các thao tác ghi phí, thanh toán, nhật ký trong cùng một ranh giới giao dịch khi nghiệp vụ yêu cầu.

Máy demo chạy ứng dụng Web trên loopback. MySQL 8.x có thể chạy trên cùng máy và lưu dữ liệu dùng chung cho các vai trò. SQLite hỗ trợ kiểm thử và chạy demo nhanh với một bộ dữ liệu riêng. Cả hai cấu hình dùng cùng hợp đồng API và quy tắc nghiệp vụ. Tầng DAO chịu trách nhiệm về khác biệt kiểu dữ liệu và cú pháp truy vấn.

### 2.2 Thiết kế tổng quan và triển khai

![Hình 03.1. Kiến trúc triển khai Web](figures/03-kien-truc.svg)

*Hình 03.1. Kiến trúc triển khai Web cục bộ*

Trình duyệt truy cập HTTP qua loopback với cấu hình demo. Có thể dùng cấu hình `staging` cục bộ để kiểm HTTPS ở máy chủ Web và TLS ở kết nối MySQL. [Hướng dẫn cài đặt](05B-huong-dan-cai-dat.md)

<details>
<summary>Mã Mermaid</summary>

```mermaid
flowchart TB
    UI["Trình duyệt của BQT, thủ quỹ và cư dân"]
    subgraph Server["Máy chủ Web · Python, Uvicorn, Starlette"]
      R["Giao diện tĩnh và REST API"]
      S["Service nghiệp vụ"]
      D["DAO và giao dịch dữ liệu"]
      J["Bộ lập lịch sao lưu"]
    end
    DB[("MySQL tập trung<br/>dữ liệu vận hành")]
    DEV[("SQLite<br/>dữ liệu phát triển và kiểm thử")]
    FS["Kho chứng từ<br/>truy cập qua máy chủ Web"]
    BK["Kho bản sao lưu"]
    UI -- "HTTP(S)" --> R
    R --> S --> D
    D -- "MySQL" --> DB
    D -. "Cấu hình cục bộ" .-> DEV
    J --> S
    S --> FS
    S --> BK
    classDef primary fill:#eaf3fc,stroke:#5482a8,color:#132d44
    class R,S,D,DB primary
```

</details>

| Khối | Trách nhiệm | Gói thiết kế |
| --- | --- | --- |
| Giao diện | Hiển thị biểu mẫu, menu theo vai trò, bảng và biểu đồ. Thực hiện in và tải tệp | `app.static` |
| API | Đọc yêu cầu, xử lý thông tin phiên và tham số, gọi Service và định dạng phản hồi HTTP | `app.api` |
| Service | Kiểm tra quyền, áp dụng quy tắc cư trú và tài chính, điều phối giao dịch, thông báo và báo cáo | `app.services` |
| DAO và dữ liệu | Truy vấn tham số hóa, đọc và ghi bản ghi, chọn kết nối và quản lý giao dịch | `app.dao`, `app.db` |
| Hỗ trợ | Kiểu tiền tệ, kiểm tra định dạng, bảo vệ phiên và dữ liệu nhạy cảm, đọc tệp XLSX | `app.core` |
| Khởi tạo | Cấu hình kết nối, đăng ký route giao diện và API, khởi động bộ lập lịch sao lưu | Điểm vào ứng dụng Web |

### 2.3 Thiết kế chi tiết gói và phụ thuộc

![Hình 03.2. Phụ thuộc gói](figures/03-goi.svg)

*Hình 03.2. Phụ thuộc gói*

<details>
<summary>Mã Mermaid</summary>

```mermaid
flowchart TB
    UI["app.static<br/>điều hướng, màn hình và HTTP client"]
    API["app.api<br/>tài khoản, cư trú, phiếu, tài chính,<br/>báo cáo, thông báo, vận hành"]
    SRV["app.services<br/>quy tắc và điều phối giao dịch"]
    DAO["app.dao<br/>truy xuất và tổng hợp dữ liệu"]
    DB["app.db<br/>kết nối, giao dịch và lược đồ"]
    CORE["app.core<br/>cấu hình, bảo mật, tiền tệ và xử lý tệp"]
    UI --> API --> SRV --> DAO --> DB
    API --> CORE
    SRV --> CORE
    SRV -. "Quản lý phạm vi giao dịch" .-> DB
    DB --> CORE
```

</details>

| Gói nghiệp vụ | Route → Service | DAO và phần dùng chung | Trách nhiệm giao dịch |
| --- | --- | --- | --- |
| Tài khoản | `auth_routes` → `auth_service` | `auth_dao`, `security`, audit | Duyệt tài khoản, đổi mật khẩu và thay phiên |
| Căn hộ, cư trú | `household_routes` → `household_service` | `household_dao`, `xlsx_util`, định dạng, audit | Cập nhật hồ sơ, lịch sử cư trú và xác nhận lô nhập |
| Ticket | `ticket_routes` → `ticket_service` | `ticket_dao`, hàm cập nhật hộ/nhân khẩu, thông báo | Duyệt và áp dụng hồ sơ trong cùng đơn vị công việc |
| Thu phí | `billing_routes` → `billing_service` | `billing_dao`, `Decimal`, audit, thông báo | Phát hành theo kỳ, thu, đối soát, chốt sổ |
| Báo cáo | `report_routes` → `report_service` | DAO đọc và tổng hợp dữ liệu, định dạng CSV | Xác định quyền, chuẩn hóa bộ lọc và dùng chung nguồn số liệu cho màn hình và tệp xuất |
| Thông báo và vận hành | `notification_routes`, `system_routes` → các service tương ứng | `notification_dao`, `system_dao`, bộ kết nối và hệ tệp | Công bố, thu hồi, audit, sao lưu và phục hồi |

API xác thực phiên đối với yêu cầu cần đăng nhập và chuyển yêu cầu cho Service. Service kiểm tra quyền nghiệp vụ và mở giao dịch trước các phép ghi liên quan. DAO thực thi truy vấn với kết nối của giao dịch đó. Khi một thao tác gọi nhiều DAO, các DAO dùng chung kết nối để Service có thể xác nhận hoặc hoàn tác toàn bộ. Kiểu bản ghi trả về thống nhất nội dung trường giữa các cấu hình dữ liệu.

## 3. Thiết kế chi tiết

### 3.1 Thiết kế cơ sở dữ liệu

#### 3.1.1 Biểu đồ thực thể liên kết

**Căn hộ, cư trú và tài chính**

![Hình 03.3. ERD căn hộ, cư trú và tài chính](figures/03-erd-nghiep-vu.svg)

*Hình 03.3. ERD căn hộ, cư trú và tài chính*

<details>
<summary>Mã Mermaid</summary>

```mermaid
erDiagram
    direction LR
    APARTMENTS ||--o{ HOUSEHOLDS : "có lịch sử hộ"
    HOUSEHOLDS ||--o{ RESIDENTS : "gồm"
    RESIDENTS ||--o{ RESIDENCE_RECORDS : "có biến động"
    HOUSEHOLDS ||--o{ INVOICES : "nhận hóa đơn"
    FEE_CATEGORIES ||--o{ INVOICES : "áp dụng"
    HOUSEHOLDS ||--o{ PAYMENTS : "nộp"
    FEE_CATEGORIES ||--o{ PAYMENTS : "phân loại"
    INVOICES o|--o{ PAYMENTS : "ghi nhận thu"
    USERS o|--o{ PAYMENTS : "xác nhận"
    USERS ||--o{ DEBT_CLOSINGS : "chốt"
```

</details>

**Tài khoản, tương tác và vận hành**

![Hình 03.4. ERD tài khoản, tương tác và vận hành](figures/03-erd-van-hanh.svg)

*Hình 03.4. ERD tài khoản, tương tác và vận hành*

<details>
<summary>Mã Mermaid</summary>

```mermaid
erDiagram
    direction LR
    HOUSEHOLDS o|--o{ USERS : "gắn tài khoản"
    HOUSEHOLDS ||--o{ TICKETS : "có yêu cầu"
    USERS ||--o{ TICKETS : "gửi"
    USERS o|--o{ TICKETS : "xử lý"
    USERS ||--o{ IMPORT_HISTORIES : "nhập"
    USERS o|--o{ NOTIFICATIONS : "phát hành"
    USERS o|--o{ AUDIT_LOGS : "gắn thao tác"
    USERS o|--o{ BACKUPS : "tạo"
    REVOKED_SESSIONS {
      string jti PK
      datetime revoked_at
    }
```

</details>

`head_resident_id` tham chiếu một nhân khẩu thuộc chính hộ đó. Service xác minh quan hệ này khi gán chủ hộ. `revoked_sessions` lưu mã phiên đã thu hồi với khóa `jti`. Bảng thông báo chọn đối tượng nhận qua `target_group` và có thể tham chiếu hóa đơn, giao dịch hoặc phiếu qua `related_entity_id`.

#### 3.1.2 Đặc tả bảng

Các bảng dùng khóa chính số nguyên `id`, riêng `revoked_sessions` dùng `jti`. Trên MySQL, tiền lưu kiểu `DECIMAL(15,2)`, diện tích lưu kiểu `DECIMAL(10,2)`, ngày và thời điểm dùng `DATE` và `DATETIME`. Kỳ thu lưu dưới dạng `YYYY-MM`. Service dùng `Decimal` để tính tiền, API trao đổi các giá trị tiền dưới dạng chuỗi thập phân. Trong cấu hình SQLite cục bộ, DAO ánh xạ tiền và diện tích sang chuỗi thập phân chuẩn hóa và bật kiểm tra khóa ngoại.

| Bảng | Cột và kiểu dữ liệu quan trọng | Ràng buộc và ý nghĩa |
| --- | --- | --- |
| `apartments` | `apartment_number` chuỗi, `floor` số nguyên, `area` số thập phân, `status` mã trạng thái | Mã căn duy nhất, tầng 1–30, diện tích dương, trạng thái trống/đang ở/ngừng dùng |
| `households` | `household_code`, `apartment_id`, `head_resident_id`, `phone`, `status` | Mã hộ duy nhất, khóa ngoại căn. Liên kết chủ hộ được kiểm tra ở Service. Điện thoại mã hóa ở tầng ứng dụng |
| `residents` | `full_name`, `date_of_birth`, `gender`, `id_number`, `id_number_hash`, `relationship`, `household_id`, `status` | Khóa ngoại hộ, CCCD bảo vệ khi lưu, chỉ mục băm có khóa duy nhất nếu có CCCD |
| `users` | `username`, `password_hash`, `full_name`, `email`, `phone`, `role`, `status`, `household_id`, `failed_login_attempts`, `token_version`, `created_at` | Tên duy nhất, vai trò do Service kiểm tra, liên kết hộ có thể rỗng với tài khoản nội bộ |
| `residence_records` | `resident_id`, `type`, `from_date`, `to_date`, `address`, `reason`, `status` | Khóa ngoại nhân khẩu, ghi biến động và khoảng ngày cư trú |
| `import_histories` | `data_type`, `file_name`, `valid_rows`, `error_rows`, `imported_by`, `created_at` | Ghi kết quả từng lô và người nhập |
| `tickets` | `type`, `title`, `content`, `household_id`, `author_id`, `proposed_data`, `attachment_name`, `attachment_path`, `status`, `response`, `handler_id`, `created_at`, `responded_at` | Khóa ngoại hộ, người gửi và người xử lý. JSON đề xuất có thể lưu giá trị gốc |
| `fee_categories` | `name`, `type`, `unit_price`, `start_date`, `end_date`, `due_day`, `status` | Phân biệt phí bắt buộc theo diện tích và quỹ tự nguyện. Khoảng hiệu lực dùng để chọn danh mục và đơn giá phù hợp với kỳ |
| `invoices` | `household_id`, `fee_category_id`, `billing_month`, `area`, `unit_price`, `amount`, `previous_debt`, `paid_amount`, `due_date`, `status` | Duy nhất hộ–loại phí–kỳ, lưu ảnh chụp diện tích và đơn giá, dư kỳ = số phải thu − đã nộp |
| `payments` | `receipt_code`, `household_id`, `invoice_id`, `fee_category_id`, `amount`, `method`, `reference_code`, `paid_at`, `collector_id`, `status` | Thanh toán bắt buộc gắn với hóa đơn đúng hộ và đúng loại phí. Đóng góp tự nguyện để trống `invoice_id`. Mã biên lai duy nhất, chỉ cấp biên lai cho giao dịch đã xác nhận |
| `debt_closings` | `billing_month`, `total_receivable`, `total_collected`, `total_remaining`, `closed_by`, `closed_at` | Mỗi kỳ một bản ghi. Các tổng là ảnh chụp ở thời điểm chốt |
| `notifications` | `title`, `content`, `type`, `target_group`, `related_entity_id`, `publisher_id`, `effective_from`, `effective_to`, `status`, `created_at` | Chọn tập người nhận, trạng thái công bố và khoảng hiệu lực |
| `audit_logs` | `user_id`, `action`, `target`, `result`, `is_alert`, `created_at` | Audit thao tác. Xác nhận cảnh báo tạo thêm dòng nhật ký |
| `backups` | `file_name`, `type`, `status`, `created_by`, `created_at` | Lưu siêu dữ liệu. Kho sao lưu chứa dữ liệu, chứng từ liên quan và thông tin kiểm tra toàn vẹn |
| `revoked_sessions` | `jti` chuỗi, `revoked_at` thời điểm | Khóa phiên đã thu hồi và thời điểm thu hồi |

Tách danh mục, hóa đơn và giao dịch để việc sửa cấu hình hoặc thay đổi diện tích căn hộ chỉ ảnh hưởng đến lần lập kỳ sau. Lưu bản chụp đơn giá và diện tích trên hóa đơn tại thời điểm phát hành. Dùng chỉ mục cho mã căn, mã hộ, định danh cư dân, kỳ và trạng thái hóa đơn, mã tham chiếu, người nhận thông báo và thời điểm ghi nhật ký.

#### 3.1.3 Tính nhất quán của số liệu

| Nghiệp vụ | Ràng buộc thiết kế |
| --- | --- |
| Phát hành kỳ thu | Service chọn danh mục theo loại, trạng thái và khoảng hiệu lực của kỳ. Khi phát hành, kiểm tra lại dữ liệu và dùng khóa duy nhất `(household_id, fee_category_id, billing_month)` để bảo vệ khỏi ghi trùng |
| Thu và đối soát | Trong giao dịch, kiểm tra trạng thái khoản thu, đối chiếu cặp hộ–loại phí của hóa đơn, đọc lại dư nợ và kiểm tra mã tham chiếu. Khóa bản ghi cần cập nhật trên MySQL để hai lượt thu cùng lúc dùng đúng số dư. Ghi giao dịch, cập nhật hóa đơn, nhật ký và thông báo trước khi commit |
| Báo cáo quỹ | Chuẩn hóa một tháng thành khoảng tháng có cùng hai đầu. Lọc giao dịch đã xác nhận từ đầu tháng đầu tiên đến trước đầu tháng sau tháng cuối. Màn hình và CSV dùng chung truy vấn và tổng hợp |
| Báo cáo phí bắt buộc | Lọc hóa đơn theo kỳ phát sinh. Số đã nộp và dư nợ tính trên hóa đơn của kỳ đó. Nợ tham chiếu trên hóa đơn kỳ mới không được cộng lại vào tổng công nợ |
| Chốt sổ | Mỗi kỳ có một bộ tổng lưu tại lúc chốt. Thu bổ sung cập nhật dư nợ trên hóa đơn. Khi người dùng xem lại, ghi nhãn để phân biệt tổng đã chốt và số dư hiện hành |

### 3.2 Thiết kế lớp và xử lý nghiệp vụ

#### 3.2.1 Mô hình lớp nghiệp vụ thu phí

Mô hình lớp xác định thuộc tính và trách nhiệm của các đối tượng trong luồng lập kỳ, tra cứu và thu tiền. Thực thể dữ liệu thuộc mô hình nghiệp vụ. Service áp dụng quy tắc tính phí và điều phối giao dịch. DAO cung cấp các thao tác lưu trữ cần cho Service.

![Hình 03.5. Mô hình lớp nghiệp vụ thu phí](figures/03-lop.svg)

*Hình 03.5. Mô hình lớp nghiệp vụ thu phí*

<details>
<summary>Mã Mermaid</summary>

```mermaid
classDiagram
    direction TB
    class FeeCategory {
      +int id
      +string type
      +Decimal unitPrice
      +Date startDate
      +Date endDate
    }
    class Invoice {
      +int id
      +int householdId
      +string billingMonth
      +Decimal area
      +Decimal unitPrice
      +Decimal amount
      +Decimal paidAmount
    }
    class Payment {
      +int invoiceId
      +Decimal amount
      +string status
      +string referenceCode
      +string receiptCode
    }
    class BillingService {
      +previewMonthlyBilling(month, category)
      +issueMonthlyBilling(month, category)
      +recordPayment(household, invoice, amount)
      +reconcileTransfer(payment, decision)
      +closeDebtPeriod(month)
    }
    class BillingDAO {
      +findFeesForPeriod(month)
      +findInvoiceForUpdate(id)
      +insertPayment(payment)
      +updateInvoiceBalance(invoice)
    }
    BillingService ..> BillingDAO : gọi truy xuất
    BillingDAO ..> Invoice : ghi và đọc
    FeeCategory "1" -- "0..*" Invoice : áp dụng
    FeeCategory "1" -- "0..*" Payment : phân loại
    Invoice "0..1" -- "0..*" Payment : ghi nhận thu
```

</details>

| Thành phần | Thuộc tính hoặc dữ liệu vào | Hành vi hoặc quy tắc |
| --- | --- | --- | --- |
| `FeeCategory` | Loại khoản, đơn giá và thời gian hiệu lực | Chọn đúng đơn giá cho kỳ hoặc đúng đợt đóng góp tự nguyện |
| `Invoice` | Hộ, kỳ, ảnh chụp đơn giá và diện tích, số phải thu, số đã nộp | Cung cấp số dư của kỳ. Chỉ thay đổi số đã nộp khi giao dịch đủ điều kiện |
| `Payment` | Hộ, loại phí, hóa đơn nếu có, số tiền, phương thức, tham chiếu và trạng thái | Di chuyển từ chờ đối soát đến xác nhận hoặc từ chối. Giao dịch được xác nhận có biên lai |
| `BillingService` | Người thao tác, kỳ, khoản thu và số tiền | Định giá, phát hành, ghi nhận thu, đối soát và chốt sổ theo BR-04–BR-09 của SRS |
| `BillingDAO` | Tiêu chí lọc và kết nối trong phạm vi giao dịch | Đọc danh mục, khóa hóa đơn khi ghi thu, thêm giao dịch và cập nhật số đã nộp |

#### 3.2.2 Biểu đồ trình tự

**Đăng nhập và phục hồi phiên – UC002**

![Hình 03.6. Trình tự đăng nhập và kiểm tra phiên](figures/03-trinh-tu-phien.svg)

*Hình 03.6. Trình tự đăng nhập và kiểm tra phiên*

<details>
<summary>Mã Mermaid</summary>

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant UI as Trình duyệt
    participant API as Auth route
    participant S as Auth service
    participant DB as Auth DAO và DB
    U->>UI: Nhập tên và mật khẩu
    UI->>API: POST /api/auth/login
    API->>S: login(username, password)
    S->>DB: Đọc tài khoản và trạng thái
    alt Hợp lệ
        S->>DB: Ghi nhận đăng nhập thành công
        S-->>API: Thông tin người dùng
        API-->>UI: 200 và Set-Cookie
        UI-->>U: Menu theo vai trò
    else Sai mật khẩu của tài khoản hoạt động
        S->>DB: Tăng số lần sai, khóa ở ngưỡng và ghi log
        API-->>UI: 401
    end
    UI->>API: GET /api/auth/me
    API->>S: Xác minh chữ ký, trạng thái, jti và version
    S-->>API: Thông tin phiên hợp lệ hoặc lỗi xác thực
    API-->>UI: Hồ sơ đã xác thực hoặc 401
```

</details>

**Tạo khoản phải thu và ghi nhận phí bắt buộc – UC011, UC014**

![Hình 03.7. Trình tự lập kỳ và thu phí bắt buộc](figures/03-trinh-tu-thu-phi.svg)

*Hình 03.7. Trình tự lập kỳ và thu phí bắt buộc*

<details>
<summary>Mã Mermaid</summary>

```mermaid
sequenceDiagram
    actor T as Thủ quỹ
    participant UI as Quản lý Thu phí
    participant API as Billing routes
    participant S as Billing service
    participant DB as DAO và cơ sở dữ liệu
    T->>UI: Chọn kỳ và loại phí
    UI->>API: POST /api/billing/preview
    API->>S: preview_monthly_billing
    S->>DB: Đọc đơn giá theo hiệu lực, hộ và hóa đơn cũ
    S-->>API: Bảng phí xem trước
    API-->>UI: 200 và bảng phí xem trước
    T->>UI: Xác nhận phát hành
    UI->>API: POST /api/billing/issue
    API->>S: issue_monthly_billing
    S->>DB: Kiểm tra lại và ghi hóa đơn, thông báo, nhật ký
    API-->>UI: 201 và số hóa đơn
    T->>UI: Chọn hộ, hóa đơn và số tiền đã nhận
    UI->>API: POST /api/payments/record
    API->>S: record_payment
    S->>DB: Kiểm tra hóa đơn, hộ, loại phí và khóa số dư
    alt Xử lý thành công
        S->>DB: Ghi khoản thu, hóa đơn, nhật ký và thông báo
        S->>DB: Commit giao dịch
        API-->>UI: 201 và thông tin biên lai
    else Dữ liệu hoặc lỗi lưu
        S->>DB: Rollback giao dịch
        API-->>UI: Thông báo lỗi
    end
```

</details>

**Duyệt cập nhật hồ sơ – UC008, UC009**

![Hình 03.8. Trình tự duyệt đề xuất](figures/03-trinh-tu-ticket.svg)

*Hình 03.8. Trình tự duyệt đề xuất*

<details>
<summary>Mã Mermaid</summary>

```mermaid
sequenceDiagram
    actor R as Cư dân
    participant API as Ticket routes
    participant S as Ticket service
    participant DB as Ticket DAO và hồ sơ
    actor A as BQT
    R->>API: Gửi đề xuất và chứng từ nếu có
    API->>S: create_ticket
    S->>DB: Lưu đề xuất và ảnh chụp dữ liệu gốc
    S-->>R: Ticket PENDING
    A->>API: Xem ticket và xác nhận quyết định
    API->>S: process_ticket
    S->>DB: Đọc lại hồ sơ hiện tại
    alt Hồ sơ gốc đã thay đổi và chưa xác nhận xử lý
        S-->>A: 409, yêu cầu đối chiếu lại
    else Duyệt và áp dụng
        S->>DB: Cập nhật hồ sơ, ticket, audit và thông báo
        S-->>A: Kết quả phê duyệt
    else Từ chối hoặc cần thông tin
        S->>DB: Lưu trạng thái và phản hồi
        S-->>A: Kết quả xử lý
    end
```

</details>

### 3.3 Đặc tả giao diện API

API cùng nguồn với giao diện và sử dụng tiền tố `/api`. Bản demo sử dụng HTTP qua loopback, còn profile `staging` sử dụng HTTPS. Yêu cầu và phản hồi nghiệp vụ dùng JSON, các danh sách phân trang dùng `page` và `page_size` với giới hạn 200 bản ghi/trang. Route tải tệp trả nội dung theo định dạng tương ứng.

| Module | Method và tài nguyên dưới `/api` | Dữ liệu chủ yếu và quyền |
| --- | --- | --- |
| Sức khỏe | GET `/health` | Trạng thái ứng dụng, dùng để kiểm tra khởi động |
| Phiên | POST `/auth/register`, `/auth/login`, `/auth/logout`, `/auth/change-password`<br>GET `/auth/me`<br>PUT `/auth/profile` | Đăng ký và đăng nhập từ màn hình khách. Hồ sơ, đổi mật khẩu dùng phiên. Đăng nhập và đổi mật khẩu cấp cookie |
| Quản trị tài khoản | GET/POST `/accounts`<br>PUT/DELETE `/accounts/{id}`<br>POST `/accounts/{id}/approve`, `/accounts/{id}/reject` | Hồ sơ, trạng thái, vai trò, hộ. BQT |
| Căn hộ, hộ, nhân khẩu | GET/POST `/apartments`, `/households`, `/residents`<br>PUT/DELETE `/apartments/{id}`, `/households/{id}`, `/residents/{id}`<br>GET `/households/{id}` | Lọc, phân trang, thuộc tính hồ sơ. Sửa bởi BQT, đọc theo vai trò và phạm vi hộ |
| Cư trú | GET/POST `/residence-records`<br>PUT `/residence-records/{id}` | Loại, khoảng ngày, địa chỉ, gia hạn/kết thúc sớm. Ghi bởi BQT |
| Nhập liệu | GET `/import/template/{data_type}`, `/import/histories`<br>POST `/import/preview`, `/import/confirm` | `csv_text` hoặc `xlsx_base64`, `data_type`, tên tệp khi xác nhận. BQT |
| Ticket | GET/POST `/tickets`<br>GET `/tickets/{id}`, `/tickets/{id}/attachment`<br>POST `/tickets/{id}/process` | Đề xuất và chứng từ theo hộ. Cư dân gửi, BQT quyết định |
| Danh mục | GET/POST `/fee-categories`<br>PUT/DELETE `/fee-categories/{id}` | Loại, đơn giá, hiệu lực, hạn. BQT quản lý, đọc theo nghiệp vụ |
| Lập kỳ và tra cứu | POST `/billing/preview`, `/billing/issue`<br>GET `/invoices`, `/payments`, `/payments/{id}/receipt` | Kỳ, loại phí, bộ lọc hộ. Lập kỳ bởi BQT/thủ quỹ, đọc theo phạm vi |
| Thu và đối soát | POST `/payments/transfer`, `/payments/record`, `/payments/{id}/reconcile` | Cư dân gửi thông tin chuyển khoản. BQT/thủ quỹ ghi nhận và đối soát |
| Chốt sổ | GET `/debt-closings`, `/debt-closings/{month}/export`<br>POST `/debt-closings/preview`, `/debt-closings/close` | Kỳ và xác nhận `force_close`. BQT/thủ quỹ |
| Báo cáo | GET `/reports/dashboard`, `/reports/financial`, `/reports/admin`, `/reports/export` | Bộ lọc tháng/khoảng, loại báo cáo và tham số. Báo cáo hành chính do BQT thực hiện |
| Thông báo | GET/POST `/notifications`<br>PUT `/notifications/{id}`<br>POST `/notifications/{id}/revoke` | Loại, đối tượng, ngày hiệu lực. BQT ghi, người nhận đọc |
| Audit và sao lưu | GET `/audit-logs`, `/backups`, `/backups/{id}/download`<br>POST `/audit-logs/{id}/acknowledge`, `/backups`, `/backups/{id}/verify`, `/backups/{id}/restore` | Mốc ngày, hành động hoặc ID bản sao lưu. BQT |

#### 3.3.1 Hợp đồng các API đi qua bốn luồng đề bài

| Phương thức và đường dẫn | Đầu vào chính | Đầu ra thành công | Lỗi/điều kiện cần xử lý |
| --- | --- | --- | --- |
| POST `/api/auth/register` | `username`, `full_name`, `password`, `confirm_password`, `household_code` và thông tin liên hệ nếu có | 201, `message` và `user` ở trạng thái chờ duyệt | 400 nhập sai, 409 tên trùng |
| POST `/api/auth/login` | `username`, `password` | 200, `user` và cookie phiên | 401 xác thực thất bại hoặc tài khoản chưa phù hợp |
| POST `/api/fee-categories` | `name`, `type`, `unit_price` cho phí bắt buộc, `start_date`, `end_date`, `due_day` | 201, `fee_category` | 400 dữ liệu sai, 403 thiếu quyền |
| POST `/api/billing/preview` | `billing_month`, `fee_category_id` hoặc `ALL` | 200, `items`, `count`, tổng số tiền và số bản ghi bỏ qua | 400 kỳ/danh mục sai |
| POST `/api/billing/issue` | Cùng đầu vào xem trước | 201, `issued_count`, kỳ thu và tổng | 409 khi toàn bộ hóa đơn đã tồn tại |
| POST `/api/payments/record` | `household_id`, `fee_category_id`, `invoice_id` cho hóa đơn, `amount`, `method`, `reference_code` khi chuyển khoản | 201, `payment` có mã biên lai và trạng thái | 400 nếu tiền không hợp lệ hoặc hộ và loại phí không khớp với hóa đơn, 409 nếu trùng tham chiếu |
| POST `/api/payments/{id}/reconcile` | `approve`, `note` | 200, giao dịch đã xử lý | 409 trạng thái không còn chờ |
| GET `/api/reports/financial` | `billing_month` hoặc `from_month` / `to_month`. Hai dạng bộ lọc dùng cùng quy tắc kỳ | 200, tổng phải thu, đã thu, còn nợ và thu quỹ theo phạm vi đã chọn | 400 bộ lọc không hợp lệ, 403 thiếu quyền |
| GET `/api/reports/export` | `kind`, bộ lọc tương ứng với kỳ tài chính hoặc báo cáo hành chính | 200, CSV UTF-8 BOM và tên tệp tải xuống | 400 bộ lọc sai, 403 thiếu quyền |

Phản hồi lỗi dùng `error` và `code`, kèm `field` hoặc `details` khi có dữ liệu để người dùng sửa lỗi. Mã 400 dành cho đầu vào không hợp lệ, 401 cho xác thực, 403 cho quyền, 404 cho tài nguyên không tồn tại, 409 cho xung đột và 500 cho lỗi hệ thống hoặc dữ liệu.

### 3.4 Thiết kế giao diện người dùng

#### 3.4.1 Điều hướng và bố cục màn hình

![Hình 03.9. Điều hướng các màn hình](figures/03-dieu-huong.svg)

*Hình 03.9. Điều hướng các màn hình*

<details>
<summary>Mã Mermaid</summary>

```mermaid
flowchart LR
    A["Mở ứng dụng"]
    A --> B{"Phiên còn hiệu lực?"}
    B -- "Chưa có" --> C["Đăng nhập"]
    C <--> D["Gửi đăng ký"]
    B -- "Có" --> E["Tổng quan và menu theo vai trò"]
    C -- "Đăng nhập thành công" --> E
    E --> F["Hộ khẩu và nhân khẩu"]
    E --> G["Thu phí và công nợ"]
    E --> H["Thống kê và báo cáo"]
    E --> I["Ticket và thông báo"]
    E --> J["Tài khoản, audit và sao lưu"]
    E --> K["Hồ sơ cá nhân"]
    E -- "Đăng xuất hoặc hết phiên" --> C
```

</details>

| Màn hình | Bố cục và dữ liệu chính | Sự kiện thường dùng |
| --- | --- | --- |
| Đăng nhập/đăng ký | Tab trong thẻ xác thực. Ô tên, mật khẩu và trường hồ sơ | Đăng nhập, báo lỗi trường, gửi đăng ký và nhận thông báo chờ duyệt |
| Tổng quan | Menu trái, tiêu đề vai trò, thẻ chỉ số và biểu đồ | Đi đến thu phí, công nợ hoặc thông báo |
| Căn hộ/hộ/nhân khẩu | Thanh lọc, thẻ trạng thái, bảng, modal sửa và thẻ chi tiết | Tra cứu, thay đổi hồ sơ, nhập CSV/Excel, xem biến động |
| Thu phí | Tab thu nhanh, công nợ, đối soát, lập kỳ, chốt và danh mục | Chọn hộ, khoản, nhập tiền và xem biên lai |
| Thống kê | Bộ lọc thời gian, thẻ tổng số, biểu đồ, bảng chi tiết và nút xuất | Xem thống kê, xuất CSV và in |
| Ticket | Danh sách, trạng thái, modal nội dung, bảng giá trị cũ/mới/hiện tại | Gửi, xem chứng từ, quyết định hoặc yêu cầu bổ sung |
| Thông báo / hệ thống | Danh sách, bộ lọc, trạng thái và thao tác theo vai trò | Công bố, xem, thu hồi, ghi nhận audit, kiểm tra bản sao lưu |

Giao diện dùng màu xanh cho điều hướng, xanh lá cho thành công, đỏ cho lỗi và cam cho cảnh báo. Màn hình BQT và thủ quỹ đặt hành động gần dữ liệu và hiển thị lỗi cạnh trường. Với màn hình hẹp, giao diện thu gọn menu và cho phép cuộn bảng. Biên lai và báo cáo tài chính có bố cục in riêng. Menu hiển thị chức năng theo vai trò. Máy chủ xác minh quyền ở từng API.

#### 3.4.2 Mockup và đặc tả item màn hình Thu phí nhanh

![Hình 03.10. Luồng thao tác Thu phí nhanh](figures/03-mockup-thu-phi.svg)

*Hình 03.10. Luồng thao tác Thu phí nhanh*

<details>
<summary>Mã Mermaid</summary>

```mermaid
flowchart TB
    H["BlueMoon AMS · Quản lý thu phí · Thủ quỹ"]
    N["Thu phí nhanh | Công nợ | Đối soát | Lập kỳ | Chốt sổ | Danh mục"]
    subgraph BODY["Vùng thao tác"]
      direction LR
      L["Tra cứu hộ<br/>Mã căn, mã hộ, chủ hộ<br/>Danh sách và phân trang"]
      R["Hộ được chọn<br/>Kỳ · khoản · phải thu · đã nộp · còn lại<br/>Thu tiền hoặc đóng góp tự nguyện"]
      L --> R
    end
    M["Hộp xác nhận<br/>Số tiền · phương thức · mã tham chiếu khi cần"]
    B["Phản hồi<br/>Biên lai hoặc lỗi cần sửa"]
    H --> N --> BODY --> M --> B
    classDef head fill:#153457,color:#fff,stroke:#153457
    classDef pane fill:#eaf3fc,stroke:#5482a8,color:#132d44
    class H head
    class L,R,M pane
```

</details>

![Hình 03.11. Bố cục minh họa màn hình Thu phí nhanh](figures/03-wireframe-thu-phi.svg)

*Hình 03.11. Bố cục minh họa màn hình Thu phí nhanh. Hộp xác nhận được thể hiện ngay dưới bảng để minh họa dữ liệu sẽ xuất hiện sau khi chọn Thu tiền.*

| Item | Kiểu / yêu cầu dữ liệu | Sự kiện và phản hồi |
| --- | --- | --- |
| Tìm hộ | Ô văn bản, từ khóa tùy chọn | Gọi API lọc trên máy chủ, cập nhật danh sách và số trang |
| Hộ và khoản phải thu | Nút chọn hộ, bảng hóa đơn thuộc hộ | Mở danh sách khoản còn nợ. Chọn một hàng để mở hộp xác nhận |
| Số tiền | Ô số dương, mặc định theo số dư của hóa đơn nếu có | Máy chủ kiểm tra số tiền trước khi ghi |
| Phương thức và mã tham chiếu | Tiền mặt hoặc chuyển khoản. Mã tham chiếu bắt buộc khi chuyển khoản | Hiển thị ô mã khi chọn hình thức tương ứng |
| Xác nhận | Nút submit | Gửi yêu cầu ghi nhận, trả lỗi vào biểu mẫu hoặc mở biên lai |
| Quỹ tự nguyện | Chọn quỹ đang mở và nhập số tiền | Ghi theo quỹ riêng, không gắn khoản đóng góp với hóa đơn bắt buộc |

## 4. Thiết kế vận hành và định hướng mở rộng

### 4.1 Bảo vệ phiên và dữ liệu

Mật khẩu được băm bằng PBKDF2-SHA256 với salt riêng. Máy chủ ký cookie phiên, giới hạn thời hạn và cấu hình `HttpOnly`, `SameSite` và `Secure` trong môi trường HTTPS. Mỗi yêu cầu nghiệp vụ xác minh chữ ký, hạn phiên, trạng thái tài khoản và quyền đối với dữ liệu được gọi. Đăng xuất thu hồi mã phiên `jti`. Đổi mật khẩu cập nhật phiên bản xác thực của tài khoản để thu hồi các phiên cũ.

Các trường CCCD, điện thoại và email thuộc phạm vi mã hóa khi lưu. Chỉ mục HMAC của CCCD phục vụ kiểm tra trùng và tra cứu chính xác trong phạm vi quyền. API chọn trường được phép trả theo vai trò và hộ. Tệp chứng từ lưu trong kho do máy chủ quản lý và chỉ tải qua API đã xác thực. Khi BQT xác nhận cảnh báo, hệ thống ghi thêm nhật ký với người thao tác và thời điểm.

### 4.2 Sao lưu và phục hồi

Bộ lập lịch kiểm tra định kỳ khi ứng dụng chạy và tạo bản tự động nếu bản đã xác minh gần nhất không còn dùng được hoặc đã đến hạn. Một đầu mối được quyền tạo bản tự động tại mỗi thời điểm. Lỗi được ghi nhật ký và tạo cảnh báo. Mỗi bản sao có thời điểm, trạng thái, dữ liệu, tập chứng từ tương ứng và thông tin kiểm tra toàn vẹn theo cấu hình MySQL hoặc SQLite.

BQT chọn một điểm sao lưu, kiểm tra tính toàn vẹn và tạo bản bảo toàn trước khi phục hồi. Trong thời gian chuyển dữ liệu, hệ thống tạm dừng thao tác ghi cần thiết. Sau khi phục hồi, kiểm tra lại hóa đơn, giao dịch, cư trú và khả năng mở chứng từ trước khi cho phép người dùng thao tác. [UC020](02-phan-tich-yeu-cau.md#321-uc020--sao-lưu-và-phục-hồi) · [NFR-05](02-phan-tich-yeu-cau.md#42-yêu-cầu-phi-chức-năng-và-tiêu-chí-đo)

### 4.3 Định hướng V2

Thiết kế V2 dùng lại căn hộ, hộ, kỳ thu, giao dịch và quyền tài chính. Phí gửi xe bổ sung hồ sơ phương tiện, hộ đăng ký, thời gian hiệu lực và bảng đơn giá theo loại xe. Thu hộ bổ sung loại dịch vụ, nguồn thông báo, hộ, kỳ và số tiền từ nhà cung cấp. Khi đưa hai nhóm phí này vào thiết kế chi tiết, truy vết nguồn tính tiền trên khoản phải thu và giữ nguyên số liệu đã phát hành của các kỳ trước. [Phạm vi V2 và backlog](01-tai-lieu-du-an.md#32-product-backlog-và-kế-hoạch-sprint)
