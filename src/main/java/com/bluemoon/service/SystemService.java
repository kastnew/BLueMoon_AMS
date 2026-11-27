package com.bluemoon.service;

import com.bluemoon.dao.SystemDAO;
import com.bluemoon.model.AuditLog;
import com.bluemoon.model.BackupRecord;
import com.bluemoon.model.User;
import com.bluemoon.util.DatabaseConnection;
import com.bluemoon.util.SessionContext;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.ResultSetMetaData;
import java.sql.SQLException;
import java.sql.Statement;
import java.sql.Types;
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.Base64;
import java.util.List;

/**
 * Tầng Service xử lý Nhật ký hoạt động, Cảnh báo (UC019) và Sao lưu/Phục hồi (UC020).
 */
public class SystemService {
    private static final String[] TABLE_ORDER = {
        "apartments", "households", "residents", "users",
        "residence_records", "import_histories", "tickets",
        "fee_categories", "invoices", "payments", "debt_closings",
        "notifications", "audit_logs", "backups"
    };

    private final SystemDAO systemDAO = new SystemDAO();

    public void logAction(Connection conn, Long userId, String action, String target, String result, boolean isAlert) throws SQLException {
        AuditLog log = new AuditLog(userId, action, target, result, isAlert);
        systemDAO.insertAuditLog(conn, log);
    }

    public void logActionSafe(Long userId, String action, String target, String result, boolean isAlert) {
        try {
            systemDAO.insertAuditLog(new AuditLog(userId, action, target, result, isAlert));
        } catch (SQLException ignored) {
        }
    }

    // UC019: Tra cứu nhật ký hoạt động & cảnh báo (Chỉ ADMIN_BQT)
    public List<AuditLog> searchAuditLogs(User actor, Instant from, Instant to, Long filterUserId, String action, Boolean alertsOnly) throws SQLException {
        SessionContext.requireRole(actor, SessionContext.ROLE_ADMIN);
        return systemDAO.findAuditLogs(from, to, filterUserId, action, alertsOnly);
    }

    // UC019: Ghi nhận xử lý cảnh báo (không sửa/xóa bản ghi log gốc, chỉ thêm bản ghi xử lý mới)
    public AuditLog recordAlertHandling(User actor, long alertLogId, String handlingNote) throws SQLException {
        User admin = SessionContext.requireRole(actor, SessionContext.ROLE_ADMIN);
        if (handlingNote == null || handlingNote.isBlank()) {
            throw new IllegalArgumentException("Vui lòng nhập ghi chú xử lý cảnh báo.");
        }
        AuditLog resolution = new AuditLog(admin.getId(), "HANDLE_ALERT", "audit_log:" + alertLogId, handlingNote.trim(), false);
        return systemDAO.insertAuditLog(resolution);
    }

    // UC020: Sao lưu dữ liệu (hỗ trợ cả MySQL và H2 qua JDBC snapshot kèm SHA-256)
    public BackupRecord createBackup(User actor, Path backupDir, String type) throws Exception {
        User admin = SessionContext.requireRole(actor, SessionContext.ROLE_ADMIN);
        if (backupDir == null) {
            backupDir = Path.of("backups");
        }
        Files.createDirectories(backupDir);
        String ts = DateTimeFormatter.ofPattern("yyyyMMdd_HHmmss_SSS").format(LocalDateTime.now());
        String fileName = "bluemoon_backup_" + ts + ".sql";
        Path filePath = backupDir.resolve(fileName);

        StringBuilder body = new StringBuilder();
        try (Connection conn = DatabaseConnection.getConnection()) {
            for (String table : TABLE_ORDER) {
                try (Statement st = conn.createStatement();
                     ResultSet rs = st.executeQuery("SELECT * FROM " + table)) {
                    ResultSetMetaData md = rs.getMetaData();
                    int cols = md.getColumnCount();
                    while (rs.next()) {
                        StringBuilder colList = new StringBuilder();
                        StringBuilder valList = new StringBuilder();
                        for (int c = 1; c <= cols; c++) {
                            if (c > 1) {
                                colList.append(", ");
                                valList.append(", ");
                            }
                            colList.append(md.getColumnName(c).toLowerCase());
                            Object val = rs.getObject(c);
                            valList.append(toSqlLiteral(val, md.getColumnType(c)));
                        }
                        body.append("INSERT INTO ").append(table)
                            .append(" (").append(colList).append(") VALUES (")
                            .append(valList).append(");\n");
                    }
                }
            }
        }

        String payload = body.toString();
        String sha = sha256(payload);
        String fullContent = "-- BLUEMOON_BACKUP_V1\n-- SHA256:" + sha + "\n" + payload;
        Files.writeString(filePath, fullContent, StandardCharsets.UTF_8);

        BackupRecord rec = new BackupRecord();
        rec.setFileName(filePath.toAbsolutePath().toString());
        rec.setType(type != null && !type.isBlank() ? type : "MANUAL");
        rec.setStatus("SUCCESS");
        rec.setCreatedBy(admin.getId());
        systemDAO.insertBackup(rec);
        logActionSafe(admin.getId(), "BACKUP_CREATE", "backup:" + rec.getId(), "SUCCESS: " + filePath.getFileName(), false);
        return rec;
    }

    public List<BackupRecord> listBackups(User actor) throws SQLException {
        SessionContext.requireRole(actor, SessionContext.ROLE_ADMIN);
        return systemDAO.findAllBackups();
    }

    public boolean verifyBackup(User actor, long backupId) throws Exception {
        User admin = SessionContext.requireRole(actor, SessionContext.ROLE_ADMIN);
        BackupRecord rec = systemDAO.findBackupById(backupId);
        if (rec == null) {
            throw new IllegalArgumentException("Không tìm thấy bản sao lưu #" + backupId);
        }
        Path p = Path.of(rec.getFileName());
        if (!Files.exists(p)) {
            systemDAO.updateBackupStatus(backupId, "CORRUPTED");
            return false;
        }
        String content = Files.readString(p, StandardCharsets.UTF_8);
        boolean valid = isValidBackupContent(content);
        systemDAO.updateBackupStatus(backupId, valid ? "VERIFIED" : "CORRUPTED");
        logActionSafe(admin.getId(), "BACKUP_VERIFY", "backup:" + backupId, valid ? "VERIFIED" : "CORRUPTED", !valid);
        return valid;
    }

    public void restoreBackup(User actor, long backupId) throws Exception {
        User admin = SessionContext.requireRole(actor, SessionContext.ROLE_ADMIN);
        BackupRecord rec = systemDAO.findBackupById(backupId);
        if (rec == null) {
            throw new IllegalArgumentException("Không tìm thấy bản sao lưu #" + backupId);
        }
        Path p = Path.of(rec.getFileName());
        if (!Files.exists(p)) {
            systemDAO.updateBackupStatus(backupId, "CORRUPTED");
            throw new IllegalStateException("Tệp sao lưu không tồn tại.");
        }
        String content = Files.readString(p, StandardCharsets.UTF_8);
        if (!isValidBackupContent(content)) {
            systemDAO.updateBackupStatus(backupId, "CORRUPTED");
            throw new IllegalStateException("Bản sao lưu bị hỏng hoặc sai mã kiểm tra toàn vẹn (SHA-256).");
        }

        List<String> statements = parseInsertStatements(content);
        try (Connection conn = DatabaseConnection.getConnection()) {
            conn.setAutoCommit(false);
            try (Statement st = conn.createStatement()) {
                st.execute("SET FOREIGN_KEY_CHECKS = 0");
            } catch (SQLException ignored) {
                // H2 in MySQL mode supports REFERENTIAL_INTEGRITY
                try (Statement st2 = conn.createStatement()) {
                    st2.execute("SET REFERENTIAL_INTEGRITY FALSE");
                } catch (SQLException ignored2) {}
            }
            try {
                for (int i = TABLE_ORDER.length - 1; i >= 0; i--) {
                    try (Statement st = conn.createStatement()) {
                        st.executeUpdate("DELETE FROM " + TABLE_ORDER[i]);
                    }
                }
                for (String sql : statements) {
                    try (Statement st = conn.createStatement()) {
                        st.executeUpdate(sql);
                    }
                }
                conn.commit();
            } catch (Exception ex) {
                conn.rollback();
                throw ex;
            } finally {
                try (Statement st = conn.createStatement()) {
                    st.execute("SET FOREIGN_KEY_CHECKS = 1");
                } catch (SQLException ignored) {
                    try (Statement st2 = conn.createStatement()) {
                        st2.execute("SET REFERENTIAL_INTEGRITY TRUE");
                    } catch (SQLException ignored2) {}
                }
            }
        }
        logActionSafe(admin.getId(), "BACKUP_RESTORE", "backup:" + backupId, "RESTORED_OK", false);
    }

    private boolean isValidBackupContent(String content) throws Exception {
        int idx1 = content.indexOf("-- BLUEMOON_BACKUP_V1\n-- SHA256:");
        if (idx1 != 0) return false;
        int nl = content.indexOf('\n', "-- BLUEMOON_BACKUP_V1\n-- SHA256:".length());
        if (nl < 0) return false;
        String expectedSha = content.substring("-- BLUEMOON_BACKUP_V1\n-- SHA256:".length(), nl).trim();
        String payload = content.substring(nl + 1);
        return expectedSha.equals(sha256(payload));
    }

    private List<String> parseInsertStatements(String content) {
        List<String> list = new ArrayList<>();
        for (String line : content.split("\n")) {
            String trimmed = line.trim();
            if (trimmed.startsWith("INSERT INTO ")) {
                list.add(trimmed.endsWith(";") ? trimmed.substring(0, trimmed.length() - 1) : trimmed);
            }
        }
        return list;
    }

    private String sha256(String text) throws Exception {
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        byte[] digest = md.digest(text.getBytes(StandardCharsets.UTF_8));
        return Base64.getEncoder().encodeToString(digest);
    }

    private String toSqlLiteral(Object val, int sqlType) {
        if (val == null) return "NULL";
        if (val instanceof Boolean b) return b ? "TRUE" : "FALSE";
        if (val instanceof Number) return val.toString();
        if (sqlType == Types.BOOLEAN || sqlType == Types.BIT) {
            return Boolean.parseBoolean(val.toString()) ? "TRUE" : "FALSE";
        }
        String s = val.toString().replace("'", "''");
        return "'" + s + "'";
    }
}
