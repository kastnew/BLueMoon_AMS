package com.bluemoon.model;

import java.math.BigDecimal;

/**
 * Thực thể Căn hộ (Ánh xạ bảng apartments - UC005, UC006).
 */
public class Apartment {
    private long id;
    private String apartmentNumber;
    private int floor;
    private BigDecimal area;
    private String status; // OCCUPIED, VACANT, INACTIVE

    public Apartment() {}

    public Apartment(long id, String apartmentNumber, int floor, BigDecimal area, String status) {
        this.id = id;
        this.apartmentNumber = apartmentNumber;
        this.floor = floor;
        this.area = area;
        this.status = status;
    }

    public long getId() { return id; }
    public void setId(long id) { this.id = id; }
    public String getApartmentNumber() { return apartmentNumber; }
    public void setApartmentNumber(String apartmentNumber) { this.apartmentNumber = apartmentNumber; }
    public int getFloor() { return floor; }
    public void setFloor(int floor) { this.floor = floor; }
    public BigDecimal getArea() { return area; }
    public void setArea(BigDecimal area) { this.area = area; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
}
