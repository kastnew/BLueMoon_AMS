package com.bluemoon.dao;

import com.bluemoon.model.DebtClosing;
import com.bluemoon.model.FeeCategory;
import com.bluemoon.model.Invoice;
import com.bluemoon.model.Payment;
import com.bluemoon.util.DatabaseConnection;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.Date;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.sql.Timestamp;
import java.sql.Types;
import java.util.ArrayList;
import java.util.List;

/**
 * Tầng DAO quản lý Khoản thu, Khoản phải thu, Thanh toán & Chốt công nợ (UC010 - UC016).
 */
public class FeeDAO {
    private static FeeCategory mapCategory(ResultSet rs) throws SQLException {
        FeeCategory fc = new FeeCategory();
        fc.setId(rs.getLong("id"));
        fc.setName(rs.getString("name"));
        fc.setType(rs.getString("type"));
        fc.setUnitPrice(rs.getBigDecimal("unit_price"));
        Date sd = rs.getDate("start_date");
        fc.setStartDate(sd != null ? sd.toLocalDate() : null);
        Date ed = rs.getDate("end_date");
        fc.setEndDate(ed != null ? ed.toLocalDate() : null);
        int dd = rs.getInt("due_day");
        fc.setDueDay(rs.wasNull() ? null : dd);
        fc.setStatus(rs.getString("status"));
        return fc;
    }

    private static Invoice mapInvoice(ResultSet rs) throws SQLException {
        Invoice inv = new Invoice();
        inv.setId(rs.getLong("id"));
        inv.setHouseholdId(rs.getLong("household_id"));
        inv.setFeeCategoryId(rs.getLong("fee_category_id"));
        inv.setBillingMonth(rs.getString("billing_month"));
        inv.setArea(rs.getBigDecimal("area"));
        inv.setAmount(rs.getBigDecimal("amount"));
        inv.setPreviousDebt(rs.getBigDecimal("previous_debt"));
        inv.setPaidAmount(rs.getBigDecimal("paid_amount"));
        Date dd = rs.getDate("due_date");
        inv.setDueDate(dd != null ? dd.toLocalDate() : null);
        inv.setStatus(rs.getString("status"));
        return inv;
    }

    private static Payment mapPayment(ResultSet rs) throws SQLException {
        Payment p = new Payment();
        p.setId(rs.getLong("id"));
        p.setReceiptCode(rs.getString("receipt_code"));
        p.setHouseholdId(rs.getLong("household_id"));
        long invId = rs.getLong("invoice_id");
        p.setInvoiceId(rs.wasNull() ? null : invId);
        p.setFeeCategoryId(rs.getLong("fee_category_id"));
        p.setAmount(rs.getBigDecimal("amount"));
        p.setMethod(rs.getString("method"));
        p.setReferenceCode(rs.getString("reference_code"));
        Timestamp ts = rs.getTimestamp("paid_at");
        p.setPaidAt(ts != null ? ts.toInstant() : null);
        long colId = rs.getLong("collector_id");
        p.setCollectorId(rs.wasNull() ? null : colId);
        p.setStatus(rs.getString("status"));
        return p;
    }

    // --- FEE CATEGORIES ---
    public FeeCategory createFeeCategory(Connection conn, FeeCategory fc) throws SQLException {
        String sql = "INSERT INTO fee_categories (name, type, unit_price, start_date, end_date, due_day, status) VALUES (?, ?, ?, ?, ?, ?, ?)";
        try (PreparedStatement ps = conn.prepareStatement(sql, Statement.RETURN_GENERATED_KEYS)) {
            ps.setString(1, fc.getName());
            ps.setString(2, fc.getType());
            ps.setBigDecimal(3, fc.getUnitPrice());
            ps.setDate(4, Date.valueOf(fc.getStartDate()));
            if (fc.getEndDate() != null) ps.setDate(5, Date.valueOf(fc.getEndDate()));
            else ps.setNull(5, Types.DATE);
            if (fc.getDueDay() != null) ps.setInt(6, fc.getDueDay());
            else ps.setNull(6, Types.INTEGER);
            ps.setString(7, fc.getStatus());
            ps.executeUpdate();
            try (ResultSet keys = ps.getGeneratedKeys()) {
                if (keys.next()) fc.setId(keys.getLong(1));
            }
            return fc;
        }
    }

    public void updateFeeCategory(Connection conn, FeeCategory fc) throws SQLException {
        String sql = "UPDATE fee_categories SET name = ?, type = ?, unit_price = ?, start_date = ?, end_date = ?, due_day = ?, status = ? WHERE id = ?";
        try (PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setString(1, fc.getName());
            ps.setString(2, fc.getType());
            ps.setBigDecimal(3, fc.getUnitPrice());
            ps.setDate(4, Date.valueOf(fc.getStartDate()));
            if (fc.getEndDate() != null) ps.setDate(5, Date.valueOf(fc.getEndDate()));
            else ps.setNull(5, Types.DATE);
            if (fc.getDueDay() != null) ps.setInt(6, fc.getDueDay());
            else ps.setNull(6, Types.INTEGER);
            ps.setString(7, fc.getStatus());
            ps.setLong(8, fc.getId());
            ps.executeUpdate();
        }
    }

    public FeeCategory findFeeCategoryById(long id) throws SQLException {
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement("SELECT * FROM fee_categories WHERE id = ?")) {
            ps.setLong(1, id);
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next() ? mapCategory(rs) : null;
            }
        }
    }

    public List<FeeCategory> findAllFeeCategories(String type, String status) throws SQLException {
        StringBuilder sb = new StringBuilder("SELECT * FROM fee_categories WHERE 1=1");
        List<Object> params = new ArrayList<>();
        if (type != null && !type.isBlank()) {
            sb.append(" AND type = ?");
            params.add(type.trim());
        }
        if (status != null && !status.isBlank()) {
            sb.append(" AND status = ?");
            params.add(status.trim());
        }
        sb.append(" ORDER BY id ASC");
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement(sb.toString())) {
            for (int i = 0; i < params.size(); i++) ps.setObject(i + 1, params.get(i));
            List<FeeCategory> list = new ArrayList<>();
            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) list.add(mapCategory(rs));
            }
            return list;
        }
    }

    public boolean hasIssuedInvoices(long feeCategoryId) throws SQLException {
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement("SELECT 1 FROM invoices WHERE fee_category_id = ? LIMIT 1")) {
            ps.setLong(1, feeCategoryId);
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next();
            }
        }
    }

    // --- INVOICES ---
    public boolean existsInvoice(Connection conn, long householdId, long feeCategoryId, String billingMonth) throws SQLException {
        String sql = "SELECT 1 FROM invoices WHERE household_id = ? AND fee_category_id = ? AND billing_month = ? LIMIT 1";
        try (PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setLong(1, householdId);
            ps.setLong(2, feeCategoryId);
            ps.setString(3, billingMonth);
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next();
            }
        }
    }

    public BigDecimal findPreviousUnpaidDebt(Connection conn, long householdId, long feeCategoryId, String beforeBillingMonth) throws SQLException {
        String sql = "SELECT COALESCE(SUM(amount - paid_amount), 0.00) FROM invoices "
                + "WHERE household_id = ? AND fee_category_id = ? AND billing_month < ? AND status IN ('UNPAID', 'PARTIAL')";
        try (PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setLong(1, householdId);
            ps.setLong(2, feeCategoryId);
            ps.setString(3, beforeBillingMonth);
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next() ? rs.getBigDecimal(1) : BigDecimal.ZERO;
            }
        }
    }

    public void insertInvoicesBatch(Connection conn, List<Invoice> invoices) throws SQLException {
        String sql = "INSERT INTO invoices (household_id, fee_category_id, billing_month, area, amount, previous_debt, paid_amount, due_date, status) "
                + "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)";
        try (PreparedStatement ps = conn.prepareStatement(sql, Statement.RETURN_GENERATED_KEYS)) {
            for (Invoice inv : invoices) {
                ps.setLong(1, inv.getHouseholdId());
                ps.setLong(2, inv.getFeeCategoryId());
                ps.setString(3, inv.getBillingMonth());
                ps.setBigDecimal(4, inv.getArea());
                ps.setBigDecimal(5, inv.getAmount());
                ps.setBigDecimal(6, inv.getPreviousDebt());
                ps.setBigDecimal(7, inv.getPaidAmount());
                ps.setDate(8, Date.valueOf(inv.getDueDate()));
                ps.setString(9, inv.getStatus());
                ps.addBatch();
            }
            ps.executeBatch();
            try (ResultSet keys = ps.getGeneratedKeys()) {
                int idx = 0;
                while (keys.next() && idx < invoices.size()) {
                    invoices.get(idx++).setId(keys.getLong(1));
                }
            }
        }
    }

    public Invoice findInvoiceById(long id) throws SQLException {
        try (Connection conn = DatabaseConnection.getConnection()) {
            return findInvoiceById(conn, id);
        }
    }

    public Invoice findInvoiceById(Connection conn, long id) throws SQLException {
        String sql = "SELECT i.*, h.household_code, fc.name AS fee_name FROM invoices i "
                + "JOIN households h ON i.household_id = h.id "
                + "JOIN fee_categories fc ON i.fee_category_id = fc.id WHERE i.id = ?";
        try (PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setLong(1, id);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) return null;
                Invoice inv = mapInvoice(rs);
                inv.setHouseholdCode(rs.getString("household_code"));
                inv.setFeeName(rs.getString("fee_name"));
                return inv;
            }
        }
    }

    public List<Invoice> findInvoices(Long householdId, String fromMonth, String toMonth, Long feeCategoryId, String status) throws SQLException {
        StringBuilder sb = new StringBuilder(
                "SELECT i.*, h.household_code, fc.name AS fee_name FROM invoices i "
                + "JOIN households h ON i.household_id = h.id "
                + "JOIN fee_categories fc ON i.fee_category_id = fc.id WHERE 1=1");
        List<Object> params = new ArrayList<>();
        if (householdId != null) {
            sb.append(" AND i.household_id = ?");
            params.add(householdId);
        }
        if (fromMonth != null && !fromMonth.isBlank()) {
            sb.append(" AND i.billing_month >= ?");
            params.add(fromMonth.trim());
        }
        if (toMonth != null && !toMonth.isBlank()) {
            sb.append(" AND i.billing_month <= ?");
            params.add(toMonth.trim());
        }
        if (feeCategoryId != null) {
            sb.append(" AND i.fee_category_id = ?");
            params.add(feeCategoryId);
        }
        if (status != null && !status.isBlank()) {
            sb.append(" AND i.status = ?");
            params.add(status.trim());
        }
        sb.append(" ORDER BY i.billing_month DESC, i.id ASC");

        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement(sb.toString())) {
            for (int i = 0; i < params.size(); i++) ps.setObject(i + 1, params.get(i));
            List<Invoice> list = new ArrayList<>();
            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    Invoice inv = mapInvoice(rs);
                    inv.setHouseholdCode(rs.getString("household_code"));
                    inv.setFeeName(rs.getString("fee_name"));
                    list.add(inv);
                }
            }
            return list;
        }
    }

    public List<Invoice> findUnpaidByPeriod(String billingPeriod) throws SQLException {
        String sql = "SELECT i.*, h.household_code, fc.name AS fee_name FROM invoices i "
                + "JOIN households h ON i.household_id = h.id "
                + "JOIN fee_categories fc ON i.fee_category_id = fc.id "
                + "WHERE i.billing_month = ? AND i.status IN ('UNPAID', 'PARTIAL') ORDER BY i.household_id ASC";
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setString(1, billingPeriod);
            List<Invoice> list = new ArrayList<>();
            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    Invoice inv = mapInvoice(rs);
                    inv.setHouseholdCode(rs.getString("household_code"));
                    inv.setFeeName(rs.getString("fee_name"));
                    list.add(inv);
                }
            }
            return list;
        }
    }

    public void updateInvoicePayment(Connection conn, long invoiceId, BigDecimal paidAmount, String status) throws SQLException {
        String sql = "UPDATE invoices SET paid_amount = ?, status = ? WHERE id = ?";
        try (PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setBigDecimal(1, paidAmount);
            ps.setString(2, status);
            ps.setLong(3, invoiceId);
            ps.executeUpdate();
        }
    }

    // --- PAYMENTS ---
    public Payment insertPayment(Connection conn, Payment p) throws SQLException {
        String sql = "INSERT INTO payments (receipt_code, household_id, invoice_id, fee_category_id, amount, method, reference_code, paid_at, collector_id, status) "
                + "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)";
        try (PreparedStatement ps = conn.prepareStatement(sql, Statement.RETURN_GENERATED_KEYS)) {
            ps.setString(1, p.getReceiptCode());
            ps.setLong(2, p.getHouseholdId());
            if (p.getInvoiceId() != null) ps.setLong(3, p.getInvoiceId());
            else ps.setNull(3, Types.BIGINT);
            ps.setLong(4, p.getFeeCategoryId());
            ps.setBigDecimal(5, p.getAmount());
            ps.setString(6, p.getMethod());
            if (p.getReferenceCode() != null && !p.getReferenceCode().isBlank()) ps.setString(7, p.getReferenceCode().trim());
            else ps.setNull(7, Types.VARCHAR);
            ps.setTimestamp(8, Timestamp.from(p.getPaidAt()));
            if (p.getCollectorId() != null) ps.setLong(9, p.getCollectorId());
            else ps.setNull(9, Types.BIGINT);
            ps.setString(10, p.getStatus());
            ps.executeUpdate();
            try (ResultSet keys = ps.getGeneratedKeys()) {
                if (keys.next()) p.setId(keys.getLong(1));
            }
            return p;
        }
    }

    public boolean existsConfirmedReference(Connection conn, String referenceCode) throws SQLException {
        if (referenceCode == null || referenceCode.isBlank()) return false;
        String sql = "SELECT 1 FROM payments WHERE reference_code = ? AND status = 'CONFIRMED' LIMIT 1";
        try (PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setString(1, referenceCode.trim());
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next();
            }
        }
    }

    public Payment findPaymentById(Connection conn, long id) throws SQLException {
        String sql = "SELECT p.*, h.household_code, fc.name AS fee_name FROM payments p "
                + "JOIN households h ON p.household_id = h.id "
                + "JOIN fee_categories fc ON p.fee_category_id = fc.id WHERE p.id = ?";
        try (PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setLong(1, id);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) return null;
                Payment p = mapPayment(rs);
                p.setHouseholdCode(rs.getString("household_code"));
                p.setFeeName(rs.getString("fee_name"));
                return p;
            }
        }
    }

    public List<Payment> findPayments(Long householdId, String status) throws SQLException {
        StringBuilder sb = new StringBuilder(
                "SELECT p.*, h.household_code, fc.name AS fee_name FROM payments p "
                + "JOIN households h ON p.household_id = h.id "
                + "JOIN fee_categories fc ON p.fee_category_id = fc.id WHERE 1=1");
        List<Object> params = new ArrayList<>();
        if (householdId != null) {
            sb.append(" AND p.household_id = ?");
            params.add(householdId);
        }
        if (status != null && !status.isBlank()) {
            sb.append(" AND p.status = ?");
            params.add(status.trim());
        }
        sb.append(" ORDER BY p.id DESC");
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement(sb.toString())) {
            for (int i = 0; i < params.size(); i++) ps.setObject(i + 1, params.get(i));
            List<Payment> list = new ArrayList<>();
            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    Payment p = mapPayment(rs);
                    p.setHouseholdCode(rs.getString("household_code"));
                    p.setFeeName(rs.getString("fee_name"));
                    list.add(p);
                }
            }
            return list;
        }
    }

    public void updatePaymentStatus(Connection conn, long paymentId, String status, Long collectorId) throws SQLException {
        String sql = "UPDATE payments SET status = ?, collector_id = ? WHERE id = ?";
        try (PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setString(1, status);
            if (collectorId != null) ps.setLong(2, collectorId);
            else ps.setNull(2, Types.BIGINT);
            ps.setLong(3, paymentId);
            ps.executeUpdate();
        }
    }

    public int countPendingReconciliation() throws SQLException {
        String sql = "SELECT COUNT(*) FROM payments WHERE status = 'PENDING_RECONCILIATION'";
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement(sql);
             ResultSet rs = ps.executeQuery()) {
            return rs.next() ? rs.getInt(1) : 0;
        }
    }

    // --- DEBT CLOSINGS ---
    public boolean existsDebtClosing(String billingMonth) throws SQLException {
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement("SELECT 1 FROM debt_closings WHERE billing_month = ? LIMIT 1")) {
            ps.setString(1, billingMonth);
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next();
            }
        }
    }

    public DebtClosing insertDebtClosing(Connection conn, DebtClosing dc) throws SQLException {
        String sql = "INSERT INTO debt_closings (billing_month, total_receivable, total_collected, total_remaining, closed_by) VALUES (?, ?, ?, ?, ?)";
        try (PreparedStatement ps = conn.prepareStatement(sql, Statement.RETURN_GENERATED_KEYS)) {
            ps.setString(1, dc.getBillingMonth());
            ps.setBigDecimal(2, dc.getTotalReceivable());
            ps.setBigDecimal(3, dc.getTotalCollected());
            ps.setBigDecimal(4, dc.getTotalRemaining());
            ps.setLong(5, dc.getClosedBy());
            ps.executeUpdate();
            try (ResultSet keys = ps.getGeneratedKeys()) {
                if (keys.next()) dc.setId(keys.getLong(1));
            }
            return dc;
        }
    }

    public List<DebtClosing> findAllDebtClosings() throws SQLException {
        String sql = "SELECT * FROM debt_closings ORDER BY billing_month DESC";
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement(sql);
             ResultSet rs = ps.executeQuery()) {
            List<DebtClosing> list = new ArrayList<>();
            while (rs.next()) {
                DebtClosing dc = new DebtClosing();
                dc.setId(rs.getLong("id"));
                dc.setBillingMonth(rs.getString("billing_month"));
                dc.setTotalReceivable(rs.getBigDecimal("total_receivable"));
                dc.setTotalCollected(rs.getBigDecimal("total_collected"));
                dc.setTotalRemaining(rs.getBigDecimal("total_remaining"));
                dc.setClosedBy(rs.getLong("closed_by"));
                Timestamp ts = rs.getTimestamp("closed_at");
                dc.setClosedAt(ts != null ? ts.toInstant() : null);
                list.add(dc);
            }
            return list;
        }
    }
}
