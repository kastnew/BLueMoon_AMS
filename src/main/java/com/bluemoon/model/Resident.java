package com.bluemoon.model;

import java.time.LocalDate;

/**
 * Thực thể Nhân khẩu (Ánh xạ bảng residents - UC005, UC006).
 */
public class Resident {
    private long id;
    private String fullName;
    private LocalDate dateOfBirth;
    private String gender;
    private String idNumber;
    private String relationship;
    private long householdId;
    private String status; // THUONG_TRU, TAM_TRU, TAM_VANG, CHUYEN_DI, INACTIVE

    public Resident() {}

    public long getId() { return id; }
    public void setId(long id) { this.id = id; }
    public String getFullName() { return fullName; }
    public void setFullName(String fullName) { this.fullName = fullName; }
    public LocalDate getDateOfBirth() { return dateOfBirth; }
    public void setDateOfBirth(LocalDate dateOfBirth) { this.dateOfBirth = dateOfBirth; }
    public String getGender() { return gender; }
    public void setGender(String gender) { this.gender = gender; }
    public String getIdNumber() { return idNumber; }
    public void setIdNumber(String idNumber) { this.idNumber = idNumber; }
    public String getRelationship() { return relationship; }
    public void setRelationship(String relationship) { this.relationship = relationship; }
    public long getHouseholdId() { return householdId; }
    public void setHouseholdId(long householdId) { this.householdId = householdId; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
}
