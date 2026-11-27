package com.bluemoon.dao;

import com.bluemoon.model.Notification;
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
 * Tầng DAO xử lý bảng notifications (UC017, UC018).
 */
public class NotificationDAO {
    private static Notification mapRow(ResultSet rs) throws SQLException {
        Notification n = new Notification();
        n.setId(rs.getLong("id"));
        n.setTitle(rs.getString("title"));
        n.setContent(rs.getString("content"));
        n.setType(rs.getString("type"));
        n.setTargetGroup(rs.getString("target_group"));
        long relId = rs.getLong("related_entity_id");
        n.setRelatedEntityId(rs.wasNull() ? null : relId);
        long pubId = rs.getLong("publisher_id");
        n.setPublisherId(rs.wasNull() ? null : pubId);
        n.setStatus(rs.getString("status"));
        Timestamp ts = rs.getTimestamp("created_at");
        n.setCreatedAt(ts != null ? ts.toInstant() : null);
        return n;
    }

    public Notification create(Connection conn, Notification n) throws SQLException {
        String sql = "INSERT INTO notifications (title, content, type, target_group, related_entity_id, publisher_id, status) "
                + "VALUES (?, ?, ?, ?, ?, ?, ?)";
        try (PreparedStatement ps = conn.prepareStatement(sql, Statement.RETURN_GENERATED_KEYS)) {
            ps.setString(1, n.getTitle());
            ps.setString(2, n.getContent());
            ps.setString(3, n.getType());
            ps.setString(4, n.getTargetGroup());
            if (n.getRelatedEntityId() != null) ps.setLong(5, n.getRelatedEntityId());
            else ps.setNull(5, Types.BIGINT);
            if (n.getPublisherId() != null) ps.setLong(6, n.getPublisherId());
            else ps.setNull(6, Types.BIGINT);
            ps.setString(7, n.getStatus());
            ps.executeUpdate();
            try (ResultSet keys = ps.getGeneratedKeys()) {
                if (keys.next()) n.setId(keys.getLong(1));
            }
            return n;
        }
    }

    public Notification create(Notification n) throws SQLException {
        try (Connection conn = DatabaseConnection.getConnection()) {
            return create(conn, n);
        }
    }

    public void update(Notification n) throws SQLException {
        String sql = "UPDATE notifications SET title = ?, content = ?, type = ?, target_group = ?, status = ? WHERE id = ?";
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setString(1, n.getTitle());
            ps.setString(2, n.getContent());
            ps.setString(3, n.getType());
            ps.setString(4, n.getTargetGroup());
            ps.setString(5, n.getStatus());
            ps.setLong(6, n.getId());
            ps.executeUpdate();
        }
    }

    public boolean existsByEvent(Connection conn, String type, Long relatedEntityId, String targetGroup) throws SQLException {
        if (relatedEntityId == null) return false;
        String sql = "SELECT 1 FROM notifications WHERE type = ? AND related_entity_id = ? AND target_group = ? LIMIT 1";
        try (PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setString(1, type);
            ps.setLong(2, relatedEntityId);
            ps.setString(3, targetGroup);
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next();
            }
        }
    }

    public Notification findById(long id) throws SQLException {
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement("SELECT * FROM notifications WHERE id = ?")) {
            ps.setLong(1, id);
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next() ? mapRow(rs) : null;
            }
        }
    }

    public List<Notification> findAll() throws SQLException {
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement("SELECT * FROM notifications ORDER BY id DESC");
             ResultSet rs = ps.executeQuery()) {
            List<Notification> list = new ArrayList<>();
            while (rs.next()) list.add(mapRow(rs));
            return list;
        }
    }

    public List<Notification> findVisibleForUser(String role, Long householdId, long userId, String typeFilter) throws SQLException {
        StringBuilder sb = new StringBuilder("SELECT * FROM notifications WHERE status = 'PUBLISHED' AND (target_group = 'ALL' OR target_group = ? OR target_group = ?");
        List<Object> params = new ArrayList<>();
        params.add(role);
        params.add("USER:" + userId);
        if (householdId != null) {
            sb.append(" OR target_group = ?");
            params.add("HOUSEHOLD:" + householdId);
        }
        sb.append(")");
        if (typeFilter != null && !typeFilter.isBlank()) {
            sb.append(" AND type = ?");
            params.add(typeFilter.trim());
        }
        sb.append(" ORDER BY id DESC");
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement(sb.toString())) {
            for (int i = 0; i < params.size(); i++) ps.setObject(i + 1, params.get(i));
            List<Notification> list = new ArrayList<>();
            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) list.add(mapRow(rs));
            }
            return list;
        }
    }
}
