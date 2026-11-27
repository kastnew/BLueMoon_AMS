package com.bluemoon.model;

/**
 * Thực thể Hộ gia đình (Ánh xạ bảng households - UC005, UC006).
 */
public class Household {
    private long id;
    private String householdCode;
    private long apartmentId;
    private Long headResidentId;
    private String phone;
    private String status; // ACTIVE, MOVED_OUT, INACTIVE

    // Trường hỗ trợ hiển thị khi JOIN
    private String apartmentNumber;
    private String headResidentName;

    public Household() {}

    public long getId() { return id; }
    public void setId(long id) { this.id = id; }
    public String getHouseholdCode() { return householdCode; }
    public void setHouseholdCode(String householdCode) { this.householdCode = householdCode; }
    public long getApartmentId() { return apartmentId; }
    public void setApartmentId(long apartmentId) { this.apartmentId = apartmentId; }
    public Long getHeadResidentId() { return headResidentId; }
    public void setHeadResidentId(Long headResidentId) { this.headResidentId = headResidentId; }
    public String getPhone() { return phone; }
    public void setPhone(String phone) { this.phone = phone; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public String getApartmentNumber() { return apartmentNumber; }
    public void setApartmentNumber(String apartmentNumber) { this.apartmentNumber = apartmentNumber; }
    public String getHeadResidentName() { return headResidentName; }
    public void setHeadResidentName(String headResidentName) { this.headResidentName = headResidentName; }
}
