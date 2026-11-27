package com.bluemoon.ui;

import com.bluemoon.model.User;
import com.bluemoon.service.AuthService;
import com.bluemoon.util.SessionContext;
import java.awt.BorderLayout;
import java.awt.Color;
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
import javax.swing.JTabbedPane;
import javax.swing.JTextField;

/**
 * Cửa sổ chính phân quyền RBAC động theo vai trò (ADMIN_BQT, THU_QUY, CU_DAN).
 */
public class MainDashboardFrame extends JFrame {
    private final User currentUser;
    private final AuthService authService = new AuthService();

    public MainDashboardFrame(User user) {
        this.currentUser = user;
        setTitle("BlueMoon AMS v1.0 - Xin chào " + user.getFullName() + " [" + user.getRole() + "]");
        setDefaultCloseOperation(JFrame.EXIT_ON_CLOSE);
        setSize(1200, 760);
        setLocationRelativeTo(null);
        initUI();
    }

    private void initUI() {
        JPanel root = new JPanel(new BorderLayout(8, 8));
        root.setBorder(BorderFactory.createEmptyBorder(8, 10, 8, 10));

        // Header bar
        JPanel topBar = new JPanel(new BorderLayout());
        topBar.setBackground(new Color(232, 240, 247));
        topBar.setBorder(BorderFactory.createEmptyBorder(8, 12, 8, 12));

        JLabel lblUser = new JLabel("Tài khoản: " + currentUser.getFullName() + " (" + currentUser.getUsername() + ") | Vai trò: " + currentUser.getRole());
        lblUser.setFont(UiUtil.BOLD_FONT);
        lblUser.setForeground(UiUtil.PRIMARY_COLOR);
        topBar.add(lblUser, BorderLayout.WEST);

        JPanel topActions = new JPanel(new FlowLayout(FlowLayout.RIGHT, 8, 0));
        topActions.setOpaque(false);
        JButton btnProfile = new JButton("Hồ sơ & Đổi mật khẩu (UC003)");
        JButton btnLogout = new JButton("Đăng xuất (UC002)");
        topActions.add(btnProfile);
        topActions.add(btnLogout);
        topBar.add(topActions, BorderLayout.EAST);
        root.add(topBar, BorderLayout.NORTH);

        // RBAC Tabs
        JTabbedPane tabs = new JTabbedPane();
        tabs.addTab("Hộ gia đình & Nhân khẩu", new HouseholdPanel(currentUser));
        tabs.addTab("Thu phí & Công nợ", new BillingPanel(currentUser));
        if (SessionContext.isAdmin(currentUser) || SessionContext.isResident(currentUser)) {
            tabs.addTab("Yêu cầu / Phản ánh (Ticket)", new TicketPanel(currentUser));
        }
        tabs.addTab("Thông báo & Nội quy", new NotificationPanel(currentUser));
        if (SessionContext.isAdmin(currentUser) || SessionContext.isTreasurer(currentUser)) {
            tabs.addTab("Thống kê & Báo cáo", new ReportPanel(currentUser));
        }
        if (SessionContext.isAdmin(currentUser)) {
            tabs.addTab("Tài khoản & Phân quyền", new AccountPanel(currentUser));
            tabs.addTab("Nhật ký & Sao lưu", new SystemPanel(currentUser));
        }
        root.add(tabs, BorderLayout.CENTER);

        btnProfile.addActionListener(e -> openProfileDialog(lblUser));
        btnLogout.addActionListener(e -> {
            authService.logout(currentUser);
            new LoginFrame().setVisible(true);
            dispose();
        });

        setContentPane(root);
    }

    private void openProfileDialog(JLabel lblHeader) {
        JDialog dlg = new JDialog(this, "Hồ sơ cá nhân & Đổi mật khẩu (UC003)", true);
        dlg.setSize(460, 360);
        dlg.setLocationRelativeTo(this);
        JPanel p = new JPanel(new GridBagLayout());
        p.setBorder(BorderFactory.createEmptyBorder(12, 16, 12, 16));
        GridBagConstraints gbc = new GridBagConstraints();
        gbc.insets = new Insets(5, 5, 5, 5);
        gbc.fill = GridBagConstraints.HORIZONTAL;

        JTextField fName = new JTextField(currentUser.getFullName(), 20);
        JTextField fEmail = new JTextField(currentUser.getEmail() != null ? currentUser.getEmail() : "", 20);
        JTextField fPhone = new JTextField(currentUser.getPhone() != null ? currentUser.getPhone() : "", 20);
        JButton btnSaveProfile = UiUtil.primaryButton("Cập nhật hồ sơ");

        gbc.gridx = 0; gbc.gridy = 0; p.add(new JLabel("Họ tên:"), gbc);
        gbc.gridx = 1; p.add(fName, gbc);
        gbc.gridx = 0; gbc.gridy = 1; p.add(new JLabel("Email:"), gbc);
        gbc.gridx = 1; p.add(fEmail, gbc);
        gbc.gridx = 0; gbc.gridy = 2; p.add(new JLabel("Số điện thoại:"), gbc);
        gbc.gridx = 1; p.add(fPhone, gbc);
        gbc.gridx = 0; gbc.gridy = 3; gbc.gridwidth = 2; p.add(btnSaveProfile, gbc);

        JPasswordField fOld = new JPasswordField(20);
        JPasswordField fNew = new JPasswordField(20);
        JPasswordField fConfirm = new JPasswordField(20);
        JButton btnChangePass = new JButton("Đổi mật khẩu");
        gbc.gridwidth = 1;
        gbc.gridx = 0; gbc.gridy = 4; p.add(new JLabel("Mật khẩu hiện tại:"), gbc);
        gbc.gridx = 1; p.add(fOld, gbc);
        gbc.gridx = 0; gbc.gridy = 5; p.add(new JLabel("Mật khẩu mới:"), gbc);
        gbc.gridx = 1; p.add(fNew, gbc);
        gbc.gridx = 0; gbc.gridy = 6; p.add(new JLabel("Xác nhận mật khẩu:"), gbc);
        gbc.gridx = 1; p.add(fConfirm, gbc);
        gbc.gridx = 0; gbc.gridy = 7; gbc.gridwidth = 2; p.add(btnChangePass, gbc);

        btnSaveProfile.addActionListener(e -> {
            try {
                User updated = authService.updateMyProfile(currentUser, fName.getText(), fEmail.getText(), fPhone.getText());
                currentUser.setFullName(updated.getFullName());
                currentUser.setEmail(updated.getEmail());
                currentUser.setPhone(updated.getPhone());
                lblHeader.setText("Tài khoản: " + currentUser.getFullName() + " (" + currentUser.getUsername() + ") | Vai trò: " + currentUser.getRole());
                UiUtil.showInfo(dlg, "Đã cập nhật hồ sơ cá nhân.");
            } catch (Exception ex) {
                UiUtil.showError(dlg, ex);
            }
        });

        btnChangePass.addActionListener(e -> {
            try {
                authService.changePassword(currentUser, new String(fOld.getPassword()), new String(fNew.getPassword()), new String(fConfirm.getPassword()));
                UiUtil.showInfo(dlg, "Đổi mật khẩu thành công.");
                fOld.setText(""); fNew.setText(""); fConfirm.setText("");
            } catch (Exception ex) {
                UiUtil.showError(dlg, ex);
            }
        });

        dlg.setContentPane(p);
        dlg.setVisible(true);
    }
}
