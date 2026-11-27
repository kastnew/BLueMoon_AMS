package com.bluemoon.model;

import java.time.Instant;

/**
 * Thực thể Nhật ký hoạt động và Cảnh báo truy cập bất thường (Ánh xạ bảng audit_logs - UC019).
 */
public class AuditLog {
    private long id;
    private Long userId;
    private String action;
    private String target;
    private String result;
    private boolean alert;
    private Instant createdAt;

    public AuditLog() {}

    public AuditLog(Long userId, String action, String target, String result, boolean alert) {
        this.userId = userId;
        this.action = action;
        this.target = target;
        this.result = result;
        this.alert = alert;
    }

    public long getId() { return id; }
    public void setId(long id) { this.id = id; }
    public Long getUserId() { return userId; }
    public void setUserId(Long userId) { this.userId = userId; }
    public String getAction() { return action; }
    public void setAction(String action) { this.action = action; }
    public String getTarget() { return target; }
    public void setTarget(String target) { this.target = target; }
    public String getResult() { return result; }
    public void setResult(String result) { this.result = result; }
    public boolean isAlert() { return alert; }
    public void setAlert(boolean alert) { this.alert = alert; }
    public Instant getCreatedAt() { return createdAt; }
    public void setCreatedAt(Instant createdAt) { this.createdAt = createdAt; }
}
