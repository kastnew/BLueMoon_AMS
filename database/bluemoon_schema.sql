-- ============================================================================
-- HỆ THỐNG QUẢN LÝ VÀ THU PHÍ CHUNG CƯ BLUEMOON (BLUEMOON AMS v1.0)
-- Thiết kế cơ sở dữ liệu chung cư – Bản 1 (theo 20 UC: UC001 - UC020)
-- Hệ quản trị: MySQL 8.x | Encoding: utf8mb4
-- ============================================================================

CREATE DATABASE IF NOT EXISTS bluemoon_ams
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE bluemoon_ams;

-- 1. Bảng Căn hộ (UC005, UC006)
CREATE TABLE apartments (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    apartment_number VARCHAR(20) NOT NULL UNIQUE,
    floor INT NOT NULL,
    area DECIMAL(10, 2) NOT NULL CHECK (area > 0),
    status VARCHAR(30) NOT NULL DEFAULT 'VACANT' -- OCCUPIED, VACANT, INACTIVE
);

-- 2. Bảng Hộ gia đình (UC005, UC006)
CREATE TABLE households (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    household_code VARCHAR(30) NOT NULL UNIQUE,
    apartment_id BIGINT NOT NULL,
    head_resident_id BIGINT NULL,
    phone VARCHAR(20),
    status VARCHAR(30) NOT NULL DEFAULT 'ACTIVE', -- ACTIVE, MOVED_OUT, INACTIVE
    FOREIGN KEY (apartment_id) REFERENCES apartments(id)
);

-- 3. Bảng Nhân khẩu (UC005, UC006)
CREATE TABLE residents (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    date_of_birth DATE,
    gender VARCHAR(15),
    id_number VARCHAR(20) UNIQUE,
    relationship VARCHAR(50),
    household_id BIGINT NOT NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'THUONG_TRU', -- THUONG_TRU, TAM_TRU, TAM_VANG, CHUYEN_DI, INACTIVE
    FOREIGN KEY (household_id) REFERENCES households(id)
);

ALTER TABLE households
    ADD CONSTRAINT fk_household_head FOREIGN KEY (head_resident_id) REFERENCES residents(id);

-- 4. Bảng Tài khoản (UC001 - UC004)
CREATE TABLE users (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(100) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(150),
    phone VARCHAR(20),
    role VARCHAR(30) NOT NULL, -- ADMIN_BQT, THU_QUY, CU_DAN
    status VARCHAR(30) NOT NULL DEFAULT 'PENDING', -- PENDING, ACTIVE, LOCKED, DISABLED, REJECTED
    household_id BIGINT NULL,
    failed_login_attempts INT NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (household_id) REFERENCES households(id)
);

-- 5. Bảng Hồ sơ cư trú (UC005, UC006, UC009)
CREATE TABLE residence_records (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    resident_id BIGINT NOT NULL,
    type VARCHAR(30) NOT NULL, -- TAM_TRU, TAM_VANG, CHUYEN_DEN, CHUYEN_DI, THAY_DOI
    from_date DATE NOT NULL,
    to_date DATE NULL,
    reason VARCHAR(255),
    FOREIGN KEY (resident_id) REFERENCES residents(id)
);

-- 6. Bảng Lịch sử nhập liệu (UC007)
CREATE TABLE import_histories (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    data_type VARCHAR(30) NOT NULL, -- APARTMENT, HOUSEHOLD, RESIDENT
    file_name VARCHAR(255) NOT NULL,
    valid_rows INT NOT NULL,
    error_rows INT NOT NULL,
    imported_by BIGINT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (imported_by) REFERENCES users(id)
);

-- 7. Bảng Yêu cầu phản ánh / Ticket (UC008, UC009)
CREATE TABLE tickets (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    type VARCHAR(40) NOT NULL, -- SAI_PHI, NHAN_KHAU, HO_CAN_HO, TAM_TRU_TAM_VANG, KHAC
    title VARCHAR(200) NOT NULL,
    content TEXT NOT NULL,
    household_id BIGINT NOT NULL,
    author_id BIGINT NOT NULL,
    proposed_data TEXT,
    status VARCHAR(30) NOT NULL DEFAULT 'PENDING', -- PENDING, NEED_INFO, APPROVED, REJECTED
    response TEXT,
    handler_id BIGINT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    responded_at TIMESTAMP NULL,
    FOREIGN KEY (household_id) REFERENCES households(id),
    FOREIGN KEY (author_id) REFERENCES users(id),
    FOREIGN KEY (handler_id) REFERENCES users(id)
);

-- 8. Bảng Khoản thu (UC010)
CREATE TABLE fee_categories (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(150) NOT NULL,
    type VARCHAR(30) NOT NULL, -- BAT_BUOC_DIEN_TICH, TU_NGUYEN
    unit_price DECIMAL(15, 2) NOT NULL DEFAULT 0.00,
    start_date DATE NOT NULL,
    end_date DATE NULL,
    due_day INT NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'ACTIVE' -- ACTIVE, INACTIVE
);

-- 9. Bảng Khoản phải thu (UC011, UC012)
CREATE TABLE invoices (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    household_id BIGINT NOT NULL,
    fee_category_id BIGINT NOT NULL,
    billing_month VARCHAR(7) NOT NULL, -- YYYY-MM
    area DECIMAL(10, 2) NOT NULL,
    amount DECIMAL(15, 2) NOT NULL,
    previous_debt DECIMAL(15, 2) NOT NULL DEFAULT 0.00,
    paid_amount DECIMAL(15, 2) NOT NULL DEFAULT 0.00,
    due_date DATE NOT NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'UNPAID', -- UNPAID, PARTIAL, PAID, CLOSED
    UNIQUE (household_id, fee_category_id, billing_month),
    FOREIGN KEY (household_id) REFERENCES households(id),
    FOREIGN KEY (fee_category_id) REFERENCES fee_categories(id)
);

-- 10. Bảng Thanh toán (UC013, UC014)
CREATE TABLE payments (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    receipt_code VARCHAR(50) NOT NULL UNIQUE,
    household_id BIGINT NOT NULL,
    invoice_id BIGINT NULL,
    fee_category_id BIGINT NOT NULL,
    amount DECIMAL(15, 2) NOT NULL,
    method VARCHAR(30) NOT NULL, -- CASH, BANK_TRANSFER
    reference_code VARCHAR(100) NULL,
    paid_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    collector_id BIGINT NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'CONFIRMED', -- PENDING_RECONCILIATION, CONFIRMED, REJECTED
    FOREIGN KEY (household_id) REFERENCES households(id),
    FOREIGN KEY (invoice_id) REFERENCES invoices(id),
    FOREIGN KEY (fee_category_id) REFERENCES fee_categories(id),
    FOREIGN KEY (collector_id) REFERENCES users(id)
);

-- 11. Bảng Chốt công nợ (UC015)
CREATE TABLE debt_closings (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    billing_month VARCHAR(7) NOT NULL UNIQUE,
    total_receivable DECIMAL(15, 2) NOT NULL,
    total_collected DECIMAL(15, 2) NOT NULL,
    total_remaining DECIMAL(15, 2) NOT NULL,
    closed_by BIGINT NOT NULL,
    closed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (closed_by) REFERENCES users(id)
);

-- 12. Bảng Thông báo (UC017, UC018)
CREATE TABLE notifications (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    content TEXT NOT NULL,
    type VARCHAR(30) NOT NULL, -- THONG_BAO, NOI_QUY, PHAT_HANH_PHI, XAC_NHAN_THANH_TOAN, NHAC_NO, KET_QUA_TICKET, CANH_BAO
    target_group VARCHAR(60) NOT NULL, -- ALL, ADMIN_BQT, THU_QUY, CU_DAN, HOUSEHOLD:<id>, USER:<id>
    related_entity_id BIGINT NULL,
    publisher_id BIGINT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'PUBLISHED', -- DRAFT, PUBLISHED, REVOKED
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (publisher_id) REFERENCES users(id)
);

-- 13. Bảng Nhật ký hoạt động (UC019)
CREATE TABLE audit_logs (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NULL,
    action VARCHAR(50) NOT NULL,
    target VARCHAR(120) NOT NULL,
    result VARCHAR(255) NOT NULL,
    is_alert BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id)
);

-- 14. Bảng Sao lưu (UC020)
CREATE TABLE backups (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    file_name VARCHAR(255) NOT NULL,
    type VARCHAR(30) NOT NULL, -- AUTO, MANUAL
    status VARCHAR(30) NOT NULL, -- SUCCESS, FAILED, VERIFIED, CORRUPTED
    created_by BIGINT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (created_by) REFERENCES users(id)
);

-- Chỉ mục tối ưu truy vấn <= 2s (NFR-01)
CREATE INDEX idx_apt_number ON apartments(apartment_number);
CREATE INDEX idx_hh_code ON households(household_code);
CREATE INDEX idx_res_id_number ON residents(id_number);
CREATE INDEX idx_res_dob ON residents(date_of_birth);
CREATE INDEX idx_inv_month_status ON invoices(billing_month, status);
CREATE INDEX idx_pay_ref ON payments(reference_code);
CREATE INDEX idx_noti_target ON notifications(target_group, status);
CREATE INDEX idx_audit_time_alert ON audit_logs(created_at, is_alert);
