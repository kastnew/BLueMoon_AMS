package com.bluemoon.model;

import java.math.BigDecimal;
import java.time.Instant;

/**
 * Thực thể Giao dịch thanh toán / đóng góp (Ánh xạ bảng payments - UC013, UC014).
 */
public class Payment {
    private long id;
    private String receiptCode;
    private long householdId;
    private Long invoiceId;
    private long feeCategoryId;
    private BigDecimal amount;
    private String method; // CASH, BANK_TRANSFER
    private String referenceCode;
    private Instant paidAt;
    private Long collectorId;
    private String status; // PENDING_RECONCILIATION, CONFIRMED, REJECTED

    // Hiển thị
    private String householdCode;
    private String feeName;

    public Payment() {}

    public long getId() { return id; }
    public void setId(long id) { this.id = id; }
    public String getReceiptCode() { return receiptCode; }
    public void setReceiptCode(String receiptCode) { this.receiptCode = receiptCode; }
    public long getHouseholdId() { return householdId; }
    public void setHouseholdId(long householdId) { this.householdId = householdId; }
    public Long getInvoiceId() { return invoiceId; }
    public void setInvoiceId(Long invoiceId) { this.invoiceId = invoiceId; }
    public long getFeeCategoryId() { return feeCategoryId; }
    public void setFeeCategoryId(long feeCategoryId) { this.feeCategoryId = feeCategoryId; }
    public BigDecimal getAmount() { return amount; }
    public void setAmount(BigDecimal amount) { this.amount = amount; }
    public String getMethod() { return method; }
    public void setMethod(String method) { this.method = method; }
    public String getReferenceCode() { return referenceCode; }
    public void setReferenceCode(String referenceCode) { this.referenceCode = referenceCode; }
    public Instant getPaidAt() { return paidAt; }
    public void setPaidAt(Instant paidAt) { this.paidAt = paidAt; }
    public Long getCollectorId() { return collectorId; }
    public void setCollectorId(Long collectorId) { this.collectorId = collectorId; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public String getHouseholdCode() { return householdCode; }
    public void setHouseholdCode(String householdCode) { this.householdCode = householdCode; }
    public String getFeeName() { return feeName; }
    public void setFeeName(String feeName) { this.feeName = feeName; }
}
