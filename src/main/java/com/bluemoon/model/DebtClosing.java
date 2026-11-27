package com.bluemoon.model;

import java.math.BigDecimal;
import java.time.Instant;

/**
 * Thực thể Chốt công nợ theo kỳ (Ánh xạ bảng debt_closings - UC015).
 */
public class DebtClosing {
    private long id;
    private String billingMonth;
    private BigDecimal totalReceivable;
    private BigDecimal totalCollected;
    private BigDecimal totalRemaining;
    private long closedBy;
    private Instant closedAt;

    public DebtClosing() {}

    public long getId() { return id; }
    public void setId(long id) { this.id = id; }
    public String getBillingMonth() { return billingMonth; }
    public void setBillingMonth(String billingMonth) { this.billingMonth = billingMonth; }
    public BigDecimal getTotalReceivable() { return totalReceivable; }
    public void setTotalReceivable(BigDecimal totalReceivable) { this.totalReceivable = totalReceivable; }
    public BigDecimal getTotalCollected() { return totalCollected; }
    public void setTotalCollected(BigDecimal totalCollected) { this.totalCollected = totalCollected; }
    public BigDecimal getTotalRemaining() { return totalRemaining; }
    public void setTotalRemaining(BigDecimal totalRemaining) { this.totalRemaining = totalRemaining; }
    public long getClosedBy() { return closedBy; }
    public void setClosedBy(long closedBy) { this.closedBy = closedBy; }
    public Instant getClosedAt() { return closedAt; }
    public void setClosedAt(Instant closedAt) { this.closedAt = closedAt; }
}
