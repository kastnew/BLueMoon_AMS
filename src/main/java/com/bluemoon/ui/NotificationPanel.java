package com.bluemoon.ui;

import com.bluemoon.model.Notification;
import com.bluemoon.model.User;
import com.bluemoon.service.NotificationService;
import com.bluemoon.util.FormatUtil;
import com.bluemoon.util.SessionContext;
import java.awt.BorderLayout;
import java.awt.FlowLayout;
import java.util.List;
import javax.swing.JButton;
import javax.swing.JComboBox;
import javax.swing.JOptionPane;
import javax.swing.JPanel;
import javax.swing.JScrollPane;
import javax.swing.JTable;
import javax.swing.JTextArea;
import javax.swing.JTextField;
import javax.swing.table.DefaultTableModel;

/**
 * Panel Quản lý và Xem Thông báo, Nội quy chung cư (UC017, UC018).
 */
public class NotificationPanel extends JPanel {
    private final User actor;
    private final NotificationService service = new NotificationService();
    private final DefaultTableModel model = UiUtil.readOnlyModel("ID", "Tiêu đề", "Loại", "Nhóm nhận", "Trạng thái", "Thời gian", "Nội dung");
    private final JTable table = new JTable(model);

    public NotificationPanel(User actor) {
        this.actor = actor;
        setLayout(new BorderLayout(8, 8));
        initUI();
        reload();
    }

    private void initUI() {
        JPanel top = new JPanel(new FlowLayout(FlowLayout.LEFT, 8, 6));
        JButton btnRefresh = new JButton("Tải lại");
        JButton btnRead = new JButton("Xem chi tiết (UC018)");
        top.add(btnRefresh);
        top.add(btnRead);
        if (SessionContext.isAdmin(actor)) {
            JButton btnPublish = UiUtil.primaryButton("+ Phát hành thông báo/nội quy (UC017)");
            JButton btnRevoke = new JButton("Thu hồi");
            top.add(btnPublish);
            top.add(btnRevoke);
            btnPublish.addActionListener(e -> publish());
            btnRevoke.addActionListener(e -> revoke());
        }
        add(top, BorderLayout.NORTH);
        add(new JScrollPane(table), BorderLayout.CENTER);
        btnRefresh.addActionListener(e -> reload());
        btnRead.addActionListener(e -> readDetail());
    }

    private void reload() {
        try {
            List<Notification> list = SessionContext.isAdmin(actor)
                    ? service.listAllForAdmin(actor)
                    : service.listMyNotifications(actor, null);
            model.setRowCount(0);
            for (Notification n : list) {
                model.addRow(new Object[]{n.getId(), n.getTitle(), n.getType(), n.getTargetGroup(), n.getStatus(), FormatUtil.formatInstant(n.getCreatedAt()), n.getContent()});
            }
        } catch (Exception ex) { UiUtil.showError(this, ex); }
    }

    private void publish() {
        JTextField fTitle = new JTextField();
        JComboBox<String> fType = new JComboBox<>(new String[]{"THONG_BAO", "NOI_QUY"});
        JComboBox<String> fTarget = new JComboBox<>(new String[]{"ALL", "CU_DAN", "THU_QUY", "ADMIN_BQT"});
        JTextArea fContent = new JTextArea(5, 26);
        Object[] msg = {"Tiêu đề:", fTitle, "Loại:", fType, "Nhóm nhận:", fTarget, "Nội dung:", new JScrollPane(fContent)};
        if (JOptionPane.showConfirmDialog(this, msg, "Phát hành thông báo / nội quy (UC017)", JOptionPane.OK_CANCEL_OPTION) == JOptionPane.OK_OPTION) {
            try {
                service.publishNotification(actor, fTitle.getText(), fContent.getText(), (String) fType.getSelectedItem(), (String) fTarget.getSelectedItem(), true);
                reload();
            } catch (Exception ex) { UiUtil.showError(this, ex); }
        }
    }

    private void revoke() {
        int r = table.getSelectedRow();
        if (r < 0) { UiUtil.showInfo(this, "Vui lòng chọn thông báo."); return; }
        long id = Long.parseLong(model.getValueAt(r, 0).toString());
        try {
            service.revokeNotification(actor, id);
            reload();
        } catch (Exception ex) { UiUtil.showError(this, ex); }
    }

    private void readDetail() {
        int r = table.getSelectedRow();
        if (r < 0) { UiUtil.showInfo(this, "Vui lòng chọn thông báo để xem."); return; }
        long id = Long.parseLong(model.getValueAt(r, 0).toString());
        try {
            Notification n = SessionContext.isAdmin(actor)
                    ? new Notification() {{ setTitle(model.getValueAt(r, 1).toString()); setContent(model.getValueAt(r, 6).toString()); }}
                    : service.readNotification(actor, id);
            UiUtil.showInfo(this, n.getTitle() + "\n\n" + n.getContent());
        } catch (Exception ex) { UiUtil.showError(this, ex); }
    }
}
