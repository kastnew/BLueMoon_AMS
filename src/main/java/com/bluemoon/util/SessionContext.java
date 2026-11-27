package com.bluemoon.util;

import com.bluemoon.model.User;
import java.util.Arrays;

/**
 * Quản lý phiên đăng nhập hiện tại và kiểm tra phân quyền RBAC (UC002 - UC020).
 */
public class SessionContext {
    public static final String ROLE_ADMIN = "ADMIN_BQT";
    public static final String ROLE_TREASURER = "THU_QUY";
    public static final String ROLE_RESIDENT = "CU_DAN";

    private static User currentUser;

    public static void setCurrentUser(User user) {
        currentUser = user;
    }

    public static User getCurrentUser() {
        return currentUser;
    }

    public static void clear() {
        currentUser = null;
    }

    public static User requireActiveUser(User actor) {
        User effective = actor != null ? actor : currentUser;
        if (effective == null) {
            throw new SecurityException("Phiên đăng nhập không hợp lệ hoặc đã hết hạn. Vui lòng đăng nhập lại.");
        }
        if (!"ACTIVE".equalsIgnoreCase(effective.getStatus())) {
            throw new SecurityException("Tài khoản không ở trạng thái hoạt động.");
        }
        return effective;
    }

    public static User requireRole(User actor, String... allowedRoles) {
        User effective = requireActiveUser(actor);
        for (String role : allowedRoles) {
            if (role.equalsIgnoreCase(effective.getRole())) {
                return effective;
            }
        }
        throw new SecurityException("Bạn không có quyền thực hiện thao tác này. Vai trò yêu cầu: " + Arrays.toString(allowedRoles));
    }

    public static boolean isAdmin(User user) {
        return user != null && ROLE_ADMIN.equalsIgnoreCase(user.getRole());
    }

    public static boolean isTreasurer(User user) {
        return user != null && ROLE_TREASURER.equalsIgnoreCase(user.getRole());
    }

    public static boolean isResident(User user) {
        return user != null && ROLE_RESIDENT.equalsIgnoreCase(user.getRole());
    }
}
