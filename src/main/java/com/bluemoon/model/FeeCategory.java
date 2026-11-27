package com.bluemoon.model;

import java.math.BigDecimal;
import java.time.LocalDate;

/**
 * Thực thể Danh mục Khoản thu (Ánh xạ bảng fee_categories - UC010).
 */
public class FeeCategory {
    private long id;
    private String name;
    private String type; // BAT_BUOC_DIEN_TICH, TU_NGUYEN
    private BigDecimal unitPrice;
    private LocalDate startDate;
    private LocalDate endDate;
    private Integer dueDay;
    private String status; // ACTIVE, INACTIVE

    public FeeCategory() {}

    public long getId() { return id; }
    public void setId(long id) { this.id = id; }
    public String getName() { return name; }
    public void setName(String name) { this.name = name; }
    public String getType() { return type; }
    public void setType(String type) { this.type = type; }
    public BigDecimal getUnitPrice() { return unitPrice; }
    public void setUnitPrice(BigDecimal unitPrice) { this.unitPrice = unitPrice; }
    public LocalDate getStartDate() { return startDate; }
    public void setStartDate(LocalDate startDate) { this.startDate = startDate; }
    public LocalDate getEndDate() { return endDate; }
    public void setEndDate(LocalDate endDate) { this.endDate = endDate; }
    public Integer getDueDay() { return dueDay; }
    public void setDueDay(Integer dueDay) { this.dueDay = dueDay; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
}
