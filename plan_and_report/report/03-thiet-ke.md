# 03 – Tài liệu thiết kế phần mềm

**Đại học Bách khoa Hà Nội · Viện Công nghệ thông tin và Truyền thông**  
**Học phần** IT3180 – Nhập môn Công nghệ phần mềm · **Học kỳ** 20261 · **Nhóm** 20  
**Đề tài** Xây dựng phần mềm quản lý và thu phí ở chung cư BlueMoon  
**Phiên bản SDD** 1.0 · **Mốc đối chiếu** 15/12/2026 · **Mã nguồn sản phẩm** `2cc07a7`

## Mục lục

1. [Giới thiệu](#1-giới-thiệu)
2. [Thiết kế kiến trúc](#2-thiết-kế-kiến-trúc)
3. [Thiết kế chi tiết](#3-thiết-kế-chi-tiết)
4. [Đối chiếu hiện thực và phạm vi phát triển](#4-đối-chiếu-hiện-thực-và-phạm-vi-phát-triển)

## 1. Giới thiệu

### 1.1 Mục đích và phạm vi

SDD mô tả cách hiện thực các UC001–UC020 của BlueMoon AMS. Tài liệu bao gồm kiến trúc, phụ thuộc gói, lớp và trình tự xử lý, mô hình lưu trữ, API và giao diện. Mô hình bên dưới dựa trên cấu trúc bản Web hiện hành. Phần §4 nêu các điểm khác biệt so với đặc tả và công việc còn lại.

### 1.2 Thuật ngữ

| Thuật ngữ | Nội dung |
| --- | --- |
| ASGI, Starlette, Uvicorn | Giao diện ứng dụng máy chủ Python, framework định tuyến, và máy chủ chạy ứng dụng |
| SPA | Giao diện HTML/CSS/JavaScript với điều hướng bằng hash ngay trong một trang |
| API / Service / DAO | Route tiếp nhận yêu cầu, lớp xử lý quy tắc nghiệp vụ và phần truy xuất dữ liệu |
| RBAC / phiên ký | Kiểm tra vai trò và phạm vi dữ liệu. Cookie chứa payload phiên do máy chủ ký |
| Lược đồ / ảnh chụp nghiệp vụ | Định nghĩa các bảng và ràng buộc / giá trị được ghi tại thời điểm lập hóa đơn hoặc chốt kỳ |

### 1.3 Nguồn tham khảo

- Nghiệp vụ và định hướng của nhóm. [SRS](02-phan-tich-yeu-cau.md) · [WBS](../../docs/02_Tai_lieu_Ke_hoach_Du_an_BlueMoon.md)
- Bố cục kiến trúc, gói, cơ sở dữ liệu, lớp, API và GUI. [Mẫu SDD](<../topic_and_references/references/03 - Thiet ke/Mau_Tai lieu thiet ke phan mem SDD.docx>) · [SDD Nhóm 12](<../topic_and_references/references/03 - Thiet ke/SDD_BlueMoon_Nhom12_copy.docx>) · [Báo cáo Nhóm 12, chương 4](<../topic_and_references/references/06 - Ket qua BTL cuoi cung/BAO_CAO_BTL.pdf>)
- Mã đối chiếu. [Khởi tạo ứng dụng](../../bluemoon-web/app/main.py) · [Schema SQLite](../../bluemoon-web/app/db/schema.sql) · [Schema MySQL](../../bluemoon-web/app/db/schema_mysql.sql)

## 2. Thiết kế kiến trúc

### 2.1 Lựa chọn kiến trúc

Nhóm tổ chức ứng dụng theo các tầng giao diện, API, nghiệp vụ và truy xuất dữ liệu trong cùng tiến trình web. Cấu trúc này cho phép một route dùng chung quy tắc nghiệp vụ với các route khác và giúp bộ kiểm thử ASGI gọi API với dữ liệu riêng. Trình duyệt nhận cả giao diện tĩnh lẫn API từ cùng ứng dụng. SQLite giúp khởi động bản demo với bộ dữ liệu mẫu trên một máy. MySQL tập trung là hướng hoàn thiện lưu trữ nhiều máy theo đề bài. Lịch sử mã từng có Java/Swing và chuyển sang bản Web tại `e31399b`. Định hướng Java desktop của đề và trạng thái xác nhận nền tảng được theo dõi trong RL-06. [README dự án](../../README.md) · [Tuyên ngôn và kế hoạch](01-tai-lieu-du-an.md)

### 2.2 Thiết kế tổng quan và triển khai

![H?nh 03.1. Kiến trúc và triển khai bản demo](figures/03-kien-truc.svg)

*H?nh 03.1. Kiến trúc và triển khai bản demo*

<details>
<summary>M? Mermaid</summary>

```mermaid
flowchart TB
    U["BQT · Thủ quỹ · Cư dân"]
    subgraph Host["Máy chạy bản demo"]
      UI["Trình duyệt<br/>HTML · CSS · JavaScript"]
      subgraph Server["Python · Uvicorn · Starlette"]
        R["Static route và REST API"]
        S["Service theo nghiệp vụ"]
        D["DAO và bộ kết nối DB"]
        J["Lifespan và lịch sao lưu"]
      end
      DB[("SQLite<br/>15 bảng")]
      FS["Tệp đính kèm và bản sao lưu"]
    end
    MY[("MySQL tập trung<br/>schema và adapter")]
    U --> UI
    UI -- "HTTP loopback · JSON và tệp" --> R
    R --> S --> D --> DB
    J --> S
    S --> FS
    D -. "Cấu hình tùy chọn, cần tích hợp" .-> MY
    classDef primary fill:#eaf3fc,stroke:#5482a8,color:#132d44
    class R,S,D,DB primary
```

</details>

| Khối | Trách nhiệm | Bố trí trong mã |
| --- | --- | --- |
| Giao diện | Biểu mẫu, kiểm tra cơ bản, bảng/đồ thị, menu theo vai trò, in và tải tệp | `app/static/index.html`, `js/app.js`, `js/views/`, `css/styles.css` |
| API | Đọc HTTP request, phiên, tham số lọc, điều phối tới service và đóng gói phản hồi lỗi | `app/api/*_routes.py`, `app/api/helpers.py` |
| Service | Quan hệ căn/hộ/nhân khẩu, quy tắc phí, quyền, giao dịch, thông báo, báo cáo | `app/services/*_service.py` |
| DAO / dữ liệu | Truy vấn tham số hóa, thao tác trên bảng, kết nối, transaction, schema và seed | `app/dao/`, `app/db/` |
| Hỗ trợ | Kiểu Decimal, kiểm tra định dạng, cookie phiên, bảo vệ trường dữ liệu nhạy cảm, xử lý XLSX | `app/core/` |
| Khởi tạo | Mount tệp tĩnh, tổng hợp route, init DB và khởi chạy vòng lịch | `run.py`, `app/main.py` |

### 2.3 Thiết kế chi tiết gói và phụ thuộc

![H?nh 03.2. Phụ thuộc gói](figures/03-goi.svg)

*H?nh 03.2. Phụ thuộc gói*

<details>
<summary>M? Mermaid</summary>

```mermaid
flowchart TB
    UI["app.static<br/>app.js · views · api.js"]
    API["app.api<br/>auth · household · ticket · billing<br/>report · notification · system"]
    SRV["app.services<br/>các module nghiệp vụ cùng tên"]
    DAO["app.dao<br/>base · auth · household · ticket<br/>billing · notification · system"]
    DB["app.db<br/>database · seed · schema"]
    CORE["app.core<br/>config · security · crypto · formatting · xlsx_util"]
    UI --> API --> SRV --> DAO --> DB
    API --> CORE
    SRV --> CORE
    SRV -. "Giao dịch và một số truy vấn trực tiếp" .-> DB
    DB --> CORE
```

</details>

| Gói nghiệp vụ | Route → Service | DAO và phần dùng chung | Trách nhiệm giao dịch |
| --- | --- | --- | --- |
| Tài khoản | `auth_routes` → `auth_service` | `auth_dao`, `security`, audit | Duyệt tài khoản, đổi mật khẩu và thay phiên |
| Căn hộ, cư trú | `household_routes` → `household_service` | `household_dao`, `xlsx_util`, định dạng, audit | Cập nhật hồ sơ, lịch sử cư trú và xác nhận lô nhập |
| Ticket | `ticket_routes` → `ticket_service` | `ticket_dao`, hàm cập nhật hộ/nhân khẩu, thông báo | Duyệt và áp dụng hồ sơ trong cùng đơn vị công việc |
| Thu phí | `billing_routes` → `billing_service` | `billing_dao`, `Decimal`, audit, thông báo | Phát hành theo kỳ, thu, đối soát, chốt sổ |
| Báo cáo | `report_routes` → `report_service` | Truy vấn đọc trực tiếp qua bộ kết nối DB, định dạng CSV | Tổng hợp theo bộ lọc và phạm vi vai trò |
| Thông báo và vận hành | `notification_routes`, `system_routes` → các service tương ứng | `notification_dao`, `system_dao`, bộ kết nối và hệ tệp | Công bố, thu hồi, audit, sao lưu và phục hồi |

Phụ thuộc chủ yếu đi từ UI tới API rồi Service. DAO tái sử dụng các hàm đọc bản ghi, lấy giá trị đơn và ghi dữ liệu của `base_dao`. Service sở hữu ranh giới giao dịch và dùng cùng kết nối khi gọi nghiệp vụ con. Một số truy vấn còn ở Service, thể hiện bằng cạnh nét đứt trên biểu đồ.

## 3. Thiết kế chi tiết

### 3.1 Thiết kế cơ sở dữ liệu

#### 3.1.1 Biểu đồ thực thể liên kết

**Căn hộ, cư trú và tài chính**

![H?nh 03.3. ERD căn hộ, cư trú và tài chính](figures/03-erd-nghiep-vu.svg)

*H?nh 03.3. ERD căn hộ, cư trú và tài chính*

<details>
<summary>M? Mermaid</summary>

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

![H?nh 03.4. ERD tài khoản, tương tác và vận hành](figures/03-erd-van-hanh.svg)

*H?nh 03.4. ERD tài khoản, tương tác và vận hành*

<details>
<summary>M? Mermaid</summary>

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

`head_resident_id` là liên kết nghiệp vụ từ hộ đến một nhân khẩu thuộc hộ. Service kiểm tra giá trị này. Lược đồ SQLite không khai báo khóa ngoại cho trường đó. `revoked_sessions` lưu mã phiên đã thu hồi với khóa `jti`. Bảng thông báo định tuyến qua `target_group` và `related_entity_id` tùy loại sự kiện. [Lược đồ SQLite](../../bluemoon-web/app/db/schema.sql)

#### 3.1.2 Đặc tả bảng

Các bảng nghiệp vụ dùng `id` kiểu INTEGER làm khóa chính SQLite, ngoại trừ `revoked_sessions`. Ngày và thời điểm SQLite lưu dạng TEXT. Tiền và diện tích lưu dưới dạng TEXT chuẩn hóa, tính toán bằng `Decimal`. MySQL mô tả `DECIMAL(15,2)` cho tiền và `DECIMAL(10,2)` cho diện tích. Khóa ngoại SQLite được bật khi kết nối.

| Bảng | Cột và kiểu dữ liệu quan trọng | Ràng buộc và ý nghĩa |
| --- | --- | --- |
| `apartments` | `apartment_number` TEXT, `floor` INTEGER, `area` số thập phân, `status` TEXT | Mã căn duy nhất, tầng 1–30, diện tích dương tại Service, trạng thái trống/đang ở/ngừng dùng |
| `households` | `household_code`, `apartment_id`, `head_resident_id`, `phone`, `status` | Mã hộ duy nhất, khóa ngoại căn. Liên kết chủ hộ được kiểm tra ở Service. Điện thoại mã hóa ở tầng ứng dụng |
| `residents` | `full_name`, `date_of_birth`, `gender`, `id_number`, `id_number_hash`, `relationship`, `household_id`, `status` | Khóa ngoại hộ, CCCD bảo vệ khi lưu, chỉ mục băm có khóa duy nhất nếu có CCCD |
| `users` | `username`, `password_hash`, `full_name`, `email`, `phone`, `role`, `status`, `household_id`, `failed_login_attempts`, `token_version`, `created_at` | Tên duy nhất, vai trò do Service kiểm tra, liên kết hộ có thể rỗng với tài khoản nội bộ |
| `residence_records` | `resident_id`, `type`, `from_date`, `to_date`, `address`, `reason`, `status` | Khóa ngoại nhân khẩu, ghi biến động và khoảng ngày cư trú |
| `import_histories` | `data_type`, `file_name`, `valid_rows`, `error_rows`, `imported_by`, `created_at` | Ghi kết quả từng lô và người nhập |
| `tickets` | `type`, `title`, `content`, `household_id`, `author_id`, `proposed_data`, `attachment_name`, `attachment_path`, `status`, `response`, `handler_id`, `created_at`, `responded_at` | Khóa ngoại hộ, người gửi và người xử lý. JSON đề xuất có thể lưu giá trị gốc |
| `fee_categories` | `name`, `type`, `unit_price`, `start_date`, `end_date`, `due_day`, `status` | Phân biệt phí bắt buộc theo diện tích và quỹ tự nguyện. Khoảng ngày dùng để mô tả hiệu lực |
| `invoices` | `household_id`, `fee_category_id`, `billing_month`, `area`, `unit_price`, `amount`, `previous_debt`, `paid_amount`, `due_date`, `status` | Duy nhất hộ–loại phí–kỳ, lưu ảnh chụp diện tích và đơn giá, dư kỳ = số phải thu − đã nộp |
| `payments` | `receipt_code`, `household_id`, `invoice_id`, `fee_category_id`, `amount`, `method`, `reference_code`, `paid_at`, `collector_id`, `status` | Mã biên lai duy nhất. `invoice_id` có thể rỗng với đóng góp tự nguyện. Mã tham chiếu có chỉ mục và được kiểm tra tại Service |
| `debt_closings` | `billing_month`, `total_receivable`, `total_collected`, `total_remaining`, `closed_by`, `closed_at` | Mỗi kỳ một bản ghi. Các tổng là ảnh chụp ở thời điểm chốt |
| `notifications` | `title`, `content`, `type`, `target_group`, `related_entity_id`, `publisher_id`, `effective_from`, `effective_to`, `status`, `created_at` | Chọn tập người nhận, trạng thái công bố và khoảng hiệu lực |
| `audit_logs` | `user_id`, `action`, `target`, `result`, `is_alert`, `created_at` | Audit thao tác. Xác nhận cảnh báo tạo thêm dòng nhật ký |
| `backups` | `file_name`, `type`, `status`, `created_by`, `created_at` | Lưu siêu dữ liệu bản sao. Bản DB và tệp checksum nằm ngoài bảng |
| `revoked_sessions` | `jti` TEXT, `revoked_at` TEXT | Khóa phiên đã thu hồi và thời điểm thu hồi |

Các bảng tách dữ liệu căn/hộ/nhân khẩu, danh mục, hóa đơn và giao dịch. Việc lưu diện tích, đơn giá và nợ tham chiếu trên hóa đơn là chủ đích để giữ ngữ cảnh lúc phát hành. Bộ chỉ mục phục vụ mã căn, mã hộ, định danh, kỳ/trạng thái hóa đơn, mã tham chiếu thanh toán, thông báo và audit. Khi sao lưu, tệp SQLite và bản đính kèm thuộc các nơi lưu khác nhau. Quy trình phục hồi đầy đủ cần kiểm chứng cả tệp liên quan. [Cấu hình thư mục](../../bluemoon-web/app/core/config.py) · [Backup/restore](../../bluemoon-web/app/services/system_service.py)

### 3.2 Thiết kế lớp và xử lý nghiệp vụ

#### 3.2.1 Lớp và đối tượng kỹ thuật

Các thực thể nghiệp vụ được biểu diễn bằng bản ghi và từ điển Python. Service và DAO là các module hàm. Biểu đồ lớp thể hiện những lớp Python hiện có ở biên kết nối và xử lý lỗi.

![H?nh 03.5. Biểu đồ lớp kỹ thuật](figures/03-lop.svg)

*H?nh 03.5. Biểu đồ lớp kỹ thuật*

<details>
<summary>M? Mermaid</summary>

```mermaid
classDiagram
    class MySQLConnectionAdapter {
      -Any _conn
      +bool in_transaction
      +execute(sql, params)
      +begin()
      +commit()
      +rollback()
      +close()
    }
    class _MySQLCursorWrapper {
      -Any _cur
      +int lastrowid
      +fetchone()
      +fetchall()
    }
    class AppError {
      +int status_code
      +str message
      +str field
    }
    class ValidationError
    class AuthError
    class ForbiddenError
    class NotFoundError
    class ConflictError
    MySQLConnectionAdapter ..> _MySQLCursorWrapper : tạo
    AppError <|-- ValidationError
    AppError <|-- AuthError
    AppError <|-- ForbiddenError
    AppError <|-- NotFoundError
    AppError <|-- ConflictError
```

</details>

| Thành phần | Thuộc tính hoặc dữ liệu vào | Phương thức/hàm | Trách nhiệm |
| --- | --- | --- | --- |
| `MySQLConnectionAdapter` | Driver connection, `in_transaction` | `execute`, `begin`, `commit`, `rollback`, `close` | Đổi placeholder, trả cursor tương thích mức cơ bản, theo dõi giao dịch |
| `_MySQLCursorWrapper` | Driver cursor | `lastrowid`, `fetchone`, `fetchall` | Cung cấp ID vừa ghi và bản ghi |
| `AppError` và lớp con | `message`, `status_code`, `code`, `field`, `details` | Khởi tạo và được handler chuyển thành JSON | Phân biệt lỗi dữ liệu, xác thực, quyền, tìm kiếm, xung đột |
| `database` | Đường dẫn hoặc cấu hình MySQL | `get_connection`, `db_session`, `transaction`, `init_db` | Tách đời sống kết nối và ranh giới commit/rollback |
| `billing_service` | Người dùng, kỳ, danh mục, hóa đơn và số tiền | `preview_monthly_billing`, `issue_monthly_billing`, `record_payment`, `reconcile_bank_transfer`, `close_debt_period` | Giữ quy tắc tài chính nhất quán qua API |
| `ticket_service` | Phiếu, bản gốc, bản hiện tại, đề xuất, quyết định | `create_ticket`, `get_ticket_detail`, `process_ticket` | Kiểm soát hai bước gửi và duyệt |

#### 3.2.2 Biểu đồ trình tự

**Đăng nhập và phục hồi phiên – UC002**

![H?nh 03.6. Trình tự đăng nhập và kiểm tra phiên](figures/03-trinh-tu-phien.svg)

*H?nh 03.6. Trình tự đăng nhập và kiểm tra phiên*

<details>
<summary>M? Mermaid</summary>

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

**Tạo khoản phải thu và ghi nhận thu – UC011, UC014**

![H?nh 03.7. Trình tự lập kỳ và ghi nhận thu](figures/03-trinh-tu-thu-phi.svg)

*H?nh 03.7. Trình tự lập kỳ và ghi nhận thu*

<details>
<summary>M? Mermaid</summary>

```mermaid
sequenceDiagram
    actor T as Thủ quỹ
    participant UI as Quản lý Thu phí
    participant API as Billing routes
    participant S as Billing service
    participant DB as DAO và SQLite
    T->>UI: Chọn kỳ và loại phí
    UI->>API: POST /api/billing/preview
    API->>S: preview_monthly_billing
    S->>DB: Đọc danh mục, hộ, diện tích và hóa đơn cũ
    S-->>API: Bảng phí xem trước
    API-->>UI: 200 và bảng phí xem trước
    T->>UI: Xác nhận phát hành
    UI->>API: POST /api/billing/issue
    API->>S: issue_monthly_billing
    S->>DB: Ghi hóa đơn, thông báo và audit trong giao dịch
    API-->>UI: 201 và số hóa đơn
    T->>UI: Chọn hộ, hóa đơn và số tiền đã nhận
    UI->>API: POST /api/payments/record
    API->>S: record_payment
    S->>DB: Đọc dư nợ và ghi giao dịch
    alt Xử lý thành công
        S->>DB: Cập nhật số đã thu, ghi log và commit
        API-->>UI: 201 và thông tin biên lai
    else Dữ liệu hoặc lỗi lưu
        S->>DB: Rollback giao dịch
        API-->>UI: Thông báo lỗi
    end
```

</details>

**Duyệt cập nhật hồ sơ – UC008, UC009**

![H?nh 03.8. Trình tự duyệt đề xuất](figures/03-trinh-tu-ticket.svg)

*H?nh 03.8. Trình tự duyệt đề xuất*

<details>
<summary>M? Mermaid</summary>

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

Địa chỉ demo mặc định là `http://127.0.0.1:8000`. Tiền tố nghiệp vụ `/api`. Các thao tác ghi nhận dữ liệu dùng JSON. Các danh sách phân trang có `page` và `page_size`, tối đa 200 bản ghi/trang. Tệp được trả với kiểu nội dung phù hợp.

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
| POST `/api/payments/record` | `household_id`, `fee_category_id`, `invoice_id` cho hóa đơn, `amount`, `method`, `reference_code` khi chuyển khoản | 201, `payment` có mã biên lai và trạng thái | 400 số tiền hoặc thông tin khoản thu sai, 409 trùng tham chiếu |
| POST `/api/payments/{id}/reconcile` | `approve`, `note` | 200, giao dịch đã xử lý | 409 trạng thái không còn chờ |
| GET `/api/reports/financial` | `billing_month` hoặc `from_month` / `to_month` | 200, tổng phải thu, đã thu, còn nợ và thu quỹ | 400 bộ lọc không hợp lệ, 403 thiếu quyền |
| GET `/api/reports/export` | `kind`, bộ lọc tương ứng với kỳ tài chính hoặc báo cáo hành chính | 200, CSV UTF-8 BOM và tên tệp tải xuống | 400 bộ lọc sai, 403 thiếu quyền |

Phản hồi lỗi nghiệp vụ dùng `error`, `code`, và trường `field` hoặc `details` khi có. Các mã chính gồm 400 kiểm tra đầu vào, 401 xác thực, 403 phân quyền, 404 tài nguyên, 409 xung đột, 500 lỗi hệ thống/lưu trữ. Tên tham số và kiểu kết quả được đối chiếu với route. [Auth routes](../../bluemoon-web/app/api/auth_routes.py) · [Billing routes](../../bluemoon-web/app/api/billing_routes.py) · [Report routes](../../bluemoon-web/app/api/report_routes.py) · [Xử lý lỗi](../../bluemoon-web/app/api/helpers.py)

### 3.4 Thiết kế giao diện người dùng

#### 3.4.1 Điều hướng và hiện trạng

![H?nh 03.9. Điều hướng các màn hình](figures/03-dieu-huong.svg)

*H?nh 03.9. Điều hướng các màn hình*

<details>
<summary>M? Mermaid</summary>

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

Giao diện dùng bảng màu xanh cho điều hướng, xanh lá cho thành công, đỏ cho lỗi và cam cho cảnh báo. Giao diện có quy tắc responsive dưới 960 px và stylesheet riêng khi in. Màn hình làm việc cho BQT/thủ quỹ ưu tiên bảng dễ đọc, nút thao tác gần dữ liệu và thông báo lỗi cạnh trường. Quyền hiển thị menu hỗ trợ điều hướng. Quyền API là căn cứ thực thi. [Cấu trúc màn hình](../../bluemoon-web/app/static/index.html) · [Menu và điều hướng](../../bluemoon-web/app/static/js/app.js) · [Stylesheet](../../bluemoon-web/app/static/css/styles.css)

#### 3.4.2 Mockup và đặc tả item màn hình Thu phí nhanh

![H?nh 03.10. Mockup chức năng Thu phí nhanh](figures/03-mockup-thu-phi.svg)

*H?nh 03.10. Mockup chức năng Thu phí nhanh*

<details>
<summary>M? Mermaid</summary>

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

## 4. Đối chiếu hiện thực và phạm vi phát triển

| Hạng mục | Hiện trạng tại commit | Điều kiện hoàn thiện |
| --- | --- | --- |
| SQLite/MySQL | SQLite là backend đã chạy demo. MySQL có schema và TLS cấu hình được. Seed còn gọi `executemany` ngoài giao diện adapter, một số truy vấn đọc kết quả theo chỉ số, và backup/restore dùng SQLite | Chốt nền tảng, hoàn thiện adapter, cú pháp từng backend, kiểm tra TLS, cài và chạy lại các luồng với MySQL thật |
| Kiểm tra quyền và dữ liệu | Có các kiểm tra phía máy chủ, phiên ký, PBKDF2-SHA256, thu hồi phiên và cơ chế mã hóa các trường được chọn | Đánh giá theo môi trường chính thức, dữ liệu cũ và phạm vi bảo vệ thực tế |
| Lập kỳ và ghi nhận tiền | Có giao dịch, khóa duy nhất hóa đơn, snapshot đơn giá và biên lai. Điều kiện chọn danh mục còn dựa vào trạng thái, cần áp dụng ngày hiệu lực. Luồng thu bắt buộc cần kiểm tra hai ID loại phí và hóa đơn cùng khớp | Rà BR-04–06, bổ sung hồi quy theo kỳ, loại khoản thu và dữ liệu đối soát |
| Báo cáo tháng | Có truy vấn theo tháng/khoảng và chức năng xuất. Đường truy vấn theo một tháng hiện cộng cả quỹ ngoài tháng | Thống nhất bộ lọc và đối chiếu báo cáo/CSV từ dữ liệu chuẩn nhiều tháng |
| V2 | Schema và API hiện tại phục vụ phí theo diện tích và quỹ. Phương tiện và thu hộ nằm ở backlog | Xác nhận đơn giá xe, hiệu lực đăng ký và số tiền theo thông báo nhà cung cấp trước thiết kế chi tiết |

Mức kiểm chứng theo môi trường và các ca liên quan được ghi trong [Báo cáo kiểm thử](05-kiem-thu.md). Nguồn hiện thực cho các điểm đối chiếu gồm [DB adapter](../../bluemoon-web/app/db/database.py), [seed](../../bluemoon-web/app/db/seed.py), [thu phí](../../bluemoon-web/app/services/billing_service.py) và [báo cáo](../../bluemoon-web/app/services/report_service.py).
