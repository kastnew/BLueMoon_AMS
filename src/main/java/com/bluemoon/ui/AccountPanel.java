package com.bluemoon.ui;

import com.bluemoon.model.User;
import com.bluemoon.service.AuthService;
import java.awt.BorderLayout;
import java.awt.FlowLayout;
import java.util.List;
import javax.swing.JButton;
import javax.swing.JComboBox;
import javax.swing.JLabel;
import javax.swing.JOptionPane;
import javax.swing.JPanel;
import javax.swing.JScrollPane;
import javax.swing.JTable;
import javax.swing.JTextField;
import javax.swing.table.DefaultTableModel;

/**
 * Panel Quản trị tài khoản, Duyệt đăng ký & Phân quyền RBAC (UC001, UC004).
 */
public class AccountPanel extends JPanel {
    private final User actor;
    private final AuthService authService = new AuthService();
    private final DefaultTableModel model = UiUtil.readOnlyModel("ID", "Tên đăng nhập", "Họ tên", "Vai trò", "Trạng thái", "ID Hộ", "Số lần sai");
    private final JTable table = new JTable(model);
    private final JTextField txtSearch = new JTextField(16);
    private final JComboBox<String> cbStatus = new JComboBox<>(new String[]{"", "PENDING", "ACTIVE", "LOCKED", "DISABLED", "REJECTED"});

    public AccountPanel(User actor) {
        this.actor = actor;
        setLayout(new BorderLayout(8, 8));
        initUI();
        reload();
    }

    private void initUI() {
        JPanel top = new JPanel(new FlowLayout(FlowLayout.LEFT, 8, 6));
        top.add(new JLabel("Tìm kiếm:"));
        top.add(txtSearch);
        top.add(new JLabel("Trạng thái:"));
        top.add(cbStatus);
        JButton btnSearch = new JButton("Lọc");
        JButton btnAdd = UiUtil.primaryButton("Thêm tài khoản");
        JButton btnApprove = new JButton("Duyệt đăng ký");
        JButton btnReject = new JButton("Từ chối");
        JButton btnUnlock = new JButton("Mở khóa");
        JButton btnDisable = new JButton("Vô hiệu hóa / Xóa");
        top.add(btnSearch); top.add(btnAdd); top.add(btnApprove); top.add(btnReject); top.add(btnUnlock); top.add(btnDisable);
        add(top, BorderLayout.NORTH);
        add(new JScrollPane(table), BorderLayout.CENTER);

        btnSearch.addActionListener(e -> reload());
        btnAdd.addActionListener(e -> handleCreate());
        btnApprove.addActionListener(e -> handleApprove());
        btnReject.addActionListener(e -> handleReject());
        btnUnlock.addActionListener(e -> handleUnlock());
        btnDisable.addActionListener(e -> handleDeactivate());
    }

    private void reload() {
        try {
            List<User> list = authService.listAccounts(actor, txtSearch.getText(), null, (String) cbStatus.getSelectedItem());
            model.setRowCount(0);
            for (User u : list) {
                model.addRow(new Object[]{u.getId(), u.getUsername(), u.getFullName(), u.getRole(), u.getStatus(), u.getHouseholdId(), u.getFailedLoginAttempts()});
            }
        } catch (Exception ex) {
            UiUtil.showError(this, ex);
        }
    }

    private Long selectedUserId() {
        int r = table.getSelectedRow();
        return r < 0 ? null : Long.parseLong(model.getValueAt(r, 0).toString());
    }

    private void handleCreate() {
        JTextField fUser = new JTextField();
        JTextField fPass = new JTextField();
        JTextField fName = new JTextField();
        JComboBox<String> fRole = new JComboBox<>(new String[]{"ADMIN_BQT", "THU_QUY", "CU_DAN"});
        JTextField fHhId = new JTextField();
        Object[] msg = {"Tên đăng nhập:", fUser, "Mật khẩu (>=8 ký tự, chữ+số):", fPass, "Họ tên:", fName, "Vai trò:", fRole, "ID hộ (bắt buộc nếu CU_DAN):", fHhId};
        if (JOptionPane.showConfirmDialog(this, msg, "Tạo tài khoản mới (UC004)", JOptionPane.OK_CANCEL_OPTION) == JOptionPane.OK_OPTION) {
            try {
                Long hhId = fHhId.getText().isBlank() ? null : Long.parseLong(fHhId.getText().trim());
                authService.createAccountByAdmin(actor, fUser.getText(), fPass.getText(), fName.getText(), null, null, (String) fRole.getSelectedItem(), hhId);
                reload();
            } catch (Exception ex) {
                UiUtil.showError(this, ex);
            }
        }
    }

    private void handleApprove() {
        Long uid = selectedUserId();
        if (uid == null) { UiUtil.showInfo(this, "Vui lòng chọn tài khoản."); return; }
        JComboBox<String> fRole = new JComboBox<>(new String[]{"CU_DAN", "THU_QUY", "ADMIN_BQT"});
        JTextField fHhId = new JTextField();
        Object[] msg = {"Cấp vai trò:", fRole, "ID Hộ liên kết (nếu thay đổi):", fHhId};
        if (JOptionPane.showConfirmDialog(this, msg, "Phê duyệt tài khoản #" + uid, JOptionPane.OK_CANCEL_OPTION) == JOptionPane.OK_OPTION) {
            try {
                Long hhId = fHhId.getText().isBlank() ? null : Long.parseLong(fHhId.getText().trim());
                authService.approveRegistration(actor, uid, (String) fRole.getSelectedItem(), hhId);
                reload();
            } catch (Exception ex) {
                UiUtil.showError(this, ex);
            }
        }
    }

    private void handleReject() {
        Long uid = selectedUserId();
        if (uid == null) { UiUtil.showInfo(this, "Vui lòng chọn tài khoản."); return; }
        String reason = JOptionPane.showInputDialog(this, "Nhập lý do từ chối:");
        if (reason != null) {
            try {
                authService.rejectRegistration(actor, uid, reason);
                reload();
            } catch (Exception ex) {
                UiUtil.showError(this, ex);
            }
        }
    }

    private void handleUnlock() {
        Long uid = selectedUserId();
        if (uid == null) { UiUtil.showInfo(this, "Vui lòng chọn tài khoản."); return; }
        try {
            int r = table.getSelectedRow();
            String role = model.getValueAt(r, 3).toString();
            Object hhObj = model.getValueAt(r, 5);
            Long hhId = hhObj == null ? null : Long.parseLong(hhObj.toString());
            authService.updateAccountByAdmin(actor, uid, model.getValueAt(r, 2).toString(), null, null, role, "ACTIVE", hhId);
            reload();
        } catch (Exception ex) {
            UiUtil.showError(this, ex);
        }
    }

    private void handleDeactivate() {
        Long uid = selectedUserId();
        if (uid == null) { UiUtil.showInfo(this, "Vui lòng chọn tài khoản."); return; }
        try {
            String res = authService.deactivateAccount(actor, uid);
            UiUtil.showInfo(this, "Kết quả: " + res);
            reload();
        } catch (Exception ex) {
            UiUtil.showError(this, ex);
        }
    }
}
