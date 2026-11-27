package com.bluemoon.dao;

import com.bluemoon.model.AuditLog;
import com.bluemoon.model.BackupRecord;
import com.bluemoon.util.DatabaseConnection;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.sql.Timestamp;
import java.sql.Types;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

/**
 * Tầng DAO quản lý Nhật ký hoạt động (AuditLog - bất biến) và Sao lưu (UC019, UC020).
 */
public class SystemDAO {
    public AuditLog insertAuditLog(Connection conn, AuditLog log) throws SQLException {
        String sql = "INSERT INTO audit_logs (user_id, action, target, result, is_alert) VALUES (?, ?, ?, ?, ?)";
        try (PreparedStatement ps = conn.prepareStatement(sql, Statement.RETURN_GENERATED_KEYS)) {
            if (log.getUserId() != null) ps.setLong(1, log.getUserId());
            else ps.setNull(1, Types.BIGINT);
            ps.setString(2, log.getAction());
            ps.setString(3, log.getTarget());
            ps.setString(4, log.getResult());
            ps.setBoolean(5, log.isAlert());
            ps.executeUpdate();
            try (ResultSet keys = ps.getGeneratedKeys()) {
                if (keys.next()) log.setId(keys.getLong(1));
            }
            return log;
        }
    }

    public AuditLog insertAuditLog(AuditLog log) throws SQLException {
        try (Connection conn = DatabaseConnection.getConnection()) {
            return insertAuditLog(conn, log);
        }
    }

    public List<AuditLog> findAuditLogs(Instant from, Instant to, Long userId, String action, Boolean alertsOnly) throws SQLException {
        StringBuilder sb = new StringBuilder("SELECT * FROM audit_logs WHERE 1=1");
        List<Object> params = new ArrayList<>();
        if (from != null) {
            sb.append(" AND created_at >= ?");
            params.add(Timestamp.from(from));
        }
        if (to != null) {
            sb.append(" AND created_at <= ?");
            params.add(Timestamp.from(to));
        }
        if (userId != null) {
            sb.append(" AND user_id = ?");
            params.add(userId);
        }
        if (action != null && !action.isBlank()) {
            sb.append(" AND action = ?");
            params.add(action.trim());
        }
        if (alertsOnly != null && alertsOnly) {
            sb.append(" AND is_alert = TRUE");
        }
        sb.append(" ORDER BY id DESC");
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement(sb.toString())) {
            for (int i = 0; i < params.size(); i++) ps.setObject(i + 1, params.get(i));
            List<AuditLog> list = new ArrayList<>();
            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    AuditLog log = new AuditLog();
                    log.setId(rs.getLong("id"));
                    long uid = rs.getLong("user_id");
                    log.setUserId(rs.wasNull() ? null : uid);
                    log.setAction(rs.getString("action"));
                    log.setTarget(rs.getString("target"));
                    log.setResult(rs.getString("result"));
                    log.setAlert(rs.getBoolean("is_alert"));
                    Timestamp ts = rs.getTimestamp("created_at");
                    log.setCreatedAt(ts != null ? ts.toInstant() : null);
                    list.add(log);
                }
            }
            return list;
        }
    }

    public BackupRecord insertBackup(BackupRecord b) throws SQLException {
        String sql = "INSERT INTO backups (file_name, type, status, created_by) VALUES (?, ?, ?, ?)";
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement(sql, Statement.RETURN_GENERATED_KEYS)) {
            ps.setString(1, b.getFileName());
            ps.setString(2, b.getType());
            ps.setString(3, b.getStatus());
            if (b.getCreatedBy() != null) ps.setLong(4, b.getCreatedBy());
            else ps.setNull(4, Types.BIGINT);
            ps.executeUpdate();
            try (ResultSet keys = ps.getGeneratedKeys()) {
                if (keys.next()) b.setId(keys.getLong(1));
            }
            return b;
        }
    }

    public BackupRecord findBackupById(long id) throws SQLException {
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement("SELECT * FROM backups WHERE id = ?")) {
            ps.setLong(1, id);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) return null;
                BackupRecord b = new BackupRecord();
                b.setId(rs.getLong("id"));
                b.setFileName(rs.getString("file_name"));
                b.setType(rs.getString("type"));
                b.setStatus(rs.getString("status"));
                long cb = rs.getLong("created_by");
                b.setCreatedBy(rs.wasNull() ? null : cb);
                Timestamp ts = rs.getTimestamp("created_at");
                b.setCreatedAt(ts != null ? ts.toInstant() : null);
                return b;
            }
        }
    }

    public List<BackupRecord> findAllBackups() throws SQLException {
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement("SELECT * FROM backups ORDER BY id DESC");
             ResultSet rs = ps.executeQuery()) {
            List<BackupRecord> list = new ArrayList<>();
            while (rs.next()) {
                BackupRecord b = new BackupRecord();
                b.setId(rs.getLong("id"));
                b.setFileName(rs.getString("file_name"));
                b.setType(rs.getString("type"));
                b.setStatus(rs.getString("status"));
                long cb = rs.getLong("created_by");
                b.setCreatedBy(rs.wasNull() ? null : cb);
                Timestamp ts = rs.getTimestamp("created_at");
                b.setCreatedAt(ts != null ? ts.toInstant() : null);
                list.add(b);
            }
            return list;
        }
    }

    public void updateBackupStatus(long id, String status) throws SQLException {
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement("UPDATE backups SET status = ? WHERE id = ?")) {
            ps.setString(1, status);
            ps.setLong(2, id);
            ps.executeUpdate();
        }
    }
}
