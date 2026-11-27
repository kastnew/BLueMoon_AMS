package com.bluemoon.util;

import org.mindrot.jbcrypt.BCrypt;

/**
 * Tiện ích băm, kiểm tra mật khẩu bằng BCrypt và kiểm tra chính sách mật khẩu (NFR-02).
 */
public class PasswordHasher {
    public static String hash(String plainPassword) {
        return BCrypt.hashpw(plainPassword, BCrypt.gensalt(12));
    }

    public static boolean verify(String plainPassword, String hashedPassword) {
        if (plainPassword == null || hashedPassword == null || hashedPassword.isBlank()) {
            return false;
        }
        try {
            return BCrypt.checkpw(plainPassword, hashedPassword);
        } catch (IllegalArgumentException ex) {
            return false;
        }
    }

    /**
     * Chính sách mật khẩu: tối thiểu 8 ký tự, gồm cả chữ cái và chữ số.
     */
    public static void validatePasswordPolicy(String password) {
        if (password == null || password.length() < 8) {
            throw new IllegalArgumentException("Mật khẩu phải có tối thiểu 8 ký tự.");
        }
        boolean hasLetter = false;
        boolean hasDigit = false;
        for (char c : password.toCharArray()) {
            if (Character.isLetter(c)) hasLetter = true;
            if (Character.isDigit(c)) hasDigit = true;
        }
        if (!hasLetter || !hasDigit) {
            throw new IllegalArgumentException("Mật khẩu phải bao gồm cả chữ cái và chữ số.");
        }
    }
}
