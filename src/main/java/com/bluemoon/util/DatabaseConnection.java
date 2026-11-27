package com.bluemoon.util;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;

/**
 * Tiện ích quản lý kết nối Cơ sở dữ liệu MySQL (NFR-02, NFR-05).
 * Hỗ trợ cấu hình qua biến hệ thống/môi trường hoặc inject ConnectionSupplier khi kiểm thử.
 */
public class DatabaseConnection {
    @FunctionalInterface
    public interface ConnectionSupplier {
        Connection get() throws SQLException;
    }

    private static String url = resolveConfig("bluemoon.db.url", "BLUEMOON_DB_URL",
            "jdbc:mysql://localhost:3306/bluemoon_ams?useUnicode=true&characterEncoding=UTF-8&useSSL=true&allowPublicKeyRetrieval=true");
    private static String user = resolveConfig("bluemoon.db.user", "BLUEMOON_DB_USER", "root");
    private static String password = resolveConfig("bluemoon.db.password", "BLUEMOON_DB_PASSWORD", "");
    private static ConnectionSupplier customSupplier = null;

    private static String resolveConfig(String sysProp, String envVar, String defaultVal) {
        String p = System.getProperty(sysProp);
        if (p != null && !p.isBlank()) {
            return p;
        }
        String e = System.getenv(envVar);
        if (e != null && !e.isBlank()) {
            return e;
        }
        return defaultVal;
    }

    public static synchronized void configure(String newUrl, String newUser, String newPassword) {
        url = newUrl;
        user = newUser;
        password = newPassword != null ? newPassword : "";
        customSupplier = null;
    }

    public static synchronized void setConnectionSupplier(ConnectionSupplier supplier) {
        customSupplier = supplier;
    }

    public static synchronized void resetDefault() {
        customSupplier = null;
        url = resolveConfig("bluemoon.db.url", "BLUEMOON_DB_URL",
                "jdbc:mysql://localhost:3306/bluemoon_ams?useUnicode=true&characterEncoding=UTF-8&useSSL=true&allowPublicKeyRetrieval=true");
        user = resolveConfig("bluemoon.db.user", "BLUEMOON_DB_USER", "root");
        password = resolveConfig("bluemoon.db.password", "BLUEMOON_DB_PASSWORD", "");
    }

    public static Connection getConnection() throws SQLException {
        ConnectionSupplier supplier;
        synchronized (DatabaseConnection.class) {
            supplier = customSupplier;
        }
        if (supplier != null) {
            return supplier.get();
        }
        return DriverManager.getConnection(url, user, password);
    }

    public static String getCurrentUrl() {
        return url;
    }

    public static String getCurrentUser() {
        return user;
    }
}
