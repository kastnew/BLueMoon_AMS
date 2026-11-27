# Thư mục Cơ sở dữ liệu MySQL (`database/`)

## 1. Mục đích
Lưu trữ kịch bản khởi tạo cấu trúc Cơ sở dữ liệu (Schema), dữ liệu mẫu và kịch bản mở rộng v2.0 cho hệ thống **BlueMoon AMS v1.0** khớp với thiết kế 14 bảng (Bản 1 theo 20 Use Case) trong tài liệu SRS.

## 2. Danh sách tệp
- `bluemoon_schema.sql`: Tạo CSDL `bluemoon_ams` và **14 bảng chuẩn v1.0** (`apartments`, `households`, `residents`, `users`, `residence_records`, `import_histories`, `tickets`, `fee_categories`, `invoices`, `payments`, `debt_closings`, `notifications`, `audit_logs`, `backups`) cùng các chỉ mục tối ưu hiệu năng.
- `bluemoon_seed.sql`: Nạp dữ liệu mẫu ban đầu (căn hộ, hộ gia đình, nhân khẩu, tài khoản BQT/Thủ quỹ/Cư dân, phí dịch vụ, phí quản lý, quỹ vì người nghèo, quỹ biển đảo).
- `bluemoon_schema_v2_extension.sql`: Bổ sung 4 bảng phạm vi mở rộng v2.0 (`vehicles`, `visitors`, `incidents`, `utility_bills`).

## 3. Các nguyên tắc thiết kế bắt buộc
1. **Chính xác tuyệt đối về tiền tệ (`NFR-03`):** Toàn bộ cột lưu số tiền và diện tích sử dụng `DECIMAL(15,2)` / `DECIMAL(10,2)`, tuyệt đối không dùng `FLOAT` hoặc `DOUBLE`.
2. **Bảo mật thông tin (`NFR-02`, Nghị định 13/2023/NĐ-CP):**
   - Mật khẩu lưu dạng băm `BCrypt` (`password_hash`).
   - Tự động khóa sau 5 lần đăng nhập sai (`failed_login_attempts`, `status = 'LOCKED'`).
   - Ngừng hiệu lực mềm (`status = 'INACTIVE' / 'DISABLED'`) đối với bản ghi đã phát sinh lịch sử.
3. **Truy vết & Kiểm toán (`UC019`):** Mọi thao tác quan trọng và cảnh báo truy cập bất thường được ghi vào `audit_logs` (chỉ thêm mới, không sửa/xóa từ giao diện).
4. **Hiệu năng (`NFR-01`):** Đánh `INDEX` trên các cột tra cứu chính để đáp ứng thời gian phản hồi ≤ 2 giây với 500–1.000 hộ dân.
5. **Sao lưu & Phục hồi (`UC020`):** Ghi nhận siêu dữ liệu bản sao lưu tại `backups` và hỗ trợ sao lưu/phục hồi SQL có kiểm tra tính toàn vẹn.
