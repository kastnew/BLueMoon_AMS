package com.bluemoon;

import com.bluemoon.ui.LoginFrame;
import com.bluemoon.ui.UiUtil;
import javax.swing.SwingUtilities;

/**
 * Điểm khởi chạy chính của Hệ thống Quản lý và Thu phí Chung cư BlueMoon (v1.0 - 20 UC).
 * Kiến trúc phân tầng: UI -> Service -> DAO (MySQL).
 */
public class Main {
    public static void main(String[] args) {
        UiUtil.initLookAndFeel();
        SwingUtilities.invokeLater(() -> {
            LoginFrame loginFrame = new LoginFrame();
            loginFrame.setVisible(true);
        });
    }
}
