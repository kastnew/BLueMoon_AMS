package com.bluemoon.service;

import com.bluemoon.dao.FeeDAO;
import com.bluemoon.dao.HouseholdDAO;
import com.bluemoon.model.FeeCategory;
import com.bluemoon.model.Invoice;
import com.bluemoon.model.Payment;
import com.bluemoon.model.ResidenceRecord;
import com.bluemoon.model.Resident;
import com.bluemoon.model.User;
import com.bluemoon.util.FormatUtil;
import com.bluemoon.util.SessionContext;
import java.io.IOException;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.SQLException;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Tầng Service xử lý Thống kê Tài chính & Báo cáo Hành chính cho Chính quyền (UC016).
 */
public class ReportService {
    public static class FinancialReport {
        public String billingMonth;
        public BigDecimal mandatoryReceivable = BigDecimal.ZERO.setScale(2, RoundingMode.HALF_UP);
        public BigDecimal mandatoryCollected = BigDecimal.ZERO.setScale(2, RoundingMode.HALF_UP);
        public BigDecimal mandatoryRemaining = BigDecimal.ZERO.setScale(2, RoundingMode.HALF_UP);
        public BigDecimal voluntaryCollected = BigDecimal.ZERO.setScale(2, RoundingMode.HALF_UP);
        public Map<String, BigDecimal> voluntaryByFund = new LinkedHashMap<>();
        public String expenseStatusNote = "Thiếu dữ liệu nguồn chi được xác minh (không mặc định chi bằng 0).";
    }

    public static class AdminReportRow {
        public long residentId;
        public String fullName;
        public LocalDate dateOfBirth;
        public String gender;
        public String status;
        public String note;
    }

    private final FeeDAO feeDAO = new FeeDAO();
    private final HouseholdDAO householdDAO = new HouseholdDAO();
    private final SystemService systemService = new SystemService();

    // UC016: Báo cáo Tài chính (BQT & Thủ quỹ/Kế toán)
    public FinancialReport generateFinancialReport(User actor, String billingMonth) throws SQLException {
        SessionContext.requireRole(actor, SessionContext.ROLE_ADMIN, SessionContext.ROLE_TREASURER);
        FinancialReport rep = new FinancialReport();
        rep.billingMonth = billingMonth;

        List<Invoice> invoices = feeDAO.findInvoices(null, billingMonth, billingMonth, null, null);
        for (Invoice inv : invoices) {
            rep.mandatoryReceivable = rep.mandatoryReceivable.add(inv.getAmount());
            rep.mandatoryCollected = rep.mandatoryCollected.add(inv.getPaidAmount());
        }
        rep.mandatoryRemaining = rep.mandatoryReceivable.subtract(rep.mandatoryCollected).max(BigDecimal.ZERO);

        List<FeeCategory> voluntaryFunds = feeDAO.findAllFeeCategories("TU_NGUYEN", null);
        Map<Long, String> fundNames = new LinkedHashMap<>();
        for (FeeCategory fc : voluntaryFunds) {
            fundNames.put(fc.getId(), fc.getName());
            rep.voluntaryByFund.put(fc.getName(), BigDecimal.ZERO.setScale(2, RoundingMode.HALF_UP));
        }

        List<Payment> confirmedPayments = feeDAO.findPayments(null, "CONFIRMED");
        for (Payment p : confirmedPayments) {
            if (fundNames.containsKey(p.getFeeCategoryId())) {
                String fname = fundNames.get(p.getFeeCategoryId());
                rep.voluntaryCollected = rep.voluntaryCollected.add(p.getAmount());
                rep.voluntaryByFund.put(fname, rep.voluntaryByFund.get(fname).add(p.getAmount()));
            }
        }
        return rep;
    }

    // UC016: Báo cáo Hành chính cho Chính quyền / Tổ dân phố (CHỈ BQT; Thủ quỹ bị từ chối & ghi log)
    public List<AdminReportRow> generateAdminReport(User actor, String reportType, LocalDate referenceDate) throws SQLException {
        User u = SessionContext.requireActiveUser(actor);
        if (!SessionContext.isAdmin(u)) {
            systemService.logActionSafe(u.getId(), "ACCESS_DENIED", "admin_report:" + reportType, "ROLE:" + u.getRole(), true);
            throw new SecurityException("Chỉ Ban Quản trị mới có quyền trích xuất báo cáo hành chính.");
        }
        if (reportType == null || reportType.isBlank() || referenceDate == null) {
            throw new IllegalArgumentException("Loại báo cáo hành chính và ngày tham chiếu không được để trống.");
        }

        List<AdminReportRow> rows = new ArrayList<>();
        if ("CU_TRI".equalsIgnoreCase(reportType.trim())) {
            List<Resident> voters = householdDAO.findEligibleVoters(referenceDate);
            for (Resident r : voters) {
                AdminReportRow row = new AdminReportRow();
                row.residentId = r.getId();
                row.fullName = r.getFullName();
                row.dateOfBirth = r.getDateOfBirth();
                row.gender = r.getGender();
                row.status = r.getStatus();
                row.note = "Đủ tuổi >= 18 tính đến " + FormatUtil.formatDate(referenceDate) + " (cần đối chiếu điều kiện pháp lý khác nếu có)";
                rows.add(row);
            }
        } else if ("TAM_TRU_TAM_VANG".equalsIgnoreCase(reportType.trim())) {
            List<ResidenceRecord> records = householdDAO.findResidenceRecords(null, null, referenceDate);
            for (ResidenceRecord rr : records) {
                if ("TAM_TRU".equalsIgnoreCase(rr.getType()) || "TAM_VANG".equalsIgnoreCase(rr.getType())) {
                    AdminReportRow row = new AdminReportRow();
                    row.residentId = rr.getResidentId();
                    row.fullName = rr.getResidentName();
                    row.status = rr.getType();
                    row.note = "Từ " + FormatUtil.formatDate(rr.getFromDate())
                            + (rr.getToDate() != null ? " đến " + FormatUtil.formatDate(rr.getToDate()) : "")
                            + (rr.getReason() != null ? " - " + rr.getReason() : "");
                    rows.add(row);
                }
            }
        } else if ("SU_KIEN_TIEM_PHONG".equalsIgnoreCase(reportType.trim())) {
            List<Resident> active = householdDAO.findAllActiveResidents();
            for (Resident r : active) {
                AdminReportRow row = new AdminReportRow();
                row.residentId = r.getId();
                row.fullName = r.getFullName();
                row.dateOfBirth = r.getDateOfBirth();
                row.gender = r.getGender();
                row.status = r.getStatus();
                row.note = (r.getDateOfBirth() == null) ? "CẦN XÁC MINH: Thiếu ngày sinh" : "Hợp lệ";
                rows.add(row);
            }
        } else {
            throw new IllegalArgumentException("Loại báo cáo không hợp lệ: " + reportType);
        }
        return rows;
    }

    public Path exportCsvReport(User actor, String reportCode, List<String> headers, List<List<String>> dataRows, Path outFile) throws IOException {
        User u = SessionContext.requireRole(actor, SessionContext.ROLE_ADMIN, SessionContext.ROLE_TREASURER);
        if (outFile.getParent() != null) {
            Files.createDirectories(outFile.getParent());
        }
        StringBuilder sb = new StringBuilder();
        sb.append(String.join(",", headers.stream().map(FormatUtil::escapeCsv).toList())).append("\n");
        for (List<String> row : dataRows) {
            sb.append(String.join(",", row.stream().map(FormatUtil::escapeCsv).toList())).append("\n");
        }
        Files.writeString(outFile, sb.toString(), StandardCharsets.UTF_8);
        systemService.logActionSafe(u.getId(), "REPORT_EXPORT", reportCode, outFile.getFileName().toString() + " (" + dataRows.size() + " rows)", false);
        return outFile;
    }
}
