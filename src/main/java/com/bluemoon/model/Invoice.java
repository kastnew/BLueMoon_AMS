package com.bluemoon.model;

import java.math.BigDecimal;
import java.time.LocalDate;

/**
 * Thực thể Khoản phải thu theo kỳ (Ánh xạ bảng invoices - UC011, UC012).
 */
public class Invoice {
    private long id;
    private long householdId;
    private long feeCategoryId;
    private String billingMonth; // YYYY-MM
    private BigDecimal area;
    private BigDecimal amount;
    private BigDecimal previousDebt;
    private BigDecimal paidAmount;
    private LocalDate dueDate;
    private String status; // UNPAID, PARTIAL, PAID, CLOSED

    // Hỗ trợ hiển thị JOIN
    private String householdCode;
    private String feeName;

    public Invoice() {}

    public long getId() { return id; }
    public void setId(long id) { this.id = id; }
    public long getHouseholdId() { return householdId; }
    public void setHouseholdId(long householdId) { this.householdId = householdId; }
    public long getFeeCategoryId() { return feeCategoryId; }
    public void setFeeCategoryId(long feeCategoryId) { this.feeCategoryId = feeCategoryId; }
    public String getBillingMonth() { return billingMonth; }
    public void setBillingMonth(String billingMonth) { this.billingMonth = billingMonth; }
    public BigDecimal getArea() { return area; }
    public void setArea(BigDecimal area) { this.area = area; }
    public BigDecimal getAmount() { return amount; }
    public void setAmount(BigDecimal amount) { this.amount = amount; }
    public BigDecimal getPreviousDebt() { return previousDebt; }
    public void setPreviousDebt(BigDecimal previousDebt) { this.previousDebt = previousDebt; }
    public BigDecimal getPaidAmount() { return paidAmount; }
    public void setPaidAmount(BigDecimal paidAmount) { this.paidAmount = paidAmount; }
    public LocalDate getDueDate() { return dueDate; }
    public void setDueDate(LocalDate dueDate) { this.dueDate = dueDate; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public String getHouseholdCode() { return householdCode; }
    public void setHouseholdCode(String householdCode) { this.householdCode = householdCode; }
    public String getFeeName() { return feeName; }
    public void setFeeName(String feeName) { this.feeName = feeName; }

    public BigDecimal getRemainingCurrentPeriod() {
        BigDecimal a = amount != null ? amount : BigDecimal.ZERO;
        BigDecimal p = paidAmount != null ? paidAmount : BigDecimal.ZERO;
        return a.subtract(p).max(BigDecimal.ZERO);
    }

    public BigDecimal getTotalRemainingWithPreviousDebt() {
        BigDecimal prev = previousDebt != null ? previousDebt : BigDecimal.ZERO;
        return getRemainingCurrentPeriod().add(prev);
    }
}
