# Hệ thống Quản lý và Thu phí Chung cư BlueMoon (`BlueMoon_AMS v1.0`)

**Mã dự án:** `CNPM-BLUEMOON-2026` | **Học phần:** Nhập môn Công nghệ Phần mềm – SoICT / HUST  
**Kho lưu trữ:** [github.com/kastnew/BLueMoon_AMS](https://github.com/kastnew/BLueMoon_AMS)

---

## 1. Giới thiệu chung

**BlueMoon AMS v1.0** là ứng dụng Desktop Java (Swing) kết nối cơ sở dữ liệu MySQL Server tập trung, được xây dựng theo đúng **20 Use Case (`UC001`–`UC020`)** và **thiết kế cơ sở dữ liệu 14 bảng (Bản 1)** trong tài liệu Đặc tả yêu cầu phần mềm (SRS).

### Các tác nhân sử dụng
1. **Khách:** Gửi yêu cầu đăng ký tài khoản (`UC001`) và đăng nhập (`UC002`).
2. **Ban Quản trị (`ADMIN_BQT`):** Phê duyệt tài khoản & phân quyền RBAC (`UC001`, `UC004`), quản lý căn hộ/hộ gia đình/nhân khẩu/tạm trú-tạm vắng & nhập CSV (`UC005`, `UC007`), xử lý ticket (`UC009`), quản lý danh mục khoản thu & lập kỳ/chốt sổ/thống kê (`UC010`–`UC011`, `UC015`–`UC016`), phát hành thông báo/nội quy (`UC017`), tra cứu nhật ký cảnh báo & sao lưu/phục hồi (`UC019`–`UC020`).
3. **Thủ quỹ / Kế toán (`THU_QUY`):** Tra cứu thông tin hộ phục vụ thu phí (ẩn CCCD - `UC006`), lập kỳ tính phí (`UC011`), tra cứu công nợ (`UC012`), thu tiền mặt/đối soát chuyển khoản/ghi nhận đóng góp tự nguyện (`UC014`), chốt sổ công nợ & nhắc nợ (`UC015`), xem/xuất báo cáo tài chính (`UC016`).
4. **Cư dân / Chủ hộ (`CU_DAN`):** Quản lý hồ sơ cá nhân & đổi mật khẩu (`UC003`), tra cứu hộ gia đình của mình (`UC006`), gửi yêu cầu/phản ánh (`UC008`), tra cứu phí & công nợ (`UC012`), gửi giao dịch chuyển khoản (`UC013`), xem thông báo/nội quy (`UC018`).

---

## 2. Danh sách 20 Use Case đã cài đặt

| Nhóm chức năng | Use Case | Cài đặt chính |
|---|---|---|
| **Tài khoản & Phân quyền** | `UC001`–`UC004` | `AuthService`, `UserDAO`, `LoginFrame`, `AccountPanel`, `MainDashboardFrame` |
| **Hộ gia đình, Nhân khẩu & Import** | `UC005`–`UC007` | `HouseholdService`, `HouseholdDAO`, `HouseholdPanel` |
| **Yêu cầu / Phản ánh (Ticket)** | `UC008`–`UC009` | `TicketService`, `TicketDAO`, `TicketPanel` |
| **Thu phí, Chuyển khoản & Chốt sổ** | `UC010`–`UC015` | `BillingService`, `FeeDAO`, `BillingPanel` |
| **Thống kê & Xuất báo cáo** | `UC016` | `ReportService`, `ReportPanel` |
| **Thông báo & Nội quy** | `UC017`–`UC018` | `NotificationService`, `NotificationDAO`, `NotificationPanel` |
| **Nhật ký, Cảnh báo & Sao lưu** | `UC019`–`UC020` | `SystemService`, `SystemDAO`, `SystemPanel` |

> **Định hướng mở rộng (`v2.0` – Ngoài phạm vi v1.0):** `database/bluemoon_schema_v2_extension.sql` chứa lược đồ mở rộng cho phương tiện gửi xe (`vehicles`), khách ra vào (`visitors`), sự cố an ninh (`incidents`) và hóa đơn dịch vụ điện/nước/internet (`utility_bills`).

---

## 3. Thiết kế Cơ sở dữ liệu (14 Bảng – Bản 1)

Xem chi tiết tại [`database/bluemoon_schema.sql`](database/bluemoon_schema.sql) và [`database/README.md`](database/README.md):
`apartments`, `households`, `residents`, `users`, `residence_records`, `import_histories`, `tickets`, `fee_categories`, `invoices`, `payments`, `debt_closings`, `notifications`, `audit_logs`, `backups`.

---

## 4. Hướng dẫn Cài đặt, Kiểm thử & Chạy ứng dụng

1. **Khởi tạo Cơ sở dữ liệu MySQL 8.x:**
   ```sql
   SOURCE database/bluemoon_schema.sql;
   SOURCE database/bluemoon_seed.sql;
   ```
   *(Tài khoản mẫu sau khi chạy `bluemoon_seed.sql`: `admin_bqt`, `thuquy`, `cudan1201` — mật khẩu mặc định: `BlueMoon@2026`)*

2. **Cấu hình kết nối (tùy chọn qua biến môi trường hoặc màn hình Cấu hình CSDL):**
   - `BLUEMOON_DB_URL`, `BLUEMOON_DB_USER`, `BLUEMOON_DB_PASSWORD`

3. **Biên dịch, chạy JUnit 5 Test & chạy ứng dụng Desktop (Java 17+):**
   ```bash
   mvn clean test
   mvn exec:java -Dexec.mainClass="com.bluemoon.Main"
   ```

---

## 5. Phiên bản Web Application (`bluemoon-web/`)

Bên cạnh ứng dụng Desktop Java Swing, dự án cung cấp đầy đủ **ứng dụng Web hiện đại (`bluemoon-web/`)** triển khai trọn vẹn **20 Use Case (`UC001`–`UC020`)** và **14 bảng CSDL** (SQLite tự khởi tạo + dữ liệu mẫu sẵn sàng chạy trên mọi máy chỉ với Python 3.10+, không cần cài MySQL/Node.js).

- **Chạy nhanh 1 bước:**
  - Windows: mở thư mục `bluemoon-web` và chạy `start_windows.bat`
  - macOS / Linux: chạy `bash bluemoon-web/start_unix.sh`
- **Truy cập:** `http://127.0.0.1:8000` (Tài khoản mẫu: `admin_bqt`, `thuquy`, `cudan1201`, `cudan1202` — mật khẩu `BlueMoon@2026`).
- **Tài liệu cài đặt, cấu trúc thư mục và kiểm thử chi tiết:** Xem [`bluemoon-web/README.md`](bluemoon-web/README.md).
