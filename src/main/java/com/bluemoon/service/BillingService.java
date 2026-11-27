package com.bluemoon.service;

import com.bluemoon.dao.FeeDAO;
import com.bluemoon.dao.HouseholdDAO;
import com.bluemoon.model.Apartment;
import com.bluemoon.model.DebtClosing;
import com.bluemoon.model.FeeCategory;
import com.bluemoon.model.Household;
import com.bluemoon.model.Invoice;
import com.bluemoon.model.Payment;
import com.bluemoon.model.User;
import com.bluemoon.util.DatabaseConnection;
import com.bluemoon.util.FormatUtil;
import com.bluemoon.util.SessionContext;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.sql.Connection;
import java.sql.SQLException;
import java.time.Instant;
import java.time.LocalDate;
import java.time.YearMonth;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

/**
 * Tầng Service xử lý Khoản thu, Lập kỳ tính phí, Công nợ, Thanh toán & Chốt sổ (UC010 - UC015).
 */
public class BillingService {
    public static class DebtClosingSummary {
        public DebtClosing closing;
        public int pendingReconciliationCount;
        public int remindedHouseholdsCount;
    }

    private final FeeDAO feeDAO = new FeeDAO();
    private final HouseholdDAO householdDAO = new HouseholdDAO();
    private final SystemService systemService = new SystemService();
    private final NotificationService notificationService = new NotificationService();

    /**
     * Tính phí quản lý/dịch vụ theo diện tích căn hộ bằng BigDecimal (chính xác 100% - NFR-03).
     */
    public BigDecimal calculateAreaBasedFee(BigDecimal areaM2, BigDecimal unitPrice, BigDecimal previousDebt) {
        if (areaM2 == null || areaM2.compareTo(BigDecimal.ZERO) <= 0) {
            throw new IllegalArgumentException("Diện tích căn hộ phải lớn hơn 0.");
        }
        if (unitPrice == null || unitPrice.compareTo(BigDecimal.ZERO) < 0) {
            throw new IllegalArgumentException("Đơn giá không hợp lệ.");
        }
        BigDecimal debt = previousDebt != null ? previousDebt : BigDecimal.ZERO;
        return areaM2.multiply(unitPrice).add(debt).setScale(2, RoundingMode.HALF_UP);
    }

    // --- UC010: Quản lý danh mục khoản thu ---
    public List<FeeCategory> listFeeCategories(User actor, String type, String status) throws SQLException {
        SessionContext.requireActiveUser(actor);
        return feeDAO.findAllFeeCategories(type, status);
    }

    public FeeCategory createFeeCategory(User actor, String name, String type, BigDecimal unitPrice,
                                         LocalDate startDate, LocalDate endDate, Integer dueDay) throws SQLException {
        User admin = SessionContext.requireRole(actor, SessionContext.ROLE_ADMIN);
        if (name == null || name.isBlank() || type == null || type.isBlank() || startDate == null) {
            throw new IllegalArgumentException("Tên, loại khoản thu và ngày bắt đầu không được để trống.");
        }
        if (endDate != null && startDate.isAfter(endDate)) {
            throw new IllegalArgumentException("Ngày bắt đầu không được sau ngày kết thúc.");
        }
        BigDecimal price;
        if ("BAT_BUOC_DIEN_TICH".equalsIgnoreCase(type.trim())) {
            if (unitPrice == null || unitPrice.compareTo(BigDecimal.ZERO) < 0) {
                throw new IllegalArgumentException("Đơn giá khoản phí bắt buộc không được âm.");
            }
            price = unitPrice.setScale(2, RoundingMode.HALF_UP);
        } else if ("TU_NGUYEN".equalsIgnoreCase(type.trim())) {
            price = BigDecimal.ZERO.setScale(2, RoundingMode.HALF_UP);
        } else {
            throw new IllegalArgumentException("Loại khoản thu phải là BAT_BUOC_DIEN_TICH hoặc TU_NGUYEN.");
        }

        FeeCategory fc = new FeeCategory();
        fc.setName(name.trim());
        fc.setType(type.trim().toUpperCase());
        fc.setUnitPrice(price);
        fc.setStartDate(startDate);
        fc.setEndDate(endDate);
        fc.setDueDay(dueDay);
        fc.setStatus("ACTIVE");

        try (Connection conn = DatabaseConnection.getConnection()) {
            conn.setAutoCommit(false);
            try {
                feeDAO.createFeeCategory(conn, fc);
                systemService.logAction(conn, admin.getId(), "FEE_CATEGORY_CREATE", "fee:" + fc.getName(), fc.getType() + ":" + fc.getUnitPrice(), false);
                conn.commit();
                return fc;
            } catch (Exception ex) {
                conn.rollback();
                throw ex;
            }
        }
    }

    public FeeCategory updateFeeCategory(User actor, FeeCategory updated) throws SQLException {
        User admin = SessionContext.requireRole(actor, SessionContext.ROLE_ADMIN);
        FeeCategory existing = feeDAO.findFeeCategoryById(updated.getId());
        if (existing == null) throw new IllegalArgumentException("Không tìm thấy khoản thu #" + updated.getId());
        if (feeDAO.hasIssuedInvoices(updated.getId())) {
            if (existing.getUnitPrice().compareTo(updated.getUnitPrice()) != 0 || !existing.getType().equals(updated.getType())) {
                throw new IllegalStateException("Khoản thu đã phát hành hóa đơn, không được sửa hồi tố đơn giá/loại. Hãy ngừng sử dụng và tạo khoản mới cho kỳ sau.");
            }
        }
        try (Connection conn = DatabaseConnection.getConnection()) {
            conn.setAutoCommit(false);
            try {
                feeDAO.updateFeeCategory(conn, updated);
                systemService.logAction(conn, admin.getId(), "FEE_CATEGORY_UPDATE", "fee:" + updated.getId(), updated.getStatus(), false);
                conn.commit();
                return updated;
            } catch (Exception ex) {
                conn.rollback();
                throw ex;
            }
        }
    }

    // --- UC011: Lập kỳ, tính phí tự động & phát hành khoản phải thu ---
    public List<Invoice> previewMonthlyBilling(User actor, String billingMonth, long feeCategoryId) throws SQLException {
        SessionContext.requireRole(actor, SessionContext.ROLE_ADMIN, SessionContext.ROLE_TREASURER);
        YearMonth ym = YearMonth.parse(billingMonth.trim());
        FeeCategory fc = feeDAO.findFeeCategoryById(feeCategoryId);
        if (fc == null || !"ACTIVE".equalsIgnoreCase(fc.getStatus())) {
            throw new IllegalArgumentException("Khoản thu không tồn tại hoặc đã ngừng hiệu lực.");
        }
        if (!"BAT_BUOC_DIEN_TICH".equalsIgnoreCase(fc.getType())) {
            throw new IllegalArgumentException("Chỉ lập kỳ tính phí tự động cho khoản phí bắt buộc theo diện tích.");
        }

        int dueDay = fc.getDueDay() != null ? Math.min(fc.getDueDay(), ym.lengthOfMonth()) : ym.lengthOfMonth();
        LocalDate dueDate = ym.atDay(dueDay);

        List<Household> households = householdDAO.findActiveHouseholds();
        List<Invoice> previews = new ArrayList<>();
        try (Connection conn = DatabaseConnection.getConnection()) {
            for (Household hh : households) {
                if (feeDAO.existsInvoice(conn, hh.getId(), feeCategoryId, billingMonth.trim())) {
                    continue; // Tránh trùng hộ-khoản-kỳ (UC011 2b)
                }
                Apartment apt = householdDAO.findApartmentById(hh.getApartmentId());
                if (apt == null || apt.getArea() == null || apt.getArea().compareTo(BigDecimal.ZERO) <= 0) {
                    throw new IllegalStateException("Căn hộ của hộ " + hh.getHouseholdCode() + " thiếu diện tích hợp lệ.");
                }
                BigDecimal currentFee = apt.getArea().multiply(fc.getUnitPrice()).setScale(2, RoundingMode.HALF_UP);
                BigDecimal prevDebt = feeDAO.findPreviousUnpaidDebt(conn, hh.getId(), feeCategoryId, billingMonth.trim());

                Invoice inv = new Invoice();
                inv.setHouseholdId(hh.getId());
                inv.setHouseholdCode(hh.getHouseholdCode());
                inv.setFeeCategoryId(feeCategoryId);
                inv.setFeeName(fc.getName());
                inv.setBillingMonth(billingMonth.trim());
                inv.setArea(apt.getArea());
                inv.setAmount(currentFee);
                inv.setPreviousDebt(prevDebt);
                inv.setPaidAmount(BigDecimal.ZERO.setScale(2, RoundingMode.HALF_UP));
                inv.setDueDate(dueDate);
                inv.setStatus("UNPAID");
                previews.add(inv);
            }
        }
        return previews;
    }

    public List<Invoice> issueMonthlyBilling(User actor, String billingMonth, long feeCategoryId) throws SQLException {
        User issuer = SessionContext.requireRole(actor, SessionContext.ROLE_ADMIN, SessionContext.ROLE_TREASURER);
        List<Invoice> toIssue = previewMonthlyBilling(issuer, billingMonth, feeCategoryId);
        if (toIssue.isEmpty()) {
            throw new IllegalStateException("Không có hóa đơn mới nào cần phát hành cho kỳ " + billingMonth + " (đã phát hành trước đó hoặc không có hộ hoạt động).");
        }

        try (Connection conn = DatabaseConnection.getConnection()) {
            conn.setAutoCommit(false);
            try {
                feeDAO.insertInvoicesBatch(conn, toIssue);
                for (Invoice inv : toIssue) {
                    notificationService.publishEventNotification(
                            conn,
                            "Thông báo phí kỳ " + inv.getBillingMonth() + " - " + inv.getFeeName(),
                            "Hộ " + inv.getHouseholdCode() + ": Phí kỳ này " + FormatUtil.formatVnd(inv.getAmount())
                                    + " đ (diện tích " + inv.getArea() + " m²), nợ kỳ trước "
                                    + FormatUtil.formatVnd(inv.getPreviousDebt()) + " đ. Hạn nộp: " + FormatUtil.formatDate(inv.getDueDate()) + ".",
                            "PHAT_HANH_PHI",
                            "HOUSEHOLD:" + inv.getHouseholdId(),
                            inv.getId(),
                            issuer.getId()
                    );
                }
                systemService.logAction(conn, issuer.getId(), "ISSUE_BILLING", "fee:" + feeCategoryId + ",month:" + billingMonth, "COUNT:" + toIssue.size(), false);
                conn.commit();
                return toIssue;
            } catch (Exception ex) {
                conn.rollback();
                throw ex;
            }
        }
    }

    // --- UC012: Tra cứu phí, lịch sử thanh toán & công nợ ---
    public List<Invoice> lookupBilling(User actor, Long householdId, String fromMonth, String toMonth, Long feeCategoryId, String status) throws SQLException {
        User u = SessionContext.requireActiveUser(actor);
        Long effectiveHh = householdId;
        if (SessionContext.isResident(u)) {
            if (u.getHouseholdId() == null) throw new SecurityException("Tài khoản chưa liên kết hộ.");
            if (householdId != null && !householdId.equals(u.getHouseholdId())) {
                systemService.logActionSafe(u.getId(), "ACCESS_DENIED", "billing_hh:" + householdId, "CROSS_HOUSEHOLD_BILLING", true);
                throw new SecurityException("Cư dân chỉ được tra cứu phí của hộ gia đình mình.");
            }
            effectiveHh = u.getHouseholdId();
        }
        return feeDAO.findInvoices(effectiveHh, fromMonth, toMonth, feeCategoryId, status);
    }

    public List<Payment> lookupPayments(User actor, Long householdId, String status) throws SQLException {
        User u = SessionContext.requireActiveUser(actor);
        Long effectiveHh = householdId;
        if (SessionContext.isResident(u)) {
            if (u.getHouseholdId() == null) throw new SecurityException("Tài khoản chưa liên kết hộ.");
            if (householdId != null && !householdId.equals(u.getHouseholdId())) {
                throw new SecurityException("Cư dân chỉ được xem lịch sử thanh toán của hộ mình.");
            }
            effectiveHh = u.getHouseholdId();
        }
        return feeDAO.findPayments(effectiveHh, status);
    }

    // --- UC013: Cư dân gửi giao dịch chuyển khoản chờ đối soát ---
    public Payment submitBankTransfer(User actor, Long invoiceId, long feeCategoryId, BigDecimal amount, String referenceCode) throws SQLException {
        User resident = SessionContext.requireRole(actor, SessionContext.ROLE_RESIDENT);
        if (resident.getHouseholdId() == null) {
            throw new SecurityException("Tài khoản chưa gắn với hộ gia đình.");
        }
        if (amount == null || amount.compareTo(BigDecimal.ZERO) <= 0) {
            throw new IllegalArgumentException("Số tiền chuyển khoản phải lớn hơn 0.");
        }
        if (referenceCode == null || referenceCode.isBlank()) {
            throw new IllegalArgumentException("Vui lòng nhập mã tham chiếu giao dịch ngân hàng.");
        }

        FeeCategory fc = feeDAO.findFeeCategoryById(feeCategoryId);
        if (fc == null || !"ACTIVE".equalsIgnoreCase(fc.getStatus())) {
            throw new IllegalArgumentException("Khoản thu hoặc đợt đóng góp không hợp lệ hoặc đã đóng.");
        }

        if (invoiceId != null) {
            Invoice inv = feeDAO.findInvoiceById(invoiceId);
            if (inv == null || inv.getHouseholdId() != resident.getHouseholdId()) {
                throw new SecurityException("Khoản phải thu không thuộc hộ gia đình của bạn.");
            }
            if (amount.compareTo(inv.getRemainingCurrentPeriod()) > 0) {
                throw new IllegalArgumentException("Số tiền vượt quá dư nợ hiện tại của hóa đơn.");
            }
        }

        try (Connection conn = DatabaseConnection.getConnection()) {
            conn.setAutoCommit(false);
            try {
                if (feeDAO.existsConfirmedReference(conn, referenceCode)) {
                    throw new IllegalStateException("Mã tham chiếu đã được xác nhận trước đó.");
                }
                Payment p = new Payment();
                p.setReceiptCode("CK-" + UUID.randomUUID().toString().substring(0, 8).toUpperCase());
                p.setHouseholdId(resident.getHouseholdId());
                p.setInvoiceId(invoiceId);
                p.setFeeCategoryId(feeCategoryId);
                p.setAmount(amount.setScale(2, RoundingMode.HALF_UP));
                p.setMethod("BANK_TRANSFER");
                p.setReferenceCode(referenceCode.trim());
                p.setPaidAt(Instant.now());
                p.setCollectorId(null);
                p.setStatus("PENDING_RECONCILIATION"); // Chưa đối soát -> không giảm nợ (UC013 4a)
                feeDAO.insertPayment(conn, p);
                systemService.logAction(conn, resident.getId(), "TRANSFER_SUBMIT", "payment:" + p.getId(), "PENDING:" + p.getAmount(), false);
                conn.commit();
                return p;
            } catch (Exception ex) {
                conn.rollback();
                throw ex;
            }
        }
    }

    // --- UC014: Thủ quỹ ghi nhận thu phí bắt buộc hoặc đóng góp tự nguyện ---
    public void recordPayment(Payment payment) throws Exception {
        User current = SessionContext.getCurrentUser();
        recordPayment(current, payment);
    }

    public Payment recordPayment(User actor, Payment payment) throws SQLException {
        User collector = SessionContext.requireRole(actor, SessionContext.ROLE_TREASURER, SessionContext.ROLE_ADMIN);
        if (payment.getAmount() == null || payment.getAmount().compareTo(BigDecimal.ZERO) <= 0) {
            throw new IllegalArgumentException("Số tiền nộp phải lớn hơn 0.");
        }
        FeeCategory fc = feeDAO.findFeeCategoryById(payment.getFeeCategoryId());
        if (fc == null || !"ACTIVE".equalsIgnoreCase(fc.getStatus())) {
            throw new IllegalArgumentException("Khoản thu hoặc đợt đóng góp chưa mở hoặc đã đóng.");
        }
        if (householdDAO.findHouseholdById(payment.getHouseholdId()) == null) {
            throw new IllegalArgumentException("Hộ gia đình không tồn tại.");
        }

        try (Connection conn = DatabaseConnection.getConnection()) {
            conn.setAutoCommit(false);
            try {
                if (payment.getReferenceCode() != null && !payment.getReferenceCode().isBlank()
                        && feeDAO.existsConfirmedReference(conn, payment.getReferenceCode())) {
                    throw new IllegalStateException("Trùng mã tham chiếu giao dịch đã xác nhận.");
                }

                BigDecimal normalizedAmount = payment.getAmount().setScale(2, RoundingMode.HALF_UP);
                if ("BAT_BUOC_DIEN_TICH".equalsIgnoreCase(fc.getType())) {
                    if (payment.getInvoiceId() == null) {
                        throw new IllegalArgumentException("Phí bắt buộc phải gắn với khoản phải thu cụ thể.");
                    }
                    Invoice inv = feeDAO.findInvoiceById(conn, payment.getInvoiceId());
                    if (inv == null || inv.getHouseholdId() != payment.getHouseholdId()) {
                        throw new IllegalArgumentException("Không tìm thấy khoản phải thu hợp lệ của hộ.");
                    }
                    BigDecimal remaining = inv.getRemainingCurrentPeriod();
                    if (normalizedAmount.compareTo(remaining) > 0) {
                        throw new IllegalArgumentException("Số tiền nộp vượt quá dư nợ hiện tại (" + FormatUtil.formatVnd(remaining) + " đ).");
                    }
                    BigDecimal newPaid = inv.getPaidAmount().add(normalizedAmount).setScale(2, RoundingMode.HALF_UP);
                    String newStatus = newPaid.compareTo(inv.getAmount()) >= 0 ? "PAID" : "PARTIAL";
                    feeDAO.updateInvoicePayment(conn, inv.getId(), newPaid, newStatus);
                } else {
                    // Đóng góp tự nguyện: ghi riêng, không tạo hóa đơn nợ (UC014 3c)
                    payment.setInvoiceId(null);
                }

                if (payment.getReceiptCode() == null || payment.getReceiptCode().isBlank()) {
                    payment.setReceiptCode("BL-" + UUID.randomUUID().toString().substring(0, 8).toUpperCase());
                }
                payment.setAmount(normalizedAmount);
                if (payment.getMethod() == null || payment.getMethod().isBlank()) {
                    payment.setMethod("CASH");
                }
                if (payment.getPaidAt() == null) {
                    payment.setPaidAt(Instant.now());
                }
                payment.setCollectorId(collector.getId());
                payment.setStatus("CONFIRMED");
                feeDAO.insertPayment(conn, payment);

                // Audit trail bắt buộc trong cùng transaction (UC019 1a)
                systemService.logAction(conn, collector.getId(), "PAYMENT_RECORD", "receipt:" + payment.getReceiptCode(),
                        fc.getName() + "=" + normalizedAmount, false);

                notificationService.publishEventNotification(
                        conn,
                        "Xác nhận thanh toán " + payment.getReceiptCode(),
                        "Đã ghi nhận " + FormatUtil.formatVnd(normalizedAmount) + " đ cho " + fc.getName()
                                + " lúc " + FormatUtil.formatInstant(payment.getPaidAt()) + ".",
                        "XAC_NHAN_THANH_TOAN",
                        "HOUSEHOLD:" + payment.getHouseholdId(),
                        payment.getId(),
                        collector.getId()
                );
                conn.commit();
                return payment;
            } catch (Exception ex) {
                conn.rollback();
                throw ex;
            }
        }
    }

    // UC014: Thủ quỹ đối soát giao dịch chuyển khoản chờ duyệt từ UC013
    public Payment reconcileBankTransfer(User actor, long paymentId, boolean approve, String note) throws SQLException {
        User collector = SessionContext.requireRole(actor, SessionContext.ROLE_TREASURER, SessionContext.ROLE_ADMIN);
        try (Connection conn = DatabaseConnection.getConnection()) {
            conn.setAutoCommit(false);
            try {
                Payment p = feeDAO.findPaymentById(conn, paymentId);
                if (p == null) throw new IllegalArgumentException("Không tìm thấy giao dịch #" + paymentId);
                if (!"PENDING_RECONCILIATION".equalsIgnoreCase(p.getStatus())) {
                    throw new IllegalStateException("Giao dịch không ở trạng thái chờ đối soát.");
                }
                if (approve) {
                    if (p.getReferenceCode() != null && feeDAO.existsConfirmedReference(conn, p.getReferenceCode())) {
                        throw new IllegalStateException("Mã tham chiếu đã được xác nhận ở giao dịch khác.");
                    }
                    if (p.getInvoiceId() != null) {
                        Invoice inv = feeDAO.findInvoiceById(conn, p.getInvoiceId());
                        if (inv == null) throw new IllegalStateException("Không tìm thấy hóa đơn liên kết.");
                        if (p.getAmount().compareTo(inv.getRemainingCurrentPeriod()) > 0) {
                            throw new IllegalStateException("Số tiền chuyển khoản vượt quá dư nợ hiện tại.");
                        }
                        BigDecimal newPaid = inv.getPaidAmount().add(p.getAmount()).setScale(2, RoundingMode.HALF_UP);
                        String newStatus = newPaid.compareTo(inv.getAmount()) >= 0 ? "PAID" : "PARTIAL";
                        feeDAO.updateInvoicePayment(conn, inv.getId(), newPaid, newStatus);
                    }
                    feeDAO.updatePaymentStatus(conn, paymentId, "CONFIRMED", collector.getId());
                    p.setStatus("CONFIRMED");
                    p.setCollectorId(collector.getId());
                    systemService.logAction(conn, collector.getId(), "TRANSFER_APPROVE", "receipt:" + p.getReceiptCode(), note != null ? note : "CONFIRMED", false);
                    notificationService.publishEventNotification(
                            conn,
                            "Xác nhận chuyển khoản " + p.getReceiptCode(),
                            "Giao dịch chuyển khoản " + FormatUtil.formatVnd(p.getAmount()) + " đ đã được thủ quỹ đối soát thành công.",
                            "XAC_NHAN_THANH_TOAN",
                            "HOUSEHOLD:" + p.getHouseholdId(),
                            p.getId(),
                            collector.getId()
                    );
                } else {
                    feeDAO.updatePaymentStatus(conn, paymentId, "REJECTED", collector.getId());
                    p.setStatus("REJECTED");
                    systemService.logAction(conn, collector.getId(), "TRANSFER_REJECT", "receipt:" + p.getReceiptCode(), note != null ? note : "REJECTED", false);
                }
                conn.commit();
                return p;
            } catch (Exception ex) {
                conn.rollback();
                throw ex;
            }
        }
    }

    // --- UC015: Chốt sổ công nợ và nhắc nợ ---
    public DebtClosingSummary previewDebtClosing(User actor, String billingMonth) throws SQLException {
        SessionContext.requireRole(actor, SessionContext.ROLE_TREASURER, SessionContext.ROLE_ADMIN);
        List<Invoice> periodInvoices = feeDAO.findInvoices(null, billingMonth, billingMonth, null, null);
        BigDecimal receivable = BigDecimal.ZERO.setScale(2, RoundingMode.HALF_UP);
        BigDecimal collected = BigDecimal.ZERO.setScale(2, RoundingMode.HALF_UP);
        for (Invoice inv : periodInvoices) {
            receivable = receivable.add(inv.getAmount());
            collected = collected.add(inv.getPaidAmount());
        }
        DebtClosing dc = new DebtClosing();
        dc.setBillingMonth(billingMonth);
        dc.setTotalReceivable(receivable);
        dc.setTotalCollected(collected);
        dc.setTotalRemaining(receivable.subtract(collected).max(BigDecimal.ZERO));

        DebtClosingSummary summary = new DebtClosingSummary();
        summary.closing = dc;
        summary.pendingReconciliationCount = feeDAO.countPendingReconciliation();
        summary.remindedHouseholdsCount = feeDAO.findUnpaidByPeriod(billingMonth).size();
        return summary;
    }

    public DebtClosingSummary closeDebtPeriod(User actor, String billingMonth) throws SQLException {
        User closer = SessionContext.requireRole(actor, SessionContext.ROLE_TREASURER, SessionContext.ROLE_ADMIN);
        if (feeDAO.existsDebtClosing(billingMonth)) {
            throw new IllegalStateException("Kỳ " + billingMonth + " đã chốt sổ trước đó.");
        }
        DebtClosingSummary summary = previewDebtClosing(closer, billingMonth);
        DebtClosing dc = summary.closing;
        dc.setClosedBy(closer.getId());

        List<Invoice> unpaid = feeDAO.findUnpaidByPeriod(billingMonth);
        try (Connection conn = DatabaseConnection.getConnection()) {
            conn.setAutoCommit(false);
            try {
                feeDAO.insertDebtClosing(conn, dc);
                for (Invoice inv : unpaid) {
                    notificationService.publishEventNotification(
                            conn,
                            "Nhắc nợ phí kỳ " + billingMonth + " - " + inv.getFeeName(),
                            "Hộ " + inv.getHouseholdCode() + " còn nợ " + FormatUtil.formatVnd(inv.getRemainingCurrentPeriod())
                                    + " đ cho " + inv.getFeeName() + " kỳ " + billingMonth + ". Vui lòng hoàn tất thanh toán.",
                            "NHAC_NO",
                            "HOUSEHOLD:" + inv.getHouseholdId(),
                            inv.getId(),
                            closer.getId()
                    );
                }
                systemService.logAction(conn, closer.getId(), "DEBT_CLOSE", "month:" + billingMonth,
                        "RECEIVABLE=" + dc.getTotalReceivable() + ",REMAINING=" + dc.getTotalRemaining(), false);
                conn.commit();
                return summary;
            } catch (Exception ex) {
                conn.rollback();
                throw ex;
            }
        }
    }

    public List<DebtClosing> listDebtClosings(User actor) throws SQLException {
        SessionContext.requireRole(actor, SessionContext.ROLE_TREASURER, SessionContext.ROLE_ADMIN);
        return feeDAO.findAllDebtClosings();
    }
}
