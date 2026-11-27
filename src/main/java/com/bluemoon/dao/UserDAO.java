package com.bluemoon.dao;

import com.bluemoon.model.User;
import com.bluemoon.util.DatabaseConnection;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.sql.Timestamp;
import java.sql.Types;
import java.util.ArrayList;
import java.util.List;

/**
 * Tầng DAO xử lý truy vấn bảng users (UC001 - UC004).
 */
public class UserDAO {
    private static User mapRow(ResultSet rs) throws SQLException {
        User u = new User();
        u.setId(rs.getLong("id"));
        u.setUsername(rs.getString("username"));
        u.setPasswordHash(rs.getString("password_hash"));
        u.setFullName(rs.getString("full_name"));
        u.setEmail(rs.getString("email"));
        u.setPhone(rs.getString("phone"));
        u.setRole(rs.getString("role"));
        u.setStatus(rs.getString("status"));
        long hhId = rs.getLong("household_id");
        u.setHouseholdId(rs.wasNull() ? null : hhId);
        u.setFailedLoginAttempts(rs.getInt("failed_login_attempts"));
        Timestamp ts = rs.getTimestamp("created_at");
        u.setCreatedAt(ts != null ? ts.toInstant() : null);
        return u;
    }

    public User create(User user) throws SQLException {
        try (Connection conn = DatabaseConnection.getConnection()) {
            return create(conn, user);
        }
    }

    public User create(Connection conn, User user) throws SQLException {
        String sql = "INSERT INTO users (username, password_hash, full_name, email, phone, role, status, household_id, failed_login_attempts) "
                + "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)";
        try (PreparedStatement ps = conn.prepareStatement(sql, Statement.RETURN_GENERATED_KEYS)) {
            ps.setString(1, user.getUsername());
            ps.setString(2, user.getPasswordHash());
            ps.setString(3, user.getFullName());
            ps.setString(4, user.getEmail());
            ps.setString(5, user.getPhone());
            ps.setString(6, user.getRole());
            ps.setString(7, user.getStatus());
            if (user.getHouseholdId() != null) {
                ps.setLong(8, user.getHouseholdId());
            } else {
                ps.setNull(8, Types.BIGINT);
            }
            ps.setInt(9, user.getFailedLoginAttempts());
            ps.executeUpdate();
            try (ResultSet keys = ps.getGeneratedKeys()) {
                if (keys.next()) {
                    user.setId(keys.getLong(1));
                }
            }
            return user;
        }
    }

    public User findById(long id) throws SQLException {
        String sql = "SELECT * FROM users WHERE id = ?";
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setLong(1, id);
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next() ? mapRow(rs) : null;
            }
        }
    }

    public User findByUsername(String username) throws SQLException {
        String sql = "SELECT * FROM users WHERE username = ?";
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setString(1, username);
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next() ? mapRow(rs) : null;
            }
        }
    }

    public List<User> findAll(String keyword, String role, String status) throws SQLException {
        StringBuilder sb = new StringBuilder("SELECT * FROM users WHERE 1=1");
        List<Object> params = new ArrayList<>();
        if (keyword != null && !keyword.isBlank()) {
            sb.append(" AND (LOWER(username) LIKE ? OR LOWER(full_name) LIKE ?)");
            String like = "%" + keyword.trim().toLowerCase() + "%";
            params.add(like);
            params.add(like);
        }
        if (role != null && !role.isBlank()) {
            sb.append(" AND role = ?");
            params.add(role.trim());
        }
        if (status != null && !status.isBlank()) {
            sb.append(" AND status = ?");
            params.add(status.trim());
        }
        sb.append(" ORDER BY id ASC");

        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement(sb.toString())) {
            for (int i = 0; i < params.size(); i++) {
                ps.setObject(i + 1, params.get(i));
            }
            List<User> list = new ArrayList<>();
            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    list.add(mapRow(rs));
                }
            }
            return list;
        }
    }

    public void updateProfile(long userId, String fullName, String email, String phone) throws SQLException {
        String sql = "UPDATE users SET full_name = ?, email = ?, phone = ? WHERE id = ?";
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setString(1, fullName);
            ps.setString(2, email);
            ps.setString(3, phone);
            ps.setLong(4, userId);
            ps.executeUpdate();
        }
    }

    public void updatePasswordHash(long userId, String passwordHash) throws SQLException {
        String sql = "UPDATE users SET password_hash = ? WHERE id = ?";
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setString(1, passwordHash);
            ps.setLong(2, userId);
            ps.executeUpdate();
        }
    }

    public void updateByAdmin(Connection conn, User user) throws SQLException {
        String sql = "UPDATE users SET full_name = ?, email = ?, phone = ?, role = ?, status = ?, household_id = ?, failed_login_attempts = ? WHERE id = ?";
        try (PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setString(1, user.getFullName());
            ps.setString(2, user.getEmail());
            ps.setString(3, user.getPhone());
            ps.setString(4, user.getRole());
            ps.setString(5, user.getStatus());
            if (user.getHouseholdId() != null) {
                ps.setLong(6, user.getHouseholdId());
            } else {
                ps.setNull(6, Types.BIGINT);
            }
            ps.setInt(7, user.getFailedLoginAttempts());
            ps.setLong(8, user.getId());
            ps.executeUpdate();
        }
    }

    public void updateFailedAttempts(long userId, int attempts, boolean lockAccount) throws SQLException {
        String sql = lockAccount
                ? "UPDATE users SET failed_login_attempts = ?, status = 'LOCKED' WHERE id = ?"
                : "UPDATE users SET failed_login_attempts = ? WHERE id = ?";
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setInt(1, attempts);
            ps.setLong(2, userId);
            ps.executeUpdate();
        }
    }

    public int countActiveAdmins() throws SQLException {
        String sql = "SELECT COUNT(*) FROM users WHERE role = 'ADMIN_BQT' AND status = 'ACTIVE'";
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement(sql);
             ResultSet rs = ps.executeQuery()) {
            return rs.next() ? rs.getInt(1) : 0;
        }
    }

    public boolean hasActivityHistory(long userId) throws SQLException {
        String[] queries = {
            "SELECT 1 FROM audit_logs WHERE user_id = ? LIMIT 1",
            "SELECT 1 FROM payments WHERE collector_id = ? LIMIT 1",
            "SELECT 1 FROM tickets WHERE author_id = ? OR handler_id = ? LIMIT 1",
            "SELECT 1 FROM debt_closings WHERE closed_by = ? LIMIT 1",
            "SELECT 1 FROM import_histories WHERE imported_by = ? LIMIT 1"
        };
        try (Connection conn = DatabaseConnection.getConnection()) {
            for (int i = 0; i < queries.length; i++) {
                try (PreparedStatement ps = conn.prepareStatement(queries[i])) {
                    ps.setLong(1, userId);
                    if (i == 2) {
                        ps.setLong(2, userId);
                    }
                    try (ResultSet rs = ps.executeQuery()) {
                        if (rs.next()) {
                            return true;
                        }
                    }
                }
            }
        }
        return false;
    }

    public void deletePhysical(Connection conn, long userId) throws SQLException {
        try (PreparedStatement ps = conn.prepareStatement("DELETE FROM users WHERE id = ?")) {
            ps.setLong(1, userId);
            ps.executeUpdate();
        }
    }
}
