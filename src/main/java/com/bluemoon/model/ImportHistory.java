package com.bluemoon.model;

import java.time.Instant;

/**
 * Thực thể Lịch sử nhập dữ liệu chuẩn hóa (Ánh xạ bảng import_histories - UC007).
 */
public class ImportHistory {
    private long id;
    private String dataType; // APARTMENT, HOUSEHOLD, RESIDENT
    private String fileName;
    private int validRows;
    private int errorRows;
    private long importedBy;
    private Instant createdAt;

    public ImportHistory() {}

    public long getId() { return id; }
    public void setId(long id) { this.id = id; }
    public String getDataType() { return dataType; }
    public void setDataType(String dataType) { this.dataType = dataType; }
    public String getFileName() { return fileName; }
    public void setFileName(String fileName) { this.fileName = fileName; }
    public int getValidRows() { return validRows; }
    public void setValidRows(int validRows) { this.validRows = validRows; }
    public int getErrorRows() { return errorRows; }
    public void setErrorRows(int errorRows) { this.errorRows = errorRows; }
    public long getImportedBy() { return importedBy; }
    public void setImportedBy(long importedBy) { this.importedBy = importedBy; }
    public Instant getCreatedAt() { return createdAt; }
    public void setCreatedAt(Instant createdAt) { this.createdAt = createdAt; }
}
