-- ============================================================================
-- DỮ LIỆU MẪU KHỞI TẠO HỆ THỐNG BLUEMOON AMS v1.0
-- Chạy sau database/bluemoon_schema.sql để thử nghiệm nhanh ứng dụng
-- Mật khẩu mặc định của các tài khoản mẫu: BlueMoon@2026
-- ============================================================================

USE bluemoon_ams;

INSERT INTO apartments (apartment_number, floor, area, status) VALUES
('1201', 12, 85.50, 'OCCUPIED'),
('1202', 12, 72.00, 'OCCUPIED'),
('1505', 15, 110.00, 'VACANT');

INSERT INTO households (household_code, apartment_id, head_resident_id, phone, status) VALUES
('H1201', 1, NULL, '0912345678', 'ACTIVE'),
('H1202', 2, NULL, '0987654321', 'ACTIVE');

INSERT INTO residents (full_name, date_of_birth, gender, id_number, relationship, household_id, status) VALUES
('Nguyễn Văn An', '1985-04-12', 'Nam', '001085000001', 'Chủ hộ', 1, 'THUONG_TRU'),
('Trần Thị Bình', '1988-09-20', 'Nữ', '001188000002', 'Vợ', 1, 'THUONG_TRU'),
('Nguyễn Minh Khang', '2007-06-15', 'Nam', '001207000003', 'Con', 1, 'THUONG_TRU'),
('Lê Hoàng Nam', '1990-01-18', 'Nam', '001090000004', 'Chủ hộ', 2, 'THUONG_TRU');

UPDATE households SET head_resident_id = 1 WHERE id = 1;
UPDATE households SET head_resident_id = 4 WHERE id = 2;

-- Hash BCrypt cho 'BlueMoon@2026'
INSERT INTO users (username, password_hash, full_name, email, phone, role, status, household_id) VALUES
('admin_bqt', '$2a$12$R9h/cIPz0gi.URNNX3kh2OPST9/PgBkqquzi.Ss7KIUgO2t0jWMUW', 'Trưởng Ban Quản Trị', 'bqt@bluemoon.vn', '0901000001', 'ADMIN_BQT', 'ACTIVE', NULL),
('thuquy', '$2a$12$R9h/cIPz0gi.URNNX3kh2OPST9/PgBkqquzi.Ss7KIUgO2t0jWMUW', 'Kế toán Thu Quỹ', 'thuquy@bluemoon.vn', '0901000002', 'THU_QUY', 'ACTIVE', NULL),
('cudan1201', '$2a$12$R9h/cIPz0gi.URNNX3kh2OPST9/PgBkqquzi.Ss7KIUgO2t0jWMUW', 'Nguyễn Văn An', 'an.nv@bluemoon.vn', '0912345678', 'CU_DAN', 'ACTIVE', 1);

-- Khoản thu mặc định theo đề bài (Phí dịch vụ 2.500-16.500 đ/m2, Phí quản lý >= 7.000 đ/m2, Quỹ tự nguyện)
INSERT INTO fee_categories (name, type, unit_price, start_date, end_date, due_day, status) VALUES
('Phí dịch vụ chung cư', 'BAT_BUOC_DIEN_TICH', 6000.00, '2026-01-01', NULL, 25, 'ACTIVE'),
('Phí quản lý chung cư', 'BAT_BUOC_DIEN_TICH', 7000.00, '2026-01-01', NULL, 25, 'ACTIVE'),
('Quỹ vì người nghèo', 'TU_NGUYEN', 0.00, '2026-11-01', '2026-12-31', NULL, 'ACTIVE'),
('Quỹ biển đảo Việt Nam', 'TU_NGUYEN', 0.00, '2026-11-01', '2026-12-31', NULL, 'ACTIVE');
