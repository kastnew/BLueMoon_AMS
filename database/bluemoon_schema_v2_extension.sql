-- ============================================================================
-- MỞ RỘNG CƠ SỞ DỮ LIỆU CHUNG CƯ BLUEMOON – BẢN 2 (ROADMAP v2.0)
-- Bổ sung ngoài phạm vi v1.0: Phương tiện, Khách ra vào, Sự cố, Hóa đơn dịch vụ
-- ============================================================================

USE bluemoon_ams;

-- 15. Bảng Phương tiện (Phí gửi xe: xe máy 70.000đ/tháng, ô tô 1.200.000đ/tháng)
CREATE TABLE IF NOT EXISTS vehicles (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    household_id BIGINT NOT NULL,
    type VARCHAR(30) NOT NULL, -- XE_MAY, O_TO
    license_plate VARCHAR(30) NOT NULL UNIQUE,
    color VARCHAR(30),
    monthly_fee DECIMAL(15, 2) NOT NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'ACTIVE',
    FOREIGN KEY (household_id) REFERENCES households(id)
);

-- 16. Bảng Khách ra vào sảnh (RAW-018)
CREATE TABLE IF NOT EXISTS visitors (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    id_number VARCHAR(20),
    purpose VARCHAR(200),
    apartment_id BIGINT NOT NULL,
    guard_id BIGINT NOT NULL,
    check_in_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    check_out_at TIMESTAMP NULL,
    FOREIGN KEY (apartment_id) REFERENCES apartments(id),
    FOREIGN KEY (guard_id) REFERENCES users(id)
);

-- 17. Bảng Sự cố an ninh (RAW-019)
CREATE TABLE IF NOT EXISTS incidents (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    description TEXT NOT NULL,
    severity VARCHAR(30) NOT NULL,
    visitor_id BIGINT NULL,
    apartment_id BIGINT NULL,
    reported_by BIGINT NOT NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'OPEN',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (visitor_id) REFERENCES visitors(id),
    FOREIGN KEY (apartment_id) REFERENCES apartments(id),
    FOREIGN KEY (reported_by) REFERENCES users(id)
);

-- 18. Bảng Hóa đơn dịch vụ thu hộ (Điện, Nước, Internet)
CREATE TABLE IF NOT EXISTS utility_bills (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    household_id BIGINT NOT NULL,
    type VARCHAR(30) NOT NULL, -- DIEN, NUOC, INTERNET
    billing_month VARCHAR(7) NOT NULL,
    old_index DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    new_index DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    unit_price DECIMAL(15, 2) NOT NULL,
    amount DECIMAL(15, 2) NOT NULL,
    sent_by_provider BOOLEAN NOT NULL DEFAULT FALSE,
    sent_date DATE,
    FOREIGN KEY (household_id) REFERENCES households(id)
);
