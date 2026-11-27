package com.bluemoon.dao;

import com.bluemoon.model.Ticket;
import com.bluemoon.util.DatabaseConnection;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

/**
 * Tầng DAO xử lý bảng tickets (UC008, UC009).
 */
public class TicketDAO {
    private static Ticket mapRow(ResultSet rs) throws SQLException {
        Ticket t = new Ticket();
        t.setId(rs.getLong("id"));
        t.setType(rs.getString("type"));
        t.setTitle(rs.getString("title"));
        t.setContent(rs.getString("content"));
        t.setHouseholdId(rs.getLong("household_id"));
        t.setAuthorId(rs.getLong("author_id"));
        t.setProposedData(rs.getString("proposed_data"));
        t.setStatus(rs.getString("status"));
        t.setResponse(rs.getString("response"));
        long hid = rs.getLong("handler_id");
        t.setHandlerId(rs.wasNull() ? null : hid);
        Timestamp cts = rs.getTimestamp("created_at");
        t.setCreatedAt(cts != null ? cts.toInstant() : null);
        Timestamp rts = rs.getTimestamp("responded_at");
        t.setRespondedAt(rts != null ? rts.toInstant() : null);
        return t;
    }

    public Ticket create(Connection conn, Ticket ticket) throws SQLException {
        String sql = "INSERT INTO tickets (type, title, content, household_id, author_id, proposed_data, status) VALUES (?, ?, ?, ?, ?, ?, ?)";
        try (PreparedStatement ps = conn.prepareStatement(sql, Statement.RETURN_GENERATED_KEYS)) {
            ps.setString(1, ticket.getType());
            ps.setString(2, ticket.getTitle());
            ps.setString(3, ticket.getContent());
            ps.setLong(4, ticket.getHouseholdId());
            ps.setLong(5, ticket.getAuthorId());
            ps.setString(6, ticket.getProposedData());
            ps.setString(7, ticket.getStatus());
            ps.executeUpdate();
            try (ResultSet keys = ps.getGeneratedKeys()) {
                if (keys.next()) ticket.setId(keys.getLong(1));
            }
            return ticket;
        }
    }

    public boolean existsPendingDuplicate(long householdId, String type, String title) throws SQLException {
        String sql = "SELECT 1 FROM tickets WHERE household_id = ? AND type = ? AND LOWER(title) = ? AND status IN ('PENDING', 'NEED_INFO') LIMIT 1";
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setLong(1, householdId);
            ps.setString(2, type);
            ps.setString(3, title.trim().toLowerCase());
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next();
            }
        }
    }

    public Ticket findById(Connection conn, long id) throws SQLException {
        try (PreparedStatement ps = conn.prepareStatement("SELECT * FROM tickets WHERE id = ?")) {
            ps.setLong(1, id);
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next() ? mapRow(rs) : null;
            }
        }
    }

    public List<Ticket> findAll(Long householdId, String type, String status) throws SQLException {
        StringBuilder sb = new StringBuilder("SELECT * FROM tickets WHERE 1=1");
        List<Object> params = new ArrayList<>();
        if (householdId != null) {
            sb.append(" AND household_id = ?");
            params.add(householdId);
        }
        if (type != null && !type.isBlank()) {
            sb.append(" AND type = ?");
            params.add(type.trim());
        }
        if (status != null && !status.isBlank()) {
            sb.append(" AND status = ?");
            params.add(status.trim());
        }
        sb.append(" ORDER BY id DESC");
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement(sb.toString())) {
            for (int i = 0; i < params.size(); i++) ps.setObject(i + 1, params.get(i));
            List<Ticket> list = new ArrayList<>();
            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) list.add(mapRow(rs));
            }
            return list;
        }
    }

    public void updateProcessing(Connection conn, long ticketId, String status, String response, long handlerId, Instant respondedAt) throws SQLException {
        String sql = "UPDATE tickets SET status = ?, response = ?, handler_id = ?, responded_at = ? WHERE id = ?";
        try (PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setString(1, status);
            ps.setString(2, response);
            ps.setLong(3, handlerId);
            ps.setTimestamp(4, Timestamp.from(respondedAt));
            ps.setLong(5, ticketId);
            ps.executeUpdate();
        }
    }
}
