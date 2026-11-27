package com.bluemoon.ui;

import com.bluemoon.model.DebtClosing;
import com.bluemoon.model.FeeCategory;
import com.bluemoon.model.Invoice;
import com.bluemoon.model.Payment;
import com.bluemoon.model.User;
import com.bluemoon.service.BillingService;
import com.bluemoon.util.FormatUtil;
import com.bluemoon.util.SessionContext;
import java.awt.BorderLayout;
import java.awt.FlowLayout;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.YearMonth;
import java.util.List;
import javax.swing.JButton;
import javax.swing.JComboBox;
import javax.swing.JLabel;
import javax.swing.JOptionPane;
import javax.swing.JPanel;
import javax.swing.JScrollPane;
import javax.swing.JTabbedPane;
import javax.swing.JTable;
import javax.swing.JTextField;
import javax.swing.table.DefaultTableModel;

/**
 * Panel Quản lý Thu phí, Công nợ, Chuyển khoản, Thu tiền & Chốt sổ (UC010 - UC015).
 */
public class BillingPanel extends JPanel {
    private final User actor;
    private final BillingService billingService = new BillingService();

    private final DefaultTableModel catModel = UiUtil.readOnlyModel("ID", "Tên khoản thu", "Loại", "Đơn giá (đ/m²)", "Bắt đầu", "Kết thúc", "Ngày hạn", "Trạng thái");
    private final DefaultTableModel invModel = UiUtil.readOnlyModel("ID", "Hộ", "Khoản thu", "Kỳ", "Diện tích", "Phí kỳ này (đ)", "Nợ trước (đ)", "Đã nộp (đ)", "Tổng còn trả (đ)", "Hạn nộp", "Trạng thái");
    private final DefaultTableModel payModel = UiUtil.readOnlyModel("ID", "Mã biên lai", "Hộ", "Khoản/Quỹ", "Số tiền (đ)", "Phương thức", "Tham chiếu", "Thời điểm nộp", "Trạng thái");
    private final DefaultTableModel closeModel = UiUtil.readOnlyModel("ID", "Kỳ", "Tổng phải thu (đ)", "Tổng đã thu (đ)", "Tổng còn nợ (đ)", "Thời điểm chốt");

    private final JTable catTable = new JTable(catModel);
    private final JTable invTable = new JTable(invModel);
    private final JTable payTable = new JTable(payModel);
    private final JTable closeTable = new JTable(closeModel);

    public BillingPanel(User actor) {
        this.actor = actor;
        setLayout(new BorderLayout(8, 8));
        initUI();
        reloadAll();
    }

    private void initUI() {
        JPanel top = new JPanel(new FlowLayout(FlowLayout.LEFT, 8, 6));
        JButton btnRefresh = new JButton("Tải lại");
        top.add(btnRefresh);

        if (SessionContext.isAdmin(actor)) {
            JButton btnAddCat = new JButton("+ Danh mục phí (UC010)");
            top.add(btnAddCat);
            btnAddCat.addActionListener(e -> addFeeCategory());
        }
        if (SessionContext.isAdmin(actor) || SessionContext.isTreasurer(actor)) {
            JButton btnIssue = UiUtil.primaryButton("Lập kỳ & Phát hành phí (UC011)");
            JButton btnPay = UiUtil.primaryButton("Thu phí / Đóng góp (UC014)");
            JButton btnReconcile = new JButton("Đối soát CK");
            JButton btnClose = new JButton("Chốt sổ & Nhắc nợ (UC015)");
            top.add(btnIssue); top.add(btnPay); top.add(btnReconcile); top.add(btnClose);
            btnIssue.addActionListener(e -> issueBilling());
            btnPay.addActionListener(e -> recordPayment());
            btnReconcile.addActionListener(e -> reconcileTransfer());
            btnClose.addActionListener(e -> closePeriod());
        }
        if (SessionContext.isResident(actor)) {
            JButton btnTransfer = UiUtil.primaryButton("Nộp phí / Đóng góp CK (UC013)");
            top.add(btnTransfer);
            btnTransfer.addActionListener(e -> submitTransfer());
        }
        add(top, BorderLayout.NORTH);

        UiUtil.rightAlignColumn(catTable, 3);
        UiUtil.rightAlignColumn(invTable, 5);
        UiUtil.rightAlignColumn(invTable, 6);
        UiUtil.rightAlignColumn(invTable, 7);
        UiUtil.rightAlignColumn(invTable, 8);
        UiUtil.rightAlignColumn(payTable, 4);
        UiUtil.rightAlignColumn(closeTable, 2);
        UiUtil.rightAlignColumn(closeTable, 3);
        UiUtil.rightAlignColumn(closeTable, 4);

        JTabbedPane tabs = new JTabbedPane();
        tabs.addTab("Khoản phải thu & Công nợ (UC012)", new JScrollPane(invTable));
        tabs.addTab("Lịch sử thanh toán & Đóng góp", new JScrollPane(payTable));
        tabs.addTab("Danh mục khoản thu (UC010)", new JScrollPane(catTable));
        if (!SessionContext.isResident(actor)) {
            tabs.addTab("Chốt công nợ theo kỳ (UC015)", new JScrollPane(closeTable));
        }
        add(tabs, BorderLayout.CENTER);
        btnRefresh.addActionListener(e -> reloadAll());
    }

    private void reloadAll() {
        try {
            catModel.setRowCount(0);
            for (FeeCategory fc : billingService.listFeeCategories(actor, null, null)) {
                catModel.addRow(new Object[]{fc.getId(), fc.getName(), fc.getType(), FormatUtil.formatVnd(fc.getUnitPrice()), FormatUtil.formatDate(fc.getStartDate()), FormatUtil.formatDate(fc.getEndDate()), fc.getDueDay(), fc.getStatus()});
            }
            invModel.setRowCount(0);
            for (Invoice inv : billingService.lookupBilling(actor, null, null, null, null, null)) {
                invModel.addRow(new Object[]{
                    inv.getId(), inv.getHouseholdCode(), inv.getFeeName(), inv.getBillingMonth(), inv.getArea(),
                    FormatUtil.formatVnd(inv.getAmount()), FormatUtil.formatVnd(inv.getPreviousDebt()),
                    FormatUtil.formatVnd(inv.getPaidAmount()), FormatUtil.formatVnd(inv.getTotalRemainingWithPreviousDebt()),
                    FormatUtil.formatDate(inv.getDueDate()), inv.getStatus()
                });
            }
            payModel.setRowCount(0);
            for (Payment p : billingService.lookupPayments(actor, null, null)) {
                payModel.addRow(new Object[]{p.getId(), p.getReceiptCode(), p.getHouseholdCode(), p.getFeeName(), FormatUtil.formatVnd(p.getAmount()), p.getMethod(), p.getReferenceCode(), FormatUtil.formatInstant(p.getPaidAt()), p.getStatus()});
            }
            if (!SessionContext.isResident(actor)) {
                closeModel.setRowCount(0);
                for (DebtClosing dc : billingService.listDebtClosings(actor)) {
                    closeModel.addRow(new Object[]{dc.getId(), dc.getBillingMonth(), FormatUtil.formatVnd(dc.getTotalReceivable()), FormatUtil.formatVnd(dc.getTotalCollected()), FormatUtil.formatVnd(dc.getTotalRemaining()), FormatUtil.formatInstant(dc.getClosedAt())});
                }
            }
        } catch (Exception ex) { UiUtil.showError(this, ex); }
    }

    private void addFeeCategory() {
        JTextField fName = new JTextField();
        JComboBox<String> fType = new JComboBox<>(new String[]{"BAT_BUOC_DIEN_TICH", "TU_NGUYEN"});
        JTextField fPrice = new JTextField("7000");
        JTextField fDue = new JTextField("25");
        Object[] msg = {"Tên khoản thu:", fName, "Loại:", fType, "Đơn giá (đ/m², 0 nếu tự nguyện):", fPrice, "Ngày hạn nộp trong tháng:", fDue};
        if (JOptionPane.showConfirmDialog(this, msg, "Thêm danh mục khoản thu (UC010)", JOptionPane.OK_CANCEL_OPTION) == JOptionPane.OK_OPTION) {
            try {
                Integer due = fDue.getText().isBlank() ? null : Integer.parseInt(fDue.getText().trim());
                billingService.createFeeCategory(actor, fName.getText(), (String) fType.getSelectedItem(), new BigDecimal(fPrice.getText().trim()), LocalDate.now(), null, due);
                reloadAll();
            } catch (Exception ex) { UiUtil.showError(this, ex); }
        }
    }

    private void issueBilling() {
        JTextField fMonth = new JTextField(YearMonth.now().toString());
        JTextField fFeeId = new JTextField();
        if (JOptionPane.showConfirmDialog(this, new Object[]{"Kỳ thu (YYYY-MM):", fMonth, "ID Khoản thu bắt buộc:", fFeeId}, "Lập kỳ tính phí (UC011)", JOptionPane.OK_CANCEL_OPTION) == JOptionPane.OK_OPTION) {
            try {
                long feeId = Long.parseLong(fFeeId.getText().trim());
                List<Invoice> previews = billingService.previewMonthlyBilling(actor, fMonth.getText(), feeId);
                if (JOptionPane.showConfirmDialog(this, "Sẽ phát hành " + previews.size() + " khoản phải thu cho kỳ " + fMonth.getText() + ". Xác nhận?", "Xác nhận phát hành", JOptionPane.YES_NO_OPTION) == JOptionPane.YES_OPTION) {
                    billingService.issueMonthlyBilling(actor, fMonth.getText(), feeId);
                    reloadAll();
                }
            } catch (Exception ex) { UiUtil.showError(this, ex); }
        }
    }

    private void recordPayment() {
        JTextField fHhId = new JTextField();
        JTextField fFeeId = new JTextField();
        JTextField fInvId = new JTextField();
        JTextField fAmt = new JTextField();
        JComboBox<String> fMethod = new JComboBox<>(new String[]{"CASH", "BANK_TRANSFER"});
        Object[] msg = {"ID Hộ:", fHhId, "ID Khoản thu / Quỹ:", fFeeId, "ID Khoản phải thu (để trống nếu tự nguyện):", fInvId, "Số tiền thực nhận (VND):", fAmt, "Phương thức:", fMethod};
        if (JOptionPane.showConfirmDialog(this, msg, "Ghi nhận thu phí / đóng góp (UC014)", JOptionPane.OK_CANCEL_OPTION) == JOptionPane.OK_OPTION) {
            try {
                Payment p = new Payment();
                p.setHouseholdId(Long.parseLong(fHhId.getText().trim()));
                p.setFeeCategoryId(Long.parseLong(fFeeId.getText().trim()));
                p.setInvoiceId(fInvId.getText().isBlank() ? null : Long.parseLong(fInvId.getText().trim()));
                p.setAmount(new BigDecimal(fAmt.getText().trim()));
                p.setMethod((String) fMethod.getSelectedItem());
                Payment saved = billingService.recordPayment(actor, p);
                UiUtil.showInfo(this, "Đã xuất biên lai " + saved.getReceiptCode());
                reloadAll();
            } catch (Exception ex) { UiUtil.showError(this, ex); }
        }
    }

    private void submitTransfer() {
        JTextField fFeeId = new JTextField();
        JTextField fInvId = new JTextField();
        JTextField fAmt = new JTextField();
        JTextField fRef = new JTextField();
        Object[] msg = {"ID Khoản thu / Quỹ:", fFeeId, "ID Khoản phải thu (để trống nếu tự nguyện):", fInvId, "Số tiền chuyển khoản:", fAmt, "Mã tham chiếu ngân hàng:", fRef};
        if (JOptionPane.showConfirmDialog(this, msg, "Nộp phí / đóng góp chuyển khoản (UC013)", JOptionPane.OK_CANCEL_OPTION) == JOptionPane.OK_OPTION) {
            try {
                Long invId = fInvId.getText().isBlank() ? null : Long.parseLong(fInvId.getText().trim());
                Payment p = billingService.submitBankTransfer(actor, invId, Long.parseLong(fFeeId.getText().trim()), new BigDecimal(fAmt.getText().trim()), fRef.getText());
                UiUtil.showInfo(this, "Đã gửi giao dịch " + p.getReceiptCode() + " ở trạng thái chờ thủ quỹ đối soát.");
                reloadAll();
            } catch (Exception ex) { UiUtil.showError(this, ex); }
        }
    }

    private void reconcileTransfer() {
        int r = payTable.getSelectedRow();
        if (r < 0) { UiUtil.showInfo(this, "Vui lòng chọn giao dịch chờ đối soát trong bảng Lịch sử thanh toán."); return; }
        long pid = Long.parseLong(payModel.getValueAt(r, 0).toString());
        int ans = JOptionPane.showConfirmDialog(this, "Xác nhận tiền đã về tài khoản cho giao dịch #" + pid + "?\n(Yes = Xác nhận thu | No = Từ chối)", "Đối soát chuyển khoản (UC014)", JOptionPane.YES_NO_CANCEL_OPTION);
        if (ans == JOptionPane.YES_OPTION || ans == JOptionPane.NO_OPTION) {
            try {
                billingService.reconcileBankTransfer(actor, pid, ans == JOptionPane.YES_OPTION, "Đối soát thủ quỹ");
                reloadAll();
            } catch (Exception ex) { UiUtil.showError(this, ex); }
        }
    }

    private void closePeriod() {
        String month = JOptionPane.showInputDialog(this, "Nhập kỳ cần chốt công nợ (YYYY-MM):", YearMonth.now().toString());
        if (month != null && !month.isBlank()) {
            try {
                BillingService.DebtClosingSummary sum = billingService.closeDebtPeriod(actor, month.trim());
                UiUtil.showInfo(this, "Đã chốt kỳ " + month + ". Số hộ được gửi nhắc nợ: " + sum.remindedHouseholdsCount
                        + (sum.pendingReconciliationCount > 0 ? "\nCảnh báo: Còn " + sum.pendingReconciliationCount + " giao dịch CK chờ đối soát." : ""));
                reloadAll();
            } catch (Exception ex) { UiUtil.showError(this, ex); }
        }
    }
}
