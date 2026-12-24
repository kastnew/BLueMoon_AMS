-- ============================================================================
-- HỆ THỐNG QUẢN LÝ VÀ THU PHÍ CHUNG CƯ BLUEMOON (BLUEMOON AMS v1.0)
-- Lược đồ SQLite gồm 16 bảng ứng dụng, 19 khóa ngoại (UC001 - UC020)
-- Tiền tệ & Diện tích lưu dạng chuỗi DECIMAL 2 chữ số thập phân (NFR-03)
-- Dữ liệu nhạy cảm (CCCD, SĐT, Email) được mã hóa ở tầng ứng dụng (NFR-005)
-- ============================================================================

PRAGMA foreign_keys = ON;

-- 1. Bảng Căn hộ (UC005, UC006)
CREATE TABLE IF NOT EXISTS apartments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    apartment_number TEXT NOT NULL UNIQUE,
    floor INTEGER NOT NULL CHECK (floor >= 1 AND floor <= 30),
    area TEXT NOT NULL, -- DECIMAL(10,2) > 0
    status TEXT NOT NULL DEFAULT 'VACANT' -- OCCUPIED, VACANT, INACTIVE
);

-- 2. Bảng Hộ gia đình (UC005, UC006)
CREATE TABLE IF NOT EXISTS households (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    household_code TEXT NOT NULL UNIQUE,
    apartment_id INTEGER NOT NULL,
    head_resident_id INTEGER NULL,
    phone TEXT NULL, -- Mã hóa khi lưu trữ (NFR-005)
    status TEXT NOT NULL DEFAULT 'ACTIVE', -- ACTIVE, MOVED_OUT, INACTIVE
    FOREIGN KEY (apartment_id) REFERENCES apartments(id)
);

-- 3. Bảng Nhân khẩu (UC005, UC006)
CREATE TABLE IF NOT EXISTS residents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL,
    date_of_birth TEXT NULL, -- YYYY-MM-DD
    gender TEXT NULL,
    id_number TEXT NULL, -- Mã hóa khi lưu trữ (NFR-005)
    id_number_hash TEXT UNIQUE NULL, -- Blind index HMAC kiểm tra trùng CCCD
    relationship TEXT NULL,
    household_id INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'THUONG_TRU', -- THUONG_TRU, TAM_TRU, TAM_VANG, CHUYEN_DI, INACTIVE
    FOREIGN KEY (household_id) REFERENCES households(id)
);

-- 4. Bảng Tài khoản (UC001 - UC004)
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    full_name TEXT NOT NULL,
    email TEXT NULL, -- Mã hóa khi lưu trữ (NFR-005)
    phone TEXT NULL, -- Mã hóa khi lưu trữ (NFR-005)
    role TEXT NOT NULL, -- ADMIN_BQT, THU_QUY, CU_DAN
    status TEXT NOT NULL DEFAULT 'PENDING', -- PENDING, ACTIVE, LOCKED, DISABLED, REJECTED
    household_id INTEGER NULL,
    failed_login_attempts INTEGER NOT NULL DEFAULT 0,
    token_version INTEGER NOT NULL DEFAULT 1, -- Tăng khi đổi mật khẩu/khóa để hủy toàn bộ phiên cũ
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (household_id) REFERENCES households(id)
);

-- 5. Bảng Hồ sơ cư trú & Biến động nhân khẩu (UC005, UC006, UC009)
CREATE TABLE IF NOT EXISTS residence_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    resident_id INTEGER NOT NULL,
    type TEXT NOT NULL, -- TAM_TRU, TAM_VANG, CHUYEN_DEN, CHUYEN_DI, THAY_DOI
    from_date TEXT NOT NULL, -- YYYY-MM-DD
    to_date TEXT NULL,
    address TEXT NULL, -- Địa chỉ tạm trú / nơi đến
    reason TEXT NULL,
    status TEXT NOT NULL DEFAULT 'ACTIVE', -- ACTIVE, EXTENDED, ENDED_EARLY
    FOREIGN KEY (resident_id) REFERENCES residents(id)
);

-- 6. Bảng Lịch sử nhập liệu (UC007)
CREATE TABLE IF NOT EXISTS import_histories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    data_type TEXT NOT NULL, -- APARTMENT, HOUSEHOLD, RESIDENT
    file_name TEXT NOT NULL,
    valid_rows INTEGER NOT NULL,
    error_rows INTEGER NOT NULL,
    imported_by INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (imported_by) REFERENCES users(id)
);

-- 7. Bảng Yêu cầu phản ánh / Ticket (UC008, UC009)
CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    type TEXT NOT NULL, -- SAI_PHI, NHAN_KHAU, HO_CAN_HO, TAM_TRU_TAM_VANG, KHAC
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    household_id INTEGER NOT NULL,
    author_id INTEGER NOT NULL,
    proposed_data TEXT NULL, -- JSON (gồm dữ liệu cũ & đề xuất mới)
    attachment_name TEXT NULL,
    attachment_path TEXT NULL,
    status TEXT NOT NULL DEFAULT 'PENDING', -- PENDING, NEED_INFO, APPROVED, REJECTED
    response TEXT NULL,
    handler_id INTEGER NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    responded_at TEXT NULL,
    FOREIGN KEY (household_id) REFERENCES households(id),
    FOREIGN KEY (author_id) REFERENCES users(id),
    FOREIGN KEY (handler_id) REFERENCES users(id)
);

-- 8. Bảng Khoản thu (UC010)
CREATE TABLE IF NOT EXISTS fee_categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    type TEXT NOT NULL, -- BAT_BUOC_DIEN_TICH, TU_NGUYEN
    unit_price TEXT NOT NULL DEFAULT '0.00',
    start_date TEXT NOT NULL,
    end_date TEXT NULL,
    due_day INTEGER NULL,
    status TEXT NOT NULL DEFAULT 'ACTIVE' -- ACTIVE, INACTIVE
);

-- 9. Lịch sử đơn giá phí bắt buộc (UC010)
CREATE TABLE IF NOT EXISTS fee_category_prices (
    fee_category_id INTEGER NOT NULL,
    unit_price TEXT NOT NULL,
    start_date TEXT NOT NULL,
    end_date TEXT NULL,
    PRIMARY KEY (fee_category_id, start_date),
    FOREIGN KEY (fee_category_id) REFERENCES fee_categories(id),
    CHECK (end_date IS NULL OR start_date <= end_date)
);

-- 10. Bảng Khoản phải thu (UC011, UC012)
CREATE TABLE IF NOT EXISTS invoices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    household_id INTEGER NOT NULL,
    fee_category_id INTEGER NOT NULL,
    billing_month TEXT NOT NULL, -- YYYY-MM
    area TEXT NOT NULL,
    unit_price TEXT NOT NULL DEFAULT '0.00', -- Snapshot đơn giá tại thời điểm phát hành (UC011)
    amount TEXT NOT NULL,
    previous_debt TEXT NOT NULL DEFAULT '0.00',
    paid_amount TEXT NOT NULL DEFAULT '0.00',
    due_date TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'UNPAID', -- UNPAID, PARTIAL, PAID, CLOSED
    UNIQUE (household_id, fee_category_id, billing_month),
    FOREIGN KEY (household_id) REFERENCES households(id),
    FOREIGN KEY (fee_category_id) REFERENCES fee_categories(id)
);

-- 11. Bảng Thanh toán (UC013, UC014)
CREATE TABLE IF NOT EXISTS payments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    receipt_code TEXT NOT NULL UNIQUE,
    household_id INTEGER NOT NULL,
    invoice_id INTEGER NULL,
    fee_category_id INTEGER NOT NULL,
    amount TEXT NOT NULL,
    method TEXT NOT NULL, -- CASH, BANK_TRANSFER
    reference_code TEXT NULL,
    paid_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    collector_id INTEGER NULL,
    status TEXT NOT NULL DEFAULT 'CONFIRMED', -- PENDING_RECONCILIATION, CONFIRMED, REJECTED
    FOREIGN KEY (household_id) REFERENCES households(id),
    FOREIGN KEY (invoice_id) REFERENCES invoices(id),
    FOREIGN KEY (fee_category_id) REFERENCES fee_categories(id),
    FOREIGN KEY (collector_id) REFERENCES users(id)
);

-- 12. Bảng Chốt công nợ (UC015)
CREATE TABLE IF NOT EXISTS debt_closings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    billing_month TEXT NOT NULL UNIQUE,
    total_receivable TEXT NOT NULL,
    total_collected TEXT NOT NULL,
    total_remaining TEXT NOT NULL,
    closed_by INTEGER NOT NULL,
    closed_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (closed_by) REFERENCES users(id)
);

-- 13. Bảng Thông báo (UC017, UC018)
CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    type TEXT NOT NULL, -- THONG_BAO, NOI_QUY, PHAT_HANH_PHI, XAC_NHAN_THANH_TOAN, NHAC_NO, KET_QUA_TICKET, CANH_BAO
    target_group TEXT NOT NULL, -- ALL, ADMIN_BQT, THU_QUY, CU_DAN, HOUSEHOLD:<id>, USER:<id>
    related_entity_id INTEGER NULL,
    publisher_id INTEGER NULL,
    effective_from TEXT NULL, -- YYYY-MM-DD (ngày bắt đầu hiệu lực)
    effective_to TEXT NULL, -- YYYY-MM-DD (ngày hết hiệu lực)
    status TEXT NOT NULL DEFAULT 'PUBLISHED', -- DRAFT, PUBLISHED, REVOKED
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (publisher_id) REFERENCES users(id)
);

-- 14. Bảng Nhật ký hoạt động (UC019)
CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NULL,
    action TEXT NOT NULL,
    target TEXT NOT NULL,
    result TEXT NOT NULL,
    is_alert INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (user_id) REFERENCES users(id)
);

-- 15. Bảng Sao lưu (UC020)
CREATE TABLE IF NOT EXISTS backups (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    file_name TEXT NOT NULL,
    type TEXT NOT NULL, -- AUTO, MANUAL
    status TEXT NOT NULL, -- SUCCESS, FAILED, VERIFIED, CORRUPTED
    created_by INTEGER NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (created_by) REFERENCES users(id)
);

-- 16. Bảng Phiên đăng nhập đã thu hồi phía máy chủ (UC002, NFR-02)
CREATE TABLE IF NOT EXISTS revoked_sessions (
    jti TEXT PRIMARY KEY,
    revoked_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- Chỉ mục tối ưu truy vấn <= 2s (NFR-01)
CREATE INDEX IF NOT EXISTS idx_apt_number ON apartments(apartment_number);
CREATE INDEX IF NOT EXISTS idx_hh_code ON households(household_code);
CREATE INDEX IF NOT EXISTS idx_res_id_hash ON residents(id_number_hash);
CREATE INDEX IF NOT EXISTS idx_res_dob ON residents(date_of_birth);
CREATE INDEX IF NOT EXISTS idx_inv_month_status ON invoices(billing_month, status);
CREATE INDEX IF NOT EXISTS idx_pay_ref ON payments(reference_code);
CREATE UNIQUE INDEX IF NOT EXISTS uq_payments_active_reference
    ON payments(UPPER(TRIM(reference_code)))
    WHERE reference_code IS NOT NULL AND TRIM(reference_code) <> ''
      AND status IN ('PENDING_RECONCILIATION', 'CONFIRMED');
CREATE INDEX IF NOT EXISTS idx_noti_target ON notifications(target_group, status);
CREATE INDEX IF NOT EXISTS idx_audit_time_alert ON audit_logs(created_at, is_alert);
