package com.bluemoon.service;

import com.bluemoon.dao.NotificationDAO;
import com.bluemoon.model.Notification;
import com.bluemoon.model.User;
import com.bluemoon.util.DatabaseConnection;
import com.bluemoon.util.SessionContext;
import java.sql.Connection;
import java.sql.SQLException;
import java.util.List;

/**
 * Tầng Service quản lý và xem Thông báo, Nội quy chung cư (UC017, UC018).
 */
public class NotificationService {
    private final NotificationDAO notificationDAO = new NotificationDAO();
    private final SystemService systemService = new SystemService();

    // UC017: BQT tạo và phát hành hoặc lưu nháp thông báo / nội quy
    public Notification publishNotification(User actor, String title, String content, String type, String targetGroup, boolean publishImmediately) throws SQLException {
        User admin = SessionContext.requireRole(actor, SessionContext.ROLE_ADMIN);
        if (title == null || title.isBlank() || content == null || content.isBlank()) {
            throw new IllegalArgumentException("Tiêu đề và nội dung thông báo không được để trống.");
        }
        if (targetGroup == null || targetGroup.isBlank()) {
            throw new IllegalArgumentException("Nhóm đối tượng nhận thông báo không hợp lệ.");
        }
        Notification n = new Notification();
        n.setTitle(title.trim());
        n.setContent(content.trim());
        n.setType(type != null && !type.isBlank() ? type.trim() : "THONG_BAO");
        n.setTargetGroup(targetGroup.trim());
        n.setPublisherId(admin.getId());
        n.setStatus(publishImmediately ? "PUBLISHED" : "DRAFT");
        try (Connection conn = DatabaseConnection.getConnection()) {
            conn.setAutoCommit(false);
            try {
                notificationDAO.create(conn, n);
                systemService.logAction(conn, admin.getId(), "NOTIFICATION_CREATE", "notification:" + n.getId(), n.getStatus(), false);
                conn.commit();
                return n;
            } catch (Exception ex) {
                conn.rollback();
                throw ex;
            }
        }
    }

    public Notification updateNotification(User actor, long id, String title, String content, String type, String targetGroup, String status) throws SQLException {
        User admin = SessionContext.requireRole(actor, SessionContext.ROLE_ADMIN);
        Notification existing = notificationDAO.findById(id);
        if (existing == null) {
            throw new IllegalArgumentException("Không tìm thấy thông báo #" + id);
        }
        if (title == null || title.isBlank() || content == null || content.isBlank()) {
            throw new IllegalArgumentException("Tiêu đề và nội dung không được để trống.");
        }
        existing.setTitle(title.trim());
        existing.setContent(content.trim());
        if (type != null && !type.isBlank()) existing.setType(type.trim());
        if (targetGroup != null && !targetGroup.isBlank()) existing.setTargetGroup(targetGroup.trim());
        if (status != null && !status.isBlank()) existing.setStatus(status.trim());
        notificationDAO.update(existing);
        systemService.logActionSafe(admin.getId(), "NOTIFICATION_UPDATE", "notification:" + id, existing.getStatus(), false);
        return existing;
    }

    public void revokeNotification(User actor, long id) throws SQLException {
        User admin = SessionContext.requireRole(actor, SessionContext.ROLE_ADMIN);
        Notification existing = notificationDAO.findById(id);
        if (existing == null) {
            throw new IllegalArgumentException("Không tìm thấy thông báo #" + id);
        }
        existing.setStatus("REVOKED");
        notificationDAO.update(existing);
        systemService.logActionSafe(admin.getId(), "NOTIFICATION_REVOKE", "notification:" + id, "REVOKED", false);
    }

    // UC017: Hệ thống tự động phát thông báo theo sự kiện nghiệp vụ (tránh phát trùng)
    public void publishEventNotification(Connection conn, String title, String content, String type, String targetGroup, Long relatedEntityId, Long publisherId) throws SQLException {
        if (relatedEntityId != null && notificationDAO.existsByEvent(conn, type, relatedEntityId, targetGroup)) {
            return;
        }
        Notification n = new Notification();
        n.setTitle(title);
        n.setContent(content);
        n.setType(type);
        n.setTargetGroup(targetGroup);
        n.setRelatedEntityId(relatedEntityId);
        n.setPublisherId(publisherId);
        n.setStatus("PUBLISHED");
        notificationDAO.create(conn, n);
    }

    public List<Notification> listAllForAdmin(User actor) throws SQLException {
        SessionContext.requireRole(actor, SessionContext.ROLE_ADMIN);
        return notificationDAO.findAll();
    }

    // UC018: Xem thông báo & nội quy (chỉ đọc theo đối tượng nhận)
    public List<Notification> listMyNotifications(User actor, String typeFilter) throws SQLException {
        User u = SessionContext.requireActiveUser(actor);
        return notificationDAO.findVisibleForUser(u.getRole(), u.getHouseholdId(), u.getId(), typeFilter);
    }

    public Notification readNotification(User actor, long notificationId) throws SQLException {
        User u = SessionContext.requireActiveUser(actor);
        Notification n = notificationDAO.findById(notificationId);
        if (n == null || !"PUBLISHED".equalsIgnoreCase(n.getStatus())) {
            throw new IllegalArgumentException("Thông báo không tồn tại hoặc đã bị thu hồi.");
        }
        String tg = n.getTargetGroup();
        boolean allowed = "ALL".equalsIgnoreCase(tg)
                || u.getRole().equalsIgnoreCase(tg)
                || ("USER:" + u.getId()).equalsIgnoreCase(tg)
                || (u.getHouseholdId() != null && ("HOUSEHOLD:" + u.getHouseholdId()).equalsIgnoreCase(tg));
        if (!allowed && !SessionContext.isAdmin(u)) {
            throw new SecurityException("Bạn không thuộc nhóm đối tượng nhận của thông báo này.");
        }
        return n;
    }
}
