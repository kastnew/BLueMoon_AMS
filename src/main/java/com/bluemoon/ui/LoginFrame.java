package com.bluemoon.ui;

import com.bluemoon.model.User;
import com.bluemoon.service.AuthService;
import com.bluemoon.util.DatabaseConnection;
import java.awt.BorderLayout;
import java.awt.FlowLayout;
import java.awt.GridBagConstraints;
import java.awt.GridBagLayout;
import java.awt.Insets;
import javax.swing.BorderFactory;
import javax.swing.JButton;
import javax.swing.JDialog;
import javax.swing.JFrame;
import javax.swing.JLabel;
import javax.swing.JPanel;
import javax.swing.JPasswordField;
import javax.swing.JTextField;

/**
 * Màn hình Đăng nhập, Đăng ký tài khoản & Cấu hình kết nối MySQL (UC001, UC002).
 */
public class LoginFrame extends JFrame {
    private final AuthService authService = new AuthService();
    private final JTextField txtUsername = new JTextField(22);
    private final JPasswordField txtPassword = new JPasswordField(22);

    public LoginFrame() {
        setTitle("BlueMoon AMS v1.0 - Đăng nhập hệ thống");
        setDefaultCloseOperation(JFrame.EXIT_ON_CLOSE);
        setSize(480, 320);
        setLocationRelativeTo(null);
        setResizable(false);
        initUI();
    }

    private void initUI() {
        JPanel root = new JPanel(new BorderLayout(10, 10));
        root.setBorder(BorderFactory.createEmptyBorder(16, 20, 16, 20));

        JLabel header = new JLabel("HỆ THỐNG QUẢN LÝ CHUNG CƯ BLUEMOON v1.0", JLabel.CENTER);
        header.setFont(UiUtil.TITLE_FONT);
        header.setForeground(UiUtil.PRIMARY_COLOR);
        root.add(header, BorderLayout.NORTH);

        JPanel form = new JPanel(new GridBagLayout());
        GridBagConstraints gbc = new GridBagConstraints();
        gbc.insets = new Insets(6, 6, 6, 6);
        gbc.fill = GridBagConstraints.HORIZONTAL;

        gbc.gridx = 0; gbc.gridy = 0;
        form.add(new JLabel("Tên đăng nhập:"), gbc);
        gbc.gridx = 1;
        form.add(txtUsername, gbc);

        gbc.gridx = 0; gbc.gridy = 1;
        form.add(new JLabel("Mật khẩu:"), gbc);
        gbc.gridx = 1;
        form.add(txtPassword, gbc);

        root.add(form, BorderLayout.CENTER);

        JPanel actions = new JPanel(new FlowLayout(FlowLayout.CENTER, 10, 4));
        JButton btnLogin = UiUtil.primaryButton("Đăng nhập");
        JButton btnRegister = new JButton("Đăng ký tài khoản");
        JButton btnDbConfig = new JButton("Cấu hình CSDL");
        actions.add(btnLogin);
        actions.add(btnRegister);
        actions.add(btnDbConfig);
        root.add(actions, BorderLayout.SOUTH);

        btnLogin.addActionListener(e -> handleLogin());
        txtPassword.addActionListener(e -> handleLogin());
        btnRegister.addActionListener(e -> openRegisterDialog());
        btnDbConfig.addActionListener(e -> openDbConfigDialog());

        setContentPane(root);
    }

    private void handleLogin() {
        try {
            User user = authService.login(txtUsername.getText(), new String(txtPassword.getPassword()));
            MainDashboardFrame dashboard = new MainDashboardFrame(user);
            dashboard.setVisible(true);
            dispose();
        } catch (Exception ex) {
            UiUtil.showError(this, ex);
        }
    }

    private void openRegisterDialog() {
        JDialog dlg = new JDialog(this, "Đăng ký tài khoản mới (UC001)", true);
        dlg.setSize(450, 360);
        dlg.setLocationRelativeTo(this);

        JPanel panel = new JPanel(new GridBagLayout());
        panel.setBorder(BorderFactory.createEmptyBorder(12, 16, 12, 16));
        GridBagConstraints gbc = new GridBagConstraints();
        gbc.insets = new Insets(5, 5, 5, 5);
        gbc.fill = GridBagConstraints.HORIZONTAL;

        JTextField fUser = new JTextField(20);
        JPasswordField fPass = new JPasswordField(20);
        JPasswordField fConfirm = new JPasswordField(20);
        JTextField fName = new JTextField(20);
        JTextField fEmail = new JTextField(20);
        JTextField fPhone = new JTextField(20);
        JTextField fHhCode = new JTextField(20);

        String[] labels = {"Tên đăng nhập *:", "Mật khẩu *:", "Xác nhận mật khẩu *:", "Họ tên *:", "Email:", "Số điện thoại:", "Mã hộ (nếu là cư dân):"};
        javax.swing.JComponent[] fields = {fUser, fPass, fConfirm, fName, fEmail, fPhone, fHhCode};
        for (int i = 0; i < labels.length; i++) {
            gbc.gridx = 0; gbc.gridy = i;
            panel.add(new JLabel(labels[i]), gbc);
            gbc.gridx = 1;
            panel.add(fields[i], gbc);
        }

        JButton btnSubmit = UiUtil.primaryButton("Gửi yêu cầu đăng ký");
        gbc.gridx = 0; gbc.gridy = labels.length; gbc.gridwidth = 2;
        panel.add(btnSubmit, gbc);

        btnSubmit.addActionListener(ev -> {
            try {
                User created = authService.registerAccount(
                        fUser.getText(),
                        new String(fPass.getPassword()),
                        new String(fConfirm.getPassword()),
                        fName.getText(),
                        fEmail.getText(),
                        fPhone.getText(),
                        fHhCode.getText()
                );
                UiUtil.showInfo(dlg, "Đã gửi đăng ký tài khoản #" + created.getId() + " (" + created.getUsername() + "). Trạng thái: Chờ BQT phê duyệt.");
                dlg.dispose();
            } catch (Exception ex) {
                UiUtil.showError(dlg, ex);
            }
        });

        dlg.setContentPane(panel);
        dlg.setVisible(true);
    }

    private void openDbConfigDialog() {
        JDialog dlg = new JDialog(this, "Cấu hình kết nối MySQL", true);
        dlg.setSize(520, 220);
        dlg.setLocationRelativeTo(this);
        JPanel panel = new JPanel(new GridBagLayout());
        panel.setBorder(BorderFactory.createEmptyBorder(12, 16, 12, 16));
        GridBagConstraints gbc = new GridBagConstraints();
        gbc.insets = new Insets(5, 5, 5, 5);
        gbc.fill = GridBagConstraints.HORIZONTAL;

        JTextField fUrl = new JTextField(DatabaseConnection.getCurrentUrl(), 30);
        JTextField fUser = new JTextField(DatabaseConnection.getCurrentUser(), 20);
        JPasswordField fPass = new JPasswordField(20);

        gbc.gridx = 0; gbc.gridy = 0; panel.add(new JLabel("JDBC URL:"), gbc);
        gbc.gridx = 1; panel.add(fUrl, gbc);
        gbc.gridx = 0; gbc.gridy = 1; panel.add(new JLabel("DB User:"), gbc);
        gbc.gridx = 1; panel.add(fUser, gbc);
        gbc.gridx = 0; gbc.gridy = 2; panel.add(new JLabel("DB Password:"), gbc);
        gbc.gridx = 1; panel.add(fPass, gbc);

        JButton btnSave = UiUtil.primaryButton("Lưu cấu hình");
        gbc.gridx = 0; gbc.gridy = 3; gbc.gridwidth = 2;
        panel.add(btnSave, gbc);
        btnSave.addActionListener(e -> {
            DatabaseConnection.configure(fUrl.getText().trim(), fUser.getText().trim(), new String(fPass.getPassword()));
            UiUtil.showInfo(dlg, "Đã cập nhật cấu hình kết nối CSDL.");
            dlg.dispose();
        });
        dlg.setContentPane(panel);
        dlg.setVisible(true);
    }
}
