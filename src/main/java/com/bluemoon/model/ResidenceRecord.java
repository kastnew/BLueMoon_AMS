package com.bluemoon.model;

import java.time.LocalDate;

/**
 * Thực thể Hồ sơ cư trú / Biến động nhân khẩu (Ánh xạ bảng residence_records - UC005, UC006, UC009).
 */
public class ResidenceRecord {
    private long id;
    private long residentId;
    private String type; // TAM_TRU, TAM_VANG, CHUYEN_DEN, CHUYEN_DI, THAY_DOI
    private LocalDate fromDate;
    private LocalDate toDate;
    private String reason;
    private String residentName;

    public ResidenceRecord() {}

    public long getId() { return id; }
    public void setId(long id) { this.id = id; }
    public long getResidentId() { return residentId; }
    public void setResidentId(long residentId) { this.residentId = residentId; }
    public String getType() { return type; }
    public void setType(String type) { this.type = type; }
    public LocalDate getFromDate() { return fromDate; }
    public void setFromDate(LocalDate fromDate) { this.fromDate = fromDate; }
    public LocalDate getToDate() { return toDate; }
    public void setToDate(LocalDate toDate) { this.toDate = toDate; }
    public String getReason() { return reason; }
    public void setReason(String reason) { this.reason = reason; }
    public String getResidentName() { return residentName; }
    public void setResidentName(String residentName) { this.residentName = residentName; }
}
