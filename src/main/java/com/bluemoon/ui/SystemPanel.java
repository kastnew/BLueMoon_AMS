package com.bluemoon.ui;

import com.bluemoon.model.AuditLog;
import com.bluemoon.model.BackupRecord;
import com.bluemoon.model.User;
import com.bluemoon.service.SystemService;
import com.bluemoon.util.FormatUtil;
import java.awt.BorderLayout;
import java.awt.FlowLayout;
import java.nio.file.Path;
import java.util.List;
import javax.swing.JButton;
import javax.swing.JCheckBox;
import javax.swing.JOptionPane;
import javax.swing.JPanel;
import javax.swing.JScrollPane;
import javax.swing.JTabbedPane;
import javax.swing.JTable;
import javax.swing.table.DefaultTableModel;

/**
 * Panel Tra cứu Nhật ký hoạt động, Cảnh báo & Sao lưu/Phục hồi (UC019, UC020).
 */
public class SystemPanel extends JPanel {
    private final User actor;
    private final SystemService systemService = new SystemService();
    private final DefaultTableModel logModel = UiUtil.readOnlyModel("ID", "User ID", "Hành động", "Đối tượng", "Kết quả", "Cảnh báo", "Thời gian");
    private final DefaultTableModel backupModel = UiUtil.readOnlyModel("ID", "Tệp sao lưu", "Loại", "Trạng thái", "Người tạo", "Thời gian");
    private final JTable logTable = new JTable(logModel);
    private final JTable backupTable = new JTable(backupModel);
    private final JCheckBox chkAlertsOnly = new JCheckBox("Chỉ hiện cảnh báo");

    public SystemPanel(User actor) {
        this.actor = actor;
        setLayout(new BorderLayout(8, 8));
        initUI();
        reload();
    }

    private void initUI() {
        JPanel top = new JPanel(new FlowLayout(FlowLayout.LEFT, 8, 6));
        top.add(chkAlertsOnly);
        JButton btnRefresh = new JButton("Tải lại");
        JButton btnHandleAlert = new JButton("Xử lý cảnh báo (UC019)");
        JButton btnBackup = UiUtil.primaryButton("Sao lưu ngay (UC020)");
        JButton btnVerify = new JButton("Kiểm tra bản sao");
        JButton btnRestore = new JButton("Phục hồi dữ liệu");
        top.add(btnRefresh); top.add(btnHandleAlert); top.add(btnBackup); top.add(btnVerify); top.add(btnRestore);
        add(top, BorderLayout.NORTH);

        JTabbedPane tabs = new JTabbedPane();
        tabs.addTab("Nhật ký hoạt động & Cảnh báo (UC019)", new JScrollPane(logTable));
        tabs.addTab("Sao lưu & Phục hồi (UC020)", new JScrollPane(backupTable));
        add(tabs, BorderLayout.CENTER);

        btnRefresh.addActionListener(e -> reload());
        chkAlertsOnly.addActionListener(e -> reload());
        btnHandleAlert.addActionListener(e -> handleAlert());
        btnBackup.addActionListener(e -> createBackup());
        btnVerify.addActionListener(e -> verifyBackup());
        btnRestore.addActionListener(e -> restoreBackup());
    }

    private void reload() {
        try {
            List<AuditLog> logs = systemService.searchAuditLogs(actor, null, null, null, null, chkAlertsOnly.isSelected());
            logModel.setRowCount(0);
            for (AuditLog l : logs) {
                logModel.addRow(new Object[]{l.getId(), l.getUserId(), l.getAction(), l.getTarget(), l.getResult(), l.isAlert() ? "CẢNH BÁO" : "", FormatUtil.formatInstant(l.getCreatedAt())});
            }
            List<BackupRecord> backups = systemService.listBackups(actor);
            backupModel.setRowCount(0);
            for (BackupRecord b : backups) {
                backupModel.addRow(new Object[]{b.getId(), b.getFileName(), b.getType(), b.getStatus(), b.getCreatedBy(), FormatUtil.formatInstant(b.getCreatedAt())});
            }
        } catch (Exception ex) { UiUtil.showError(this, ex); }
    }

    private void handleAlert() {
        int r = logTable.getSelectedRow();
        if (r < 0) { UiUtil.showInfo(this, "Vui lòng chọn dòng cảnh báo."); return; }
        long id = Long.parseLong(logModel.getValueAt(r, 0).toString());
        String note = JOptionPane.showInputDialog(this, "Ghi nhận kết quả xử lý cảnh báo #" + id + ":");
        if (note != null && !note.isBlank()) {
            try {
                systemService.recordAlertHandling(actor, id, note);
                reload();
            } catch (Exception ex) { UiUtil.showError(this, ex); }
        }
    }

    private void createBackup() {
        try {
            BackupRecord rec = systemService.createBackup(actor, Path.of("backups"), "MANUAL");
            UiUtil.showInfo(this, "Đã tạo bản sao lưu #" + rec.getId() + ":\n" + rec.getFileName());
            reload();
        } catch (Exception ex) { UiUtil.showError(this, ex); }
    }

    private void verifyBackup() {
        int r = backupTable.getSelectedRow();
        if (r < 0) { UiUtil.showInfo(this, "Vui lòng chọn bản sao lưu."); return; }
        long id = Long.parseLong(backupModel.getValueAt(r, 0).toString());
        try {
            boolean ok = systemService.verifyBackup(actor, id);
            UiUtil.showInfo(this, ok ? "Bản sao lưu #" + id + " HỢP LỆ." : "Bản sao lưu #" + id + " BỊ HỎNG!");
            reload();
        } catch (Exception ex) { UiUtil.showError(this, ex); }
    }

    private void restoreBackup() {
        int r = backupTable.getSelectedRow();
        if (r < 0) { UiUtil.showInfo(this, "Vui lòng chọn bản sao lưu cần phục hồi."); return; }
        long id = Long.parseLong(backupModel.getValueAt(r, 0).toString());
        if (JOptionPane.showConfirmDialog(this, "Phục hồi toàn bộ dữ liệu từ bản sao #" + id + "?", "Xác nhận phục hồi (UC020)", JOptionPane.YES_NO_OPTION) == JOptionPane.YES_OPTION) {
            try {
                systemService.restoreBackup(actor, id);
                UiUtil.showInfo(this, "Phục hồi dữ liệu thành công từ bản sao #" + id);
                reload();
            } catch (Exception ex) { UiUtil.showError(this, ex); }
        }
    }
}
