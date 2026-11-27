package com.bluemoon.service;

import com.bluemoon.dao.HouseholdDAO;
import com.bluemoon.dao.UserDAO;
import com.bluemoon.model.Household;
import com.bluemoon.model.User;
import com.bluemoon.util.DatabaseConnection;
import com.bluemoon.util.PasswordHasher;
import com.bluemoon.util.SessionContext;
import java.sql.Connection;
import java.sql.SQLException;
import java.util.List;

/**
 * Tầng Service xử lý Tài khoản, Đăng ký, Đăng nhập/Đăng xuất, Hồ sơ & Phân quyền RBAC (UC001 - UC004).
 */
public class AuthService {
    private static final int MAX_FAILED_ATTEMPTS = 5;
    private final UserDAO userDAO = new UserDAO();
    private final HouseholdDAO householdDAO = new HouseholdDAO();
    private final SystemService systemService = new SystemService();
    private final NotificationService notificationService = new NotificationService();

    // UC001: Khách gửi yêu cầu đăng ký tài khoản (chờ BQT xác minh)
    public User registerAccount(String username, String password, String confirmPassword,
                                String fullName, String email, String phone, String householdCode) throws SQLException {
        if (username == null || username.isBlank() || fullName == null || fullName.isBlank()) {
            throw new IllegalArgumentException("Vui lòng nhập đầy đủ Tên đăng nhập và Họ tên.");
        }
        if (password == null || !password.equals(confirmPassword)) {
            throw new IllegalArgumentException("Mật khẩu xác nhận không khớp.");
        }
        PasswordHasher.validatePasswordPolicy(password);

        String cleanUsername = username.trim();
        if (userDAO.findByUsername(cleanUsername) != null) {
            throw new IllegalArgumentException("Tên đăng nhập đã tồn tại.");
        }
        if (email != null && !email.isBlank() && !email.contains("@")) {
            throw new IllegalArgumentException("Định dạng email không hợp lệ.");
        }

        Long hhId = null;
        if (householdCode != null && !householdCode.isBlank()) {
            Household hh = householdDAO.findHouseholdByCode(householdCode.trim());
            if (hh == null) {
                throw new IllegalArgumentException("Không tìm thấy mã hộ gia đình: " + householdCode);
            }
            hhId = hh.getId();
        }

        User user = new User();
        user.setUsername(cleanUsername);
        user.setPasswordHash(PasswordHasher.hash(password));
        user.setFullName(fullName.trim());
        user.setEmail(email != null ? email.trim() : null);
        user.setPhone(phone != null ? phone.trim() : null);
        user.setRole(SessionContext.ROLE_RESIDENT);
        user.setStatus("PENDING");
        user.setHouseholdId(hhId);
        user.setFailedLoginAttempts(0);

        try (Connection conn = DatabaseConnection.getConnection()) {
            conn.setAutoCommit(false);
            try {
                userDAO.create(conn, user);
                systemService.logAction(conn, user.getId(), "REGISTER_REQUEST", "user:" + user.getUsername(), "PENDING", false);
                conn.commit();
                return user;
            } catch (Exception ex) {
                conn.rollback();
                throw ex;
            }
        }
    }

    // UC001: BQT xác minh và phê duyệt đăng ký
    public User approveRegistration(User actor, long userId, String assignedRole, Long householdId) throws SQLException {
        User admin = SessionContext.requireRole(actor, SessionContext.ROLE_ADMIN);
        User target = userDAO.findById(userId);
        if (target == null) {
            throw new IllegalArgumentException("Không tìm thấy tài khoản #" + userId);
        }
        String role = (assignedRole == null || assignedRole.isBlank()) ? SessionContext.ROLE_RESIDENT : assignedRole.trim();
        if (SessionContext.ROLE_RESIDENT.equals(role) && householdId == null && target.getHouseholdId() == null) {
            throw new IllegalArgumentException("Tài khoản cư dân bắt buộc phải liên kết hộ gia đình hợp lệ.");
        }
        if (householdId != null && householdDAO.findHouseholdById(householdId) == null) {
            throw new IllegalArgumentException("Hộ gia đình không tồn tại.");
        }

        target.setRole(role);
        if (householdId != null) {
            target.setHouseholdId(householdId);
        }
        target.setStatus("ACTIVE");
        target.setFailedLoginAttempts(0);

        try (Connection conn = DatabaseConnection.getConnection()) {
            conn.setAutoCommit(false);
            try {
                userDAO.updateByAdmin(conn, target);
                systemService.logAction(conn, admin.getId(), "REGISTER_APPROVE", "user:" + target.getUsername(), "APPROVED:" + role, false);
                notificationService.publishEventNotification(
                        conn,
                        "Tài khoản đã được kích hoạt",
                        "Tài khoản " + target.getUsername() + " đã được BQT phê duyệt với vai trò " + role + ".",
                        "THONG_BAO",
                        "USER:" + target.getId(),
                        target.getId(),
                        admin.getId()
                );
                conn.commit();
                return target;
            } catch (Exception ex) {
                conn.rollback();
                throw ex;
            }
        }
    }

    // UC001: BQT từ chối yêu cầu đăng ký
    public User rejectRegistration(User actor, long userId, String reason) throws SQLException {
        User admin = SessionContext.requireRole(actor, SessionContext.ROLE_ADMIN);
        if (reason == null || reason.isBlank()) {
            throw new IllegalArgumentException("Vui lòng nhập lý do từ chối.");
        }
        User target = userDAO.findById(userId);
        if (target == null) {
            throw new IllegalArgumentException("Không tìm thấy tài khoản #" + userId);
        }
        target.setStatus("REJECTED");
        try (Connection conn = DatabaseConnection.getConnection()) {
            conn.setAutoCommit(false);
            try {
                userDAO.updateByAdmin(conn, target);
                systemService.logAction(conn, admin.getId(), "REGISTER_REJECT", "user:" + target.getUsername(), reason.trim(), false);
                conn.commit();
                return target;
            } catch (Exception ex) {
                conn.rollback();
                throw ex;
            }
        }
    }

    // UC002: Đăng nhập (khóa sau 5 lần sai + cảnh báo BQT)
    public User login(String username, String plainPassword) throws SQLException {
        if (username == null || username.isBlank() || plainPassword == null || plainPassword.isBlank()) {
            throw new IllegalArgumentException("Vui lòng nhập đầy đủ Tên đăng nhập và Mật khẩu.");
        }
        User user = userDAO.findByUsername(username.trim());
        if (user == null) {
            systemService.logActionSafe(null, "LOGIN_FAIL", "user:" + username.trim(), "UNKNOWN_USER", false);
            throw new SecurityException("Tên đăng nhập hoặc mật khẩu chưa đúng.");
        }
        if ("PENDING".equalsIgnoreCase(user.getStatus()) || "REJECTED".equalsIgnoreCase(user.getStatus())
                || "DISABLED".equalsIgnoreCase(user.getStatus())) {
            systemService.logActionSafe(user.getId(), "LOGIN_DENIED", "user:" + user.getUsername(), "STATUS:" + user.getStatus(), true);
            throw new SecurityException("Tài khoản chưa được duyệt hoặc đã bị vô hiệu hóa.");
        }
        if (user.isLocked()) {
            systemService.logActionSafe(user.getId(), "LOGIN_DENIED", "user:" + user.getUsername(), "ACCOUNT_LOCKED", true);
            throw new SecurityException("Tài khoản đã bị khóa do nhập sai quá 5 lần hoặc bị BQT khóa.");
        }
        if (!PasswordHasher.verify(plainPassword, user.getPasswordHash())) {
            int nextAttempts = user.getFailedLoginAttempts() + 1;
            boolean shouldLock = nextAttempts >= MAX_FAILED_ATTEMPTS;
            userDAO.updateFailedAttempts(user.getId(), nextAttempts, shouldLock);
            systemService.logActionSafe(
                    user.getId(),
                    shouldLock ? "LOCK_ACCOUNT" : "LOGIN_FAIL",
                    "user:" + user.getUsername(),
                    "FAILED_ATTEMPT_" + nextAttempts,
                    shouldLock
            );
            if (shouldLock) {
                try (Connection conn = DatabaseConnection.getConnection()) {
                    notificationService.publishEventNotification(
                            conn,
                            "Cảnh báo khóa tài khoản",
                            "Tài khoản " + user.getUsername() + " đã bị khóa sau 5 lần đăng nhập sai liên tiếp.",
                            "CANH_BAO",
                            SessionContext.ROLE_ADMIN,
                            user.getId(),
                            null
                    );
                } catch (SQLException ignored) {}
            }
            throw new SecurityException("Tên đăng nhập hoặc mật khẩu chưa đúng.");
        }

        userDAO.updateFailedAttempts(user.getId(), 0, false);
        user.setFailedLoginAttempts(0);
        SessionContext.setCurrentUser(user);
        systemService.logActionSafe(user.getId(), "LOGIN_SUCCESS", "user:" + user.getUsername(), "ROLE:" + user.getRole(), false);
        return user;
    }

    // UC002: Đăng xuất
    public void logout(User actor) {
        User u = actor != null ? actor : SessionContext.getCurrentUser();
        if (u != null) {
            systemService.logActionSafe(u.getId(), "LOGOUT", "user:" + u.getUsername(), "OK", false);
        }
        SessionContext.clear();
    }

    // UC003: Xem & cập nhật hồ sơ cá nhân + đổi mật khẩu
    public User getMyProfile(User actor) throws SQLException {
        User u = SessionContext.requireActiveUser(actor);
        return userDAO.findById(u.getId());
    }

    public User updateMyProfile(User actor, String fullName, String email, String phone) throws SQLException {
        User u = SessionContext.requireActiveUser(actor);
        if (fullName == null || fullName.isBlank()) {
            throw new IllegalArgumentException("Họ tên hiển thị không được để trống.");
        }
        if (email != null && !email.isBlank() && !email.contains("@")) {
            throw new IllegalArgumentException("Email không đúng định dạng.");
        }
        userDAO.updateProfile(u.getId(), fullName.trim(), email != null ? email.trim() : null, phone != null ? phone.trim() : null);
        systemService.logActionSafe(u.getId(), "PROFILE_UPDATE", "user:" + u.getUsername(), "OK", false);
        return userDAO.findById(u.getId());
    }

    public void changePassword(User actor, String currentPassword, String newPassword, String confirmNewPassword) throws SQLException {
        User u = SessionContext.requireActiveUser(actor);
        User dbUser = userDAO.findById(u.getId());
        if (!PasswordHasher.verify(currentPassword, dbUser.getPasswordHash())) {
            throw new SecurityException("Mật khẩu hiện tại không đúng.");
        }
        if (newPassword == null || !newPassword.equals(confirmNewPassword)) {
            throw new IllegalArgumentException("Mật khẩu mới và xác nhận không khớp.");
        }
        PasswordHasher.validatePasswordPolicy(newPassword);
        userDAO.updatePasswordHash(u.getId(), PasswordHasher.hash(newPassword));
        systemService.logActionSafe(u.getId(), "PASSWORD_CHANGE", "user:" + u.getUsername(), "OK", false);
    }

    // UC004: Quản lý tài khoản và phân quyền (CRUD mẫu - BQT)
    public List<User> listAccounts(User actor, String keyword, String role, String status) throws SQLException {
        SessionContext.requireRole(actor, SessionContext.ROLE_ADMIN);
        return userDAO.findAll(keyword, role, status);
    }

    public User createAccountByAdmin(User actor, String username, String password, String fullName,
                                     String email, String phone, String role, Long householdId) throws SQLException {
        User admin = SessionContext.requireRole(actor, SessionContext.ROLE_ADMIN);
        if (username == null || username.isBlank() || fullName == null || fullName.isBlank() || role == null || role.isBlank()) {
            throw new IllegalArgumentException("Thiếu thông tin bắt buộc khi tạo tài khoản.");
        }
        PasswordHasher.validatePasswordPolicy(password);
        if (userDAO.findByUsername(username.trim()) != null) {
            throw new IllegalArgumentException("Tên đăng nhập đã tồn tại.");
        }
        if (SessionContext.ROLE_RESIDENT.equals(role) && householdId == null) {
            throw new IllegalArgumentException("Tài khoản cư dân phải gắn với hộ gia đình.");
        }
        if (householdId != null && householdDAO.findHouseholdById(householdId) == null) {
            throw new IllegalArgumentException("Hộ gia đình không tồn tại.");
        }
        User u = new User();
        u.setUsername(username.trim());
        u.setPasswordHash(PasswordHasher.hash(password));
        u.setFullName(fullName.trim());
        u.setEmail(email);
        u.setPhone(phone);
        u.setRole(role.trim());
        u.setStatus("ACTIVE");
        u.setHouseholdId(householdId);
        u.setFailedLoginAttempts(0);

        try (Connection conn = DatabaseConnection.getConnection()) {
            conn.setAutoCommit(false);
            try {
                userDAO.create(conn, u);
                systemService.logAction(conn, admin.getId(), "ACCOUNT_CREATE", "user:" + u.getUsername(), "ROLE:" + u.getRole(), false);
                conn.commit();
                return u;
            } catch (Exception ex) {
                conn.rollback();
                throw ex;
            }
        }
    }

    public User updateAccountByAdmin(User actor, long userId, String fullName, String email, String phone,
                                     String role, String status, Long householdId) throws SQLException {
        User admin = SessionContext.requireRole(actor, SessionContext.ROLE_ADMIN);
        User target = userDAO.findById(userId);
        if (target == null) {
            throw new IllegalArgumentException("Không tìm thấy tài khoản #" + userId);
        }
        boolean wasActiveAdmin = SessionContext.ROLE_ADMIN.equalsIgnoreCase(target.getRole()) && "ACTIVE".equalsIgnoreCase(target.getStatus());
        boolean willRemainActiveAdmin = SessionContext.ROLE_ADMIN.equalsIgnoreCase(role) && "ACTIVE".equalsIgnoreCase(status);
        if (wasActiveAdmin && !willRemainActiveAdmin && userDAO.countActiveAdmins() <= 1) {
            throw new IllegalStateException("Không thể vô hiệu hóa hoặc hạ quyền quản trị viên hoạt động cuối cùng.");
        }

        target.setFullName(fullName != null && !fullName.isBlank() ? fullName.trim() : target.getFullName());
        target.setEmail(email);
        target.setPhone(phone);
        target.setRole(role);
        target.setStatus(status);
        target.setHouseholdId(householdId);
        if ("ACTIVE".equalsIgnoreCase(status)) {
            target.setFailedLoginAttempts(0);
        }

        try (Connection conn = DatabaseConnection.getConnection()) {
            conn.setAutoCommit(false);
            try {
                userDAO.updateByAdmin(conn, target);
                systemService.logAction(conn, admin.getId(), "ACCOUNT_UPDATE", "user:" + target.getUsername(), "STATUS:" + status + ",ROLE:" + role, false);
                conn.commit();
                return target;
            } catch (Exception ex) {
                conn.rollback();
                throw ex;
            }
        }
    }

    public String deactivateAccount(User actor, long userId) throws SQLException {
        User admin = SessionContext.requireRole(actor, SessionContext.ROLE_ADMIN);
        User target = userDAO.findById(userId);
        if (target == null) {
            throw new IllegalArgumentException("Không tìm thấy tài khoản #" + userId);
        }
        if (SessionContext.ROLE_ADMIN.equalsIgnoreCase(target.getRole())
                && "ACTIVE".equalsIgnoreCase(target.getStatus())
                && userDAO.countActiveAdmins() <= 1) {
            throw new IllegalStateException("Không thể vô hiệu hóa quản trị viên cuối cùng.");
        }
        boolean hasHistory = userDAO.hasActivityHistory(userId);
        try (Connection conn = DatabaseConnection.getConnection()) {
            conn.setAutoCommit(false);
            try {
                if (hasHistory) {
                    target.setStatus("DISABLED");
                    userDAO.updateByAdmin(conn, target);
                    systemService.logAction(conn, admin.getId(), "ACCOUNT_DISABLE", "user:" + target.getUsername(), "SOFT_DISABLED", false);
                    conn.commit();
                    return "DISABLED";
                } else {
                    userDAO.deletePhysical(conn, userId);
                    systemService.logAction(conn, admin.getId(), "ACCOUNT_DELETE", "user:" + target.getUsername(), "DELETED", false);
                    conn.commit();
                    return "DELETED";
                }
            } catch (Exception ex) {
                conn.rollback();
                throw ex;
            }
        }
    }
}
