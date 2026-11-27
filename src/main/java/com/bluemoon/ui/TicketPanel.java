package com.bluemoon.ui;

import com.bluemoon.model.Ticket;
import com.bluemoon.model.User;
import com.bluemoon.service.TicketService;
import com.bluemoon.util.FormatUtil;
import com.bluemoon.util.SessionContext;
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
import javax.swing.JTextArea;
import javax.swing.JTextField;
import javax.swing.table.DefaultTableModel;

/**
 * Panel Gửi và Xử lý Yêu cầu / Phản ánh - Ticket (UC008, UC009).
 */
public class TicketPanel extends JPanel {
    private final User actor;
    private final TicketService ticketService = new TicketService();
    private final DefaultTableModel model = UiUtil.readOnlyModel("ID", "Loại", "Tiêu đề", "Nội dung", "ID Hộ", "Dữ liệu đề nghị", "Trạng thái", "Phản hồi", "Ngày gửi");
    private final JTable table = new JTable(model);

    public TicketPanel(User actor) {
        this.actor = actor;
        setLayout(new BorderLayout(8, 8));
        initUI();
        reload();
    }

    private void initUI() {
        JPanel top = new JPanel(new FlowLayout(FlowLayout.LEFT, 8, 6));
        JButton btnRefresh = new JButton("Tải lại");
        top.add(btnRefresh);
        if (SessionContext.isResident(actor)) {
            JButton btnSubmit = UiUtil.primaryButton("+ Gửi yêu cầu / phản ánh (UC008)");
            top.add(btnSubmit);
            btnSubmit.addActionListener(e -> submitTicket());
        }
        if (SessionContext.isAdmin(actor)) {
            JButton btnApprove = UiUtil.primaryButton("Chấp thuận (UC009)");
            JButton btnNeedInfo = new JButton("Yêu cầu bổ sung");
            JButton btnReject = new JButton("Từ chối");
            top.add(btnApprove); top.add(btnNeedInfo); top.add(btnReject);
            btnApprove.addActionListener(e -> processSelected("APPROVED"));
            btnNeedInfo.addActionListener(e -> processSelected("NEED_INFO"));
            btnReject.addActionListener(e -> processSelected("REJECTED"));
        }
        add(top, BorderLayout.NORTH);
        add(new JScrollPane(table), BorderLayout.CENTER);
        btnRefresh.addActionListener(e -> reload());
    }

    private void reload() {
        try {
            List<Ticket> list = ticketService.listTickets(actor, null, null, null);
            model.setRowCount(0);
            for (Ticket t : list) {
                model.addRow(new Object[]{t.getId(), t.getType(), t.getTitle(), t.getContent(), t.getHouseholdId(), t.getProposedData(), t.getStatus(), t.getResponse(), FormatUtil.formatInstant(t.getCreatedAt())});
            }
        } catch (Exception ex) {
            UiUtil.showError(this, ex);
        }
    }

    private void submitTicket() {
        JComboBox<String> fType = new JComboBox<>(new String[]{"SAI_PHI", "NHAN_KHAU", "HO_CAN_HO", "TAM_TRU_TAM_VANG", "KHAC"});
        JTextField fTitle = new JTextField();
        JTextArea fContent = new JTextArea(4, 24);
        JTextField fProposed = new JTextField();
        Object[] msg = {
            "Loại yêu cầu:", fType,
            "Tiêu đề:", fTitle,
            "Nội dung chi tiết:", new JScrollPane(fContent),
            new JLabel("Dữ liệu đề nghị (tùy chọn, VD: action=ADD_RESIDENT;fullName=...;dateOfBirth=2000-01-01):"),
            fProposed
        };
        if (JOptionPane.showConfirmDialog(this, msg, "Gửi yêu cầu / phản ánh (UC008)", JOptionPane.OK_CANCEL_OPTION) == JOptionPane.OK_OPTION) {
            try {
                ticketService.submitTicket(actor, actor.getHouseholdId(), (String) fType.getSelectedItem(), fTitle.getText(), fContent.getText(), fProposed.getText());
                reload();
            } catch (Exception ex) { UiUtil.showError(this, ex); }
        }
    }

    private void processSelected(String decision) {
        int r = table.getSelectedRow();
        if (r < 0) { UiUtil.showInfo(this, "Vui lòng chọn ticket cần xử lý."); return; }
        long id = Long.parseLong(model.getValueAt(r, 0).toString());
        String response = JOptionPane.showInputDialog(this, "Nhập phản hồi / lý do xử lý cho ticket #" + id + ":");
        if (response != null) {
            try {
                ticketService.processTicket(actor, id, decision, response);
                reload();
            } catch (Exception ex) { UiUtil.showError(this, ex); }
        }
    }
}
