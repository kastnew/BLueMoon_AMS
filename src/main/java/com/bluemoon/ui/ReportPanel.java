package com.bluemoon.ui;

import com.bluemoon.model.User;
import com.bluemoon.service.ReportService;
import com.bluemoon.util.FormatUtil;
import com.bluemoon.util.SessionContext;
import java.awt.BorderLayout;
import java.awt.FlowLayout;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.YearMonth;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import javax.swing.JButton;
import javax.swing.JComboBox;
import javax.swing.JFileChooser;
import javax.swing.JLabel;
import javax.swing.JPanel;
import javax.swing.JScrollPane;
import javax.swing.JTable;
import javax.swing.JTextArea;
import javax.swing.JTextField;
import javax.swing.table.DefaultTableModel;

/**
 * Panel Thống kê Tài chính & Xuất Báo cáo Hành chính (UC016).
 */
public class ReportPanel extends JPanel {
    private final User actor;
    private final ReportService reportService = new ReportService();
    private final DefaultTableModel model = UiUtil.readOnlyModel("Mã/STT", "Họ tên / Hạng mục", "Ngày sinh / Giá trị", "Giới tính", "Trạng thái", "Ghi chú");
    private final JTable table = new JTable(model);
    private final JTextArea txtSummary = new JTextArea(4, 60);
    private final JTextField txtMonthOrDate = new JTextField(YearMonth.now().toString(), 12);
    private final JComboBox<String> cbReportType = new JComboBox<>(new String[]{"TAI_CHINH", "CU_TRI", "TAM_TRU_TAM_VANG", "SU_KIEN_TIEM_PHONG"});

    public ReportPanel(User actor) {
        this.actor = actor;
        setLayout(new BorderLayout(8, 8));
        initUI();
    }

    private void initUI() {
        JPanel top = new JPanel(new FlowLayout(FlowLayout.LEFT, 8, 6));
        top.add(new JLabel("Loại báo cáo:"));
        top.add(cbReportType);
        top.add(new JLabel("Kỳ (YYYY-MM) / Ngày (yyyy-MM-dd):"));
        top.add(txtMonthOrDate);
        JButton btnView = UiUtil.primaryButton("Xem trước báo cáo");
        JButton btnExport = new JButton("Xuất CSV");
        top.add(btnView);
        top.add(btnExport);
        add(top, BorderLayout.NORTH);

        txtSummary.setEditable(false);
        add(new JScrollPane(table), BorderLayout.CENTER);
        add(new JScrollPane(txtSummary), BorderLayout.SOUTH);

        btnView.addActionListener(e -> previewReport());
        btnExport.addActionListener(e -> exportReport());
    }

    private void previewReport() {
        try {
            String type = (String) cbReportType.getSelectedItem();
            model.setRowCount(0);
            if ("TAI_CHINH".equals(type)) {
                ReportService.FinancialReport rep = reportService.generateFinancialReport(actor, txtMonthOrDate.getText().trim());
                model.addRow(new Object[]{"BB-1", "Phí bắt buộc phải thu kỳ " + rep.billingMonth, FormatUtil.formatVnd(rep.mandatoryReceivable) + " đ", "-", "-", "Bắt buộc"});
                model.addRow(new Object[]{"BB-2", "Phí bắt buộc đã thực thu", FormatUtil.formatVnd(rep.mandatoryCollected) + " đ", "-", "-", "Đã xác nhận"});
                model.addRow(new Object[]{"BB-3", "Phí bắt buộc còn nợ", FormatUtil.formatVnd(rep.mandatoryRemaining) + " đ", "-", "-", "Công nợ"});
                for (Map.Entry<String, BigDecimal> e : rep.voluntaryByFund.entrySet()) {
                    model.addRow(new Object[]{"TN", e.getKey(), FormatUtil.formatVnd(e.getValue()) + " đ", "-", "Tự nguyện", "Tổng thu quỹ"});
                }
                txtSummary.setText("Tổng thu quỹ tự nguyện: " + FormatUtil.formatVnd(rep.voluntaryCollected) + " đ\nChi quỹ: " + rep.expenseStatusNote);
            } else {
                if (!SessionContext.isAdmin(actor)) {
                    reportService.generateAdminReport(actor, type, LocalDate.now());
                    return;
                }
                LocalDate refDate = LocalDate.parse(txtMonthOrDate.getText().trim());
                List<ReportService.AdminReportRow> rows = reportService.generateAdminReport(actor, type, refDate);
                for (ReportService.AdminReportRow r : rows) {
                    model.addRow(new Object[]{r.residentId, r.fullName, FormatUtil.formatDate(r.dateOfBirth), r.gender, r.status, r.note});
                }
                txtSummary.setText("Báo cáo hành chính [" + type + "] tại ngày " + FormatUtil.formatDate(refDate) + ": Tổng số " + rows.size() + " bản ghi.");
            }
        } catch (Exception ex) {
            UiUtil.showError(this, ex);
        }
    }

    private void exportReport() {
        if (model.getRowCount() == 0) {
            UiUtil.showInfo(this, "Vui lòng xem trước báo cáo trước khi xuất.");
            return;
        }
        JFileChooser fc = new JFileChooser();
        if (fc.showSaveDialog(this) == JFileChooser.APPROVE_OPTION) {
            try {
                List<String> headers = new ArrayList<>();
                for (int c = 0; c < model.getColumnCount(); c++) headers.add(model.getColumnName(c));
                List<List<String>> rows = new ArrayList<>();
                for (int r = 0; r < model.getRowCount(); r++) {
                    List<String> row = new ArrayList<>();
                    for (int c = 0; c < model.getColumnCount(); c++) {
                        Object v = model.getValueAt(r, c);
                        row.add(v != null ? v.toString() : "");
                    }
                    rows.add(row);
                }
                reportService.exportCsvReport(actor, (String) cbReportType.getSelectedItem(), headers, rows, fc.getSelectedFile().toPath());
                UiUtil.showInfo(this, "Đã xuất báo cáo thành công.");
            } catch (Exception ex) { UiUtil.showError(this, ex); }
        }
    }
}
