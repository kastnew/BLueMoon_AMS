package com.bluemoon.model;

import java.time.Instant;

/**
 * Thực thể Tài khoản (Ánh xạ bảng users - UC001 đến UC004).
 */
public class User {
    private long id;
    private String username;
    private String passwordHash;
    private String fullName;
    private String email;
    private String phone;
    private String role; // ADMIN_BQT, THU_QUY, CU_DAN
    private String status; // PENDING, ACTIVE, LOCKED, DISABLED, REJECTED
    private Long householdId;
    private int failedLoginAttempts;
    private Instant createdAt;

    public User() {}

    public long getId() { return id; }
    public void setId(long id) { this.id = id; }
    public String getUsername() { return username; }
    public void setUsername(String username) { this.username = username; }
    public String getPasswordHash() { return passwordHash; }
    public void setPasswordHash(String passwordHash) { this.passwordHash = passwordHash; }
    public String getFullName() { return fullName; }
    public void setFullName(String fullName) { this.fullName = fullName; }
    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
    public String getPhone() { return phone; }
    public void setPhone(String phone) { this.phone = phone; }
    public String getRole() { return role; }
    public void setRole(String role) { this.role = role; }
    public String getRoleCode() { return role; }
    public void setRoleCode(String roleCode) { this.role = roleCode; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public Long getHouseholdId() { return householdId; }
    public void setHouseholdId(Long householdId) { this.householdId = householdId; }
    public int getFailedLoginAttempts() { return failedLoginAttempts; }
    public void setFailedLoginAttempts(int failedLoginAttempts) { this.failedLoginAttempts = failedLoginAttempts; }
    public Instant getCreatedAt() { return createdAt; }
    public void setCreatedAt(Instant createdAt) { this.createdAt = createdAt; }
    public boolean isLocked() { return "LOCKED".equalsIgnoreCase(status); }
    public boolean isActive() { return "ACTIVE".equalsIgnoreCase(status); }
}
