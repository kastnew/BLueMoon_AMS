package com.bluemoon.model;

import java.time.Instant;

/**
 * Thực thể Sao lưu dữ liệu (Ánh xạ bảng backups - UC020).
 */
public class BackupRecord {
    private long id;
    private String fileName;
    private String type; // AUTO, MANUAL
    private String status; // SUCCESS, FAILED, VERIFIED, CORRUPTED
    private Long createdBy;
    private Instant createdAt;

    public BackupRecord() {}

    public long getId() { return id; }
    public void setId(long id) { this.id = id; }
    public String getFileName() { return fileName; }
    public void setFileName(String fileName) { this.fileName = fileName; }
    public String getType() { return type; }
    public void setType(String type) { this.type = type; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public Long getCreatedBy() { return createdBy; }
    public void setCreatedBy(Long createdBy) { this.createdBy = createdBy; }
    public Instant getCreatedAt() { return createdAt; }
    public void setCreatedAt(Instant createdAt) { this.createdAt = createdAt; }
}
