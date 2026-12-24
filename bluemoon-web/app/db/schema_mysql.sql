-- ============================================================================
-- HỆ THỐNG QUẢN LÝ VÀ THU PHÍ CHUNG CƯ BLUEMOON (BLUEMOON AMS v1.0)
-- Lược đồ MySQL 8.x gồm 16 bảng ứng dụng, 19 khóa ngoại (UC001 - UC020)
-- Bắt buộc dùng DECIMAL cho tiền tệ và diện tích (NFR-03), hỗ trợ TLS (NFR-005)
-- Chạy lược đồ trong cơ sở dữ liệu BlueMoon đã được tạo và chọn khi kết nối.
-- ============================================================================

-- 1. Căn hộ (UC005, UC006)
CREATE TABLE IF NOT EXISTS apartments (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    apartment_number VARCHAR(20) NOT NULL UNIQUE,
    floor INT NOT NULL CHECK (floor >= 1 AND floor <= 30),
    area DECIMAL(10, 2) NOT NULL CHECK (area > 0),
    status VARCHAR(20) NOT NULL DEFAULT 'VACANT',
    INDEX idx_apt_number (apartment_number)
) ENGINE=InnoDB;

-- 2. Hộ gia đình (UC005, UC006)
CREATE TABLE IF NOT EXISTS households (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    household_code VARCHAR(30) NOT NULL UNIQUE,
    apartment_id BIGINT NOT NULL,
    head_resident_id BIGINT NULL,
    phone VARCHAR(255) NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE',
    INDEX idx_hh_code (household_code),
    CONSTRAINT fk_hh_apt FOREIGN KEY (apartment_id) REFERENCES apartments(id)
) ENGINE=InnoDB;

-- 3. Nhân khẩu (UC005, UC006)
CREATE TABLE IF NOT EXISTS residents (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    date_of_birth DATE NULL,
    gender VARCHAR(20) NULL,
    id_number VARCHAR(255) NULL,
    id_number_hash VARCHAR(64) UNIQUE NULL,
    relationship VARCHAR(60) NULL,
    household_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'THUONG_TRU',
    INDEX idx_res_id_hash (id_number_hash),
    INDEX idx_res_dob (date_of_birth),
    CONSTRAINT fk_res_hh FOREIGN KEY (household_id) REFERENCES households(id)
) ENGINE=InnoDB;

-- 4. Tài khoản (UC001 - UC004)
CREATE TABLE IF NOT EXISTS users (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(60) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(255) NULL,
    phone VARCHAR(255) NULL,
    role VARCHAR(20) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    household_id BIGINT NULL,
    failed_login_attempts INT NOT NULL DEFAULT 0,
    token_version INT NOT NULL DEFAULT 1,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_user_hh FOREIGN KEY (household_id) REFERENCES households(id)
) ENGINE=InnoDB;

-- 5. Hồ sơ cư trú / Biến động nhân khẩu (UC005, UC006, UC009)
CREATE TABLE IF NOT EXISTS residence_records (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    resident_id BIGINT NOT NULL,
    type VARCHAR(20) NOT NULL,
    from_date DATE NOT NULL,
    to_date DATE NULL,
    address VARCHAR(255) NULL,
    reason VARCHAR(255) NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE',
    CONSTRAINT fk_rr_res FOREIGN KEY (resident_id) REFERENCES residents(id)
) ENGINE=InnoDB;

-- 6. Lịch sử nhập liệu (UC007)
CREATE TABLE IF NOT EXISTS import_histories (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    data_type VARCHAR(20) NOT NULL,
    file_name VARCHAR(255) NOT NULL,
    valid_rows INT NOT NULL,
    error_rows INT NOT NULL,
    imported_by BIGINT NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_imp_user FOREIGN KEY (imported_by) REFERENCES users(id)
) ENGINE=InnoDB;

-- 7. Yêu cầu phản ánh / Ticket (UC008, UC009)
CREATE TABLE IF NOT EXISTS tickets (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    type VARCHAR(30) NOT NULL,
    title VARCHAR(200) NOT NULL,
    content TEXT NOT NULL,
    household_id BIGINT NOT NULL,
    author_id BIGINT NOT NULL,
    proposed_data LONGTEXT NULL,
    attachment_name VARCHAR(255) NULL,
    attachment_path VARCHAR(255) NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    response TEXT NULL,
    handler_id BIGINT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    responded_at DATETIME NULL,
    CONSTRAINT fk_tk_hh FOREIGN KEY (household_id) REFERENCES households(id),
    CONSTRAINT fk_tk_author FOREIGN KEY (author_id) REFERENCES users(id),
    CONSTRAINT fk_tk_handler FOREIGN KEY (handler_id) REFERENCES users(id)
) ENGINE=InnoDB;

-- 8. Danh mục khoản thu (UC010)
CREATE TABLE IF NOT EXISTS fee_categories (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(150) NOT NULL,
    type VARCHAR(30) NOT NULL,
    unit_price DECIMAL(15, 2) NOT NULL DEFAULT 0.00,
    start_date DATE NOT NULL,
    end_date DATE NULL,
    due_day INT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE'
) ENGINE=InnoDB;

-- 9. Lịch sử đơn giá phí bắt buộc (UC010)
CREATE TABLE IF NOT EXISTS fee_category_prices (
    fee_category_id BIGINT NOT NULL,
    unit_price DECIMAL(15, 2) NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NULL,
    PRIMARY KEY (fee_category_id, start_date),
    CONSTRAINT fk_fcp_fc FOREIGN KEY (fee_category_id) REFERENCES fee_categories(id),
    CHECK (end_date IS NULL OR start_date <= end_date)
) ENGINE=InnoDB;

-- 10. Khoản phải thu / Hóa đơn (UC011, UC012)
CREATE TABLE IF NOT EXISTS invoices (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    household_id BIGINT NOT NULL,
    fee_category_id BIGINT NOT NULL,
    billing_month CHAR(7) NOT NULL,
    area DECIMAL(10, 2) NOT NULL,
    unit_price DECIMAL(15, 2) NOT NULL DEFAULT 0.00,
    amount DECIMAL(15, 2) NOT NULL,
    previous_debt DECIMAL(15, 2) NOT NULL DEFAULT 0.00,
    paid_amount DECIMAL(15, 2) NOT NULL DEFAULT 0.00,
    due_date DATE NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'UNPAID',
    UNIQUE KEY uq_inv_hh_fee_month (household_id, fee_category_id, billing_month),
    INDEX idx_inv_month_status (billing_month, status),
    CONSTRAINT fk_inv_hh FOREIGN KEY (household_id) REFERENCES households(id),
    CONSTRAINT fk_inv_fc FOREIGN KEY (fee_category_id) REFERENCES fee_categories(id)
) ENGINE=InnoDB;

-- 11. Thanh toán / Biên lai (UC013, UC014)
CREATE TABLE IF NOT EXISTS payments (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    receipt_code VARCHAR(40) NOT NULL UNIQUE,
    household_id BIGINT NOT NULL,
    invoice_id BIGINT NULL,
    fee_category_id BIGINT NOT NULL,
    amount DECIMAL(15, 2) NOT NULL,
    method VARCHAR(20) NOT NULL,
    reference_code VARCHAR(100) NULL,
    paid_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    collector_id BIGINT NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'CONFIRMED',
    INDEX idx_pay_ref (reference_code),
    CONSTRAINT fk_pay_hh FOREIGN KEY (household_id) REFERENCES households(id),
    CONSTRAINT fk_pay_inv FOREIGN KEY (invoice_id) REFERENCES invoices(id),
    CONSTRAINT fk_pay_fc FOREIGN KEY (fee_category_id) REFERENCES fee_categories(id),
    CONSTRAINT fk_pay_col FOREIGN KEY (collector_id) REFERENCES users(id)
) ENGINE=InnoDB;

-- 12. Chốt sổ công nợ (UC015)
CREATE TABLE IF NOT EXISTS debt_closings (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    billing_month CHAR(7) NOT NULL UNIQUE,
    total_receivable DECIMAL(15, 2) NOT NULL,
    total_collected DECIMAL(15, 2) NOT NULL,
    total_remaining DECIMAL(15, 2) NOT NULL,
    closed_by BIGINT NOT NULL,
    closed_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_dc_user FOREIGN KEY (closed_by) REFERENCES users(id)
) ENGINE=InnoDB;

-- 13. Thông báo & Nội quy (UC017, UC018)
CREATE TABLE IF NOT EXISTS notifications (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    content TEXT NOT NULL,
    type VARCHAR(30) NOT NULL,
    target_group VARCHAR(40) NOT NULL,
    related_entity_id BIGINT NULL,
    publisher_id BIGINT NULL,
    effective_from DATE NULL,
    effective_to DATE NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'PUBLISHED',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_noti_target (target_group, status),
    CONSTRAINT fk_noti_pub FOREIGN KEY (publisher_id) REFERENCES users(id)
) ENGINE=InnoDB;

-- 14. Nhật ký hoạt động & Cảnh báo (UC019)
CREATE TABLE IF NOT EXISTS audit_logs (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NULL,
    action VARCHAR(50) NOT NULL,
    target VARCHAR(120) NOT NULL,
    result VARCHAR(255) NOT NULL,
    is_alert TINYINT(1) NOT NULL DEFAULT 0,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_audit_time_alert (created_at, is_alert),
    CONSTRAINT fk_audit_user FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE=InnoDB;

-- 15. Sao lưu dữ liệu (UC020)
CREATE TABLE IF NOT EXISTS backups (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    file_name VARCHAR(255) NOT NULL,
    type VARCHAR(20) NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_by BIGINT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_bk_user FOREIGN KEY (created_by) REFERENCES users(id)
) ENGINE=InnoDB;

-- 16. Danh sách phiên đã thu hồi phía máy chủ (UC002, NFR-02)
CREATE TABLE IF NOT EXISTS revoked_sessions (
    jti VARCHAR(64) PRIMARY KEY,
    revoked_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;
