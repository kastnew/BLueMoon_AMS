package com.bluemoon.service;

import com.bluemoon.dao.HouseholdDAO;
import com.bluemoon.model.Apartment;
import com.bluemoon.model.Household;
import com.bluemoon.model.ImportHistory;
import com.bluemoon.model.ResidenceRecord;
import com.bluemoon.model.Resident;
import com.bluemoon.model.User;
import com.bluemoon.util.DatabaseConnection;
import com.bluemoon.util.FormatUtil;
import com.bluemoon.util.SessionContext;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.SQLException;
import java.time.LocalDate;
import java.time.Period;
import java.util.ArrayList;
import java.util.List;

/**
 * Tầng Service xử lý Căn hộ, Hộ gia đình, Nhân khẩu, Cư trú & Nhập dữ liệu chuẩn hóa (UC005 - UC007).
 */
public class HouseholdService {
    public static class ImportPreviewResult {
        public int totalRows;
        public int validRows;
        public int errorRows;
        public List<String> errors = new ArrayList<>();
        public List<Object> parsedEntities = new ArrayList<>();
    }

    private final HouseholdDAO householdDAO = new HouseholdDAO();
    private final SystemService systemService = new SystemService();

    // Giữ nguyên hàm kiểm tra tuổi bầu cử (>= 18) phục vụ kiểm thử đơn vị & báo cáo
    public boolean isEligibleVoter(LocalDate dateOfBirth, LocalDate electionDate) {
        if (dateOfBirth == null || electionDate == null || dateOfBirth.isAfter(electionDate)) {
            return false;
        }
        return Period.between(dateOfBirth, electionDate).getYears() >= 18;
    }

    // --- UC005: Quản lý Căn hộ (BQT) ---
    public Apartment createApartment(User actor, String apartmentNumber, int floor, BigDecimal area, String status) throws SQLException {
        User admin = SessionContext.requireRole(actor, SessionContext.ROLE_ADMIN);
        if (apartmentNumber == null || apartmentNumber.isBlank() || area == null || area.compareTo(BigDecimal.ZERO) <= 0) {
            throw new IllegalArgumentException("Mã căn hộ và diện tích (> 0) không hợp lệ.");
        }
        if (householdDAO.findApartmentByNumber(apartmentNumber.trim()) != null) {
            throw new IllegalArgumentException("Số căn hộ đã tồn tại: " + apartmentNumber);
        }
        Apartment apt = new Apartment(0, apartmentNumber.trim(), floor, area, status != null ? status : "VACANT");
        try (Connection conn = DatabaseConnection.getConnection()) {
            conn.setAutoCommit(false);
            try {
                householdDAO.createApartment(conn, apt);
                systemService.logAction(conn, admin.getId(), "APARTMENT_CREATE", "apt:" + apt.getApartmentNumber(), "AREA:" + apt.getArea(), false);
                conn.commit();
                return apt;
            } catch (Exception ex) {
                conn.rollback();
                throw ex;
            }
        }
    }

    public Apartment updateApartment(User actor, long id, String apartmentNumber, int floor, BigDecimal area, String status) throws SQLException {
        User admin = SessionContext.requireRole(actor, SessionContext.ROLE_ADMIN);
        Apartment existing = householdDAO.findApartmentById(id);
        if (existing == null) throw new IllegalArgumentException("Không tìm thấy căn hộ #" + id);
        if (area == null || area.compareTo(BigDecimal.ZERO) <= 0) {
            throw new IllegalArgumentException("Diện tích căn hộ phải lớn hơn 0.");
        }
        existing.setApartmentNumber(apartmentNumber != null && !apartmentNumber.isBlank() ? apartmentNumber.trim() : existing.getApartmentNumber());
        existing.setFloor(floor);
        existing.setArea(area); // Không hồi tố hóa đơn đã phát hành (UC005 6d)
        if (status != null && !status.isBlank()) existing.setStatus(status);
        try (Connection conn = DatabaseConnection.getConnection()) {
            conn.setAutoCommit(false);
            try {
                householdDAO.updateApartment(conn, existing);
                systemService.logAction(conn, admin.getId(), "APARTMENT_UPDATE", "apt:" + existing.getApartmentNumber(), "AREA:" + existing.getArea(), false);
                conn.commit();
                return existing;
            } catch (Exception ex) {
                conn.rollback();
                throw ex;
            }
        }
    }

    public void deactivateApartment(User actor, long id) throws SQLException {
        User admin = SessionContext.requireRole(actor, SessionContext.ROLE_ADMIN);
        Apartment existing = householdDAO.findApartmentById(id);
        if (existing == null) throw new IllegalArgumentException("Không tìm thấy căn hộ #" + id);
        existing.setStatus("INACTIVE");
        try (Connection conn = DatabaseConnection.getConnection()) {
            conn.setAutoCommit(false);
            try {
                householdDAO.updateApartment(conn, existing);
                systemService.logAction(conn, admin.getId(), "APARTMENT_DEACTIVATE", "apt:" + existing.getApartmentNumber(), "INACTIVE", false);
                conn.commit();
            } catch (Exception ex) {
                conn.rollback();
                throw ex;
            }
        }
    }

    // --- UC005: Quản lý Hộ gia đình (BQT) ---
    public Household createHousehold(User actor, String householdCode, long apartmentId, String phone) throws SQLException {
        User admin = SessionContext.requireRole(actor, SessionContext.ROLE_ADMIN);
        if (householdCode == null || householdCode.isBlank()) {
            throw new IllegalArgumentException("Mã hộ không được để trống.");
        }
        Apartment apt = householdDAO.findApartmentById(apartmentId);
        if (apt == null) {
            throw new IllegalArgumentException("Căn hộ không tồn tại.");
        }
        if (householdDAO.findHouseholdByCode(householdCode.trim()) != null) {
            throw new IllegalArgumentException("Mã hộ đã tồn tại: " + householdCode);
        }
        Household hh = new Household();
        hh.setHouseholdCode(householdCode.trim());
        hh.setApartmentId(apartmentId);
        hh.setPhone(phone);
        hh.setStatus("ACTIVE");
        try (Connection conn = DatabaseConnection.getConnection()) {
            conn.setAutoCommit(false);
            try {
                householdDAO.createHousehold(conn, hh);
                apt.setStatus("OCCUPIED");
                householdDAO.updateApartment(conn, apt);
                systemService.logAction(conn, admin.getId(), "HOUSEHOLD_CREATE", "hh:" + hh.getHouseholdCode(), "APT:" + apt.getApartmentNumber(), false);
                conn.commit();
                return hh;
            } catch (Exception ex) {
                conn.rollback();
                throw ex;
            }
        }
    }

    public Household updateHousehold(User actor, long householdId, Long headResidentId, String phone, String status) throws SQLException {
        User admin = SessionContext.requireRole(actor, SessionContext.ROLE_ADMIN);
        Household hh = householdDAO.findHouseholdById(householdId);
        if (hh == null) throw new IllegalArgumentException("Không tìm thấy hộ #" + householdId);
        if (headResidentId != null) {
            Resident head = householdDAO.findResidentById(headResidentId);
            if (head == null || head.getHouseholdId() != householdId) {
                throw new IllegalArgumentException("Chủ hộ phải là nhân khẩu thuộc hộ này.");
            }
            hh.setHeadResidentId(headResidentId);
        }
        if (phone != null) hh.setPhone(phone.trim());
        if (status != null && !status.isBlank()) hh.setStatus(status.trim());
        try (Connection conn = DatabaseConnection.getConnection()) {
            conn.setAutoCommit(false);
            try {
                householdDAO.updateHousehold(conn, hh);
                systemService.logAction(conn, admin.getId(), "HOUSEHOLD_UPDATE", "hh:" + hh.getHouseholdCode(), "STATUS:" + hh.getStatus(), false);
                conn.commit();
                return hh;
            } catch (Exception ex) {
                conn.rollback();
                throw ex;
            }
        }
    }

    // --- UC005: Quản lý Nhân khẩu & Biến động cư trú (BQT) ---
    public Resident createResident(User actor, long householdId, String fullName, LocalDate dob,
                                   String gender, String idNumber, String relationship, String status) throws SQLException {
        User admin = SessionContext.requireRole(actor, SessionContext.ROLE_ADMIN);
        if (fullName == null || fullName.isBlank()) {
            throw new IllegalArgumentException("Họ tên nhân khẩu không được để trống.");
        }
        if (dob != null && dob.isAfter(LocalDate.now())) {
            throw new IllegalArgumentException("Ngày sinh không được ở tương lai.");
        }
        Household hh = householdDAO.findHouseholdById(householdId);
        if (hh == null) throw new IllegalArgumentException("Hộ gia đình không tồn tại.");
        if (idNumber != null && !idNumber.isBlank() && householdDAO.findResidentByIdNumber(idNumber.trim()) != null) {
            throw new IllegalArgumentException("Số định danh/CCCD đã tồn tại: " + idNumber);
        }

        Resident res = new Resident();
        res.setHouseholdId(householdId);
        res.setFullName(fullName.trim());
        res.setDateOfBirth(dob);
        res.setGender(gender);
        res.setIdNumber(idNumber != null && !idNumber.isBlank() ? idNumber.trim() : null);
        res.setRelationship(relationship);
        res.setStatus(status != null && !status.isBlank() ? status : "THUONG_TRU");

        try (Connection conn = DatabaseConnection.getConnection()) {
            conn.setAutoCommit(false);
            try {
                householdDAO.createResident(conn, res);
                if ("Chủ hộ".equalsIgnoreCase(relationship) && hh.getHeadResidentId() == null) {
                    hh.setHeadResidentId(res.getId());
                    householdDAO.updateHousehold(conn, hh);
                }
                ResidenceRecord rec = new ResidenceRecord();
                rec.setResidentId(res.getId());
                rec.setType("CHUYEN_DEN");
                rec.setFromDate(LocalDate.now());
                rec.setReason("Thêm nhân khẩu vào hộ " + hh.getHouseholdCode());
                householdDAO.createResidenceRecord(conn, rec);
                systemService.logAction(conn, admin.getId(), "RESIDENT_CREATE", "resident:" + res.getId(), res.getFullName(), false);
                conn.commit();
                return res;
            } catch (Exception ex) {
                conn.rollback();
                throw ex;
            }
        }
    }

    public Resident updateResident(User actor, Resident updated) throws SQLException {
        User admin = SessionContext.requireRole(actor, SessionContext.ROLE_ADMIN);
        Resident existing = householdDAO.findResidentById(updated.getId());
        if (existing == null) throw new IllegalArgumentException("Không tìm thấy nhân khẩu #" + updated.getId());
        if (updated.getDateOfBirth() != null && updated.getDateOfBirth().isAfter(LocalDate.now())) {
            throw new IllegalArgumentException("Ngày sinh không được ở tương lai.");
        }
        try (Connection conn = DatabaseConnection.getConnection()) {
            conn.setAutoCommit(false);
            try {
                householdDAO.updateResident(conn, updated);
                systemService.logAction(conn, admin.getId(), "RESIDENT_UPDATE", "resident:" + updated.getId(), updated.getFullName(), false);
                conn.commit();
                return updated;
            } catch (Exception ex) {
                conn.rollback();
                throw ex;
            }
        }
    }

    public ResidenceRecord recordResidenceEvent(User actor, long residentId, String type, LocalDate fromDate, LocalDate toDate, String reason) throws SQLException {
        User admin = SessionContext.requireRole(actor, SessionContext.ROLE_ADMIN);
        Resident res = householdDAO.findResidentById(residentId);
        if (res == null) throw new IllegalArgumentException("Không tìm thấy nhân khẩu #" + residentId);
        if (fromDate == null) throw new IllegalArgumentException("Ngày hiệu lực không được để trống.");
        if (toDate != null && fromDate.isAfter(toDate)) {
            throw new IllegalArgumentException("Từ ngày không được sau đến ngày.");
        }

        ResidenceRecord rec = new ResidenceRecord();
        rec.setResidentId(residentId);
        rec.setType(type);
        rec.setFromDate(fromDate);
        rec.setToDate(toDate);
        rec.setReason(reason);

        try (Connection conn = DatabaseConnection.getConnection()) {
            conn.setAutoCommit(false);
            try {
                householdDAO.createResidenceRecord(conn, rec);
                if ("TAM_TRU".equalsIgnoreCase(type) || "TAM_VANG".equalsIgnoreCase(type) || "CHUYEN_DI".equalsIgnoreCase(type)) {
                    res.setStatus(type.toUpperCase());
                    householdDAO.updateResident(conn, res);
                }
                systemService.logAction(conn, admin.getId(), "RESIDENCE_EVENT", "resident:" + residentId, type + ":" + fromDate, false);
                conn.commit();
                return rec;
            } catch (Exception ex) {
                conn.rollback();
                throw ex;
            }
        }
    }

    // --- UC006: Tra cứu thông tin căn hộ, hộ gia đình và nhân khẩu theo quyền ---
    public List<Apartment> lookupApartments(User actor, String keyword) throws SQLException {
        User u = SessionContext.requireActiveUser(actor);
        if (SessionContext.isResident(u)) {
            if (u.getHouseholdId() == null) return List.of();
            Household hh = householdDAO.findHouseholdById(u.getHouseholdId());
            if (hh == null) return List.of();
            Apartment apt = householdDAO.findApartmentById(hh.getApartmentId());
            return apt != null ? List.of(apt) : List.of();
        }
        return householdDAO.findAllApartments(keyword);
    }

    public List<Household> lookupHouseholds(User actor, String keyword) throws SQLException {
        User u = SessionContext.requireActiveUser(actor);
        if (SessionContext.isResident(u)) {
            if (u.getHouseholdId() == null) return List.of();
            Household own = householdDAO.findHouseholdById(u.getHouseholdId());
            return own != null ? List.of(own) : List.of();
        }
        return householdDAO.searchHouseholds(keyword);
    }

    public Household getHouseholdDetail(User actor, long householdId) throws SQLException {
        User u = SessionContext.requireActiveUser(actor);
        if (SessionContext.isResident(u) && (u.getHouseholdId() == null || u.getHouseholdId() != householdId)) {
            systemService.logActionSafe(u.getId(), "ACCESS_DENIED", "household:" + householdId, "CROSS_HOUSEHOLD_ACCESS", true);
            throw new SecurityException("Cư dân chỉ được phép xem hồ sơ hộ gia đình của chính mình.");
        }
        Household hh = householdDAO.findHouseholdById(householdId);
        if (hh == null) throw new IllegalArgumentException("Không tìm thấy hộ #" + householdId);
        return hh;
    }

    public List<Resident> lookupResidents(User actor, Long householdId, String keyword, String status) throws SQLException {
        User u = SessionContext.requireActiveUser(actor);
        Long effectiveHh = householdId;
        if (SessionContext.isResident(u)) {
            if (u.getHouseholdId() == null) throw new SecurityException("Tài khoản chưa liên kết hộ.");
            if (householdId != null && !householdId.equals(u.getHouseholdId())) {
                systemService.logActionSafe(u.getId(), "ACCESS_DENIED", "household:" + householdId, "CROSS_HOUSEHOLD_RESIDENT_LOOKUP", true);
                throw new SecurityException("Cư dân không được tra cứu nhân khẩu của hộ khác.");
            }
            effectiveHh = u.getHouseholdId();
        }
        List<Resident> list = householdDAO.searchResidents(effectiveHh, keyword, status);
        // Thủ quỹ/Kế toán không xem CCCD đầy đủ (UC006 Nguồn / lưu ý)
        if (SessionContext.isTreasurer(u)) {
            for (Resident r : list) {
                r.setIdNumber(FormatUtil.maskIdNumber(r.getIdNumber()));
            }
        }
        return list;
    }

    public List<ResidenceRecord> lookupResidenceRecords(User actor, Long residentId, String type, LocalDate activeOnDate) throws SQLException {
        User u = SessionContext.requireActiveUser(actor);
        if (SessionContext.isTreasurer(u)) {
            throw new SecurityException("Thủ quỹ không có quyền tra cứu chi tiết hồ sơ tạm trú/tạm vắng.");
        }
        if (SessionContext.isResident(u) && residentId != null) {
            Resident r = householdDAO.findResidentById(residentId);
            if (r == null || u.getHouseholdId() == null || r.getHouseholdId() != u.getHouseholdId()) {
                systemService.logActionSafe(u.getId(), "ACCESS_DENIED", "resident:" + residentId, "CROSS_HOUSEHOLD_RECORD", true);
                throw new SecurityException("Không có quyền xem hồ sơ cư trú của hộ khác.");
            }
        }
        return householdDAO.findResidenceRecords(residentId, type, activeOnDate);
    }

    // --- UC007: Nhập dữ liệu từ biểu mẫu chuẩn hóa (CSV) ---
    public ImportPreviewResult previewCsvImport(User actor, String dataType, String csvContent) throws SQLException {
        SessionContext.requireRole(actor, SessionContext.ROLE_ADMIN);
        if (csvContent == null || csvContent.isBlank()) {
            throw new IllegalArgumentException("Nội dung tệp nhập liệu trống.");
        }
        String[] lines = csvContent.replace("\r\n", "\n").split("\n");
        ImportPreviewResult res = new ImportPreviewResult();
        if (lines.length < 2) {
            res.errors.add("Tệp phải có dòng tiêu đề và ít nhất 1 dòng dữ liệu.");
            res.errorRows = 1;
            return res;
        }
        List<String> headers = FormatUtil.parseCsvLine(lines[0]);
        for (int i = 1; i < lines.length; i++) {
            String raw = lines[i].trim();
            if (raw.isEmpty()) continue;
            res.totalRows++;
            List<String> cols = FormatUtil.parseCsvLine(raw);
            try {
                if ("APARTMENT".equalsIgnoreCase(dataType)) {
                    if (headers.size() < 4 || cols.size() < 4) throw new IllegalArgumentException("Thiếu cột (cần: apartmentNumber,floor,area,status)");
                    String num = cols.get(0);
                    int floor = Integer.parseInt(cols.get(1));
                    BigDecimal area = new BigDecimal(cols.get(2));
                    String st = cols.get(3).isBlank() ? "VACANT" : cols.get(3);
                    if (num.isBlank() || area.compareTo(BigDecimal.ZERO) <= 0) throw new IllegalArgumentException("Số căn hộ hoặc diện tích không hợp lệ");
                    if (householdDAO.findApartmentByNumber(num) != null) throw new IllegalArgumentException("Trùng số căn hộ " + num);
                    res.parsedEntities.add(new Apartment(0, num, floor, area, st));
                    res.validRows++;
                } else if ("RESIDENT".equalsIgnoreCase(dataType)) {
                    if (headers.size() < 7 || cols.size() < 7) throw new IllegalArgumentException("Thiếu cột (cần: fullName,dateOfBirth,gender,idNumber,relationship,householdCode,status)");
                    String fullName = cols.get(0);
                    LocalDate dob = cols.get(1).isBlank() ? null : LocalDate.parse(cols.get(1));
                    String gender = cols.get(2);
                    String idNum = cols.get(3);
                    String rel = cols.get(4);
                    String hhCode = cols.get(5);
                    String st = cols.get(6).isBlank() ? "THUONG_TRU" : cols.get(6);
                    if (fullName.isBlank()) throw new IllegalArgumentException("Thiếu họ tên");
                    Household hh = householdDAO.findHouseholdByCode(hhCode);
                    if (hh == null) throw new IllegalArgumentException("Không tìm thấy mã hộ " + hhCode);
                    if (!idNum.isBlank() && householdDAO.findResidentByIdNumber(idNum) != null) throw new IllegalArgumentException("Trùng CCCD " + idNum);
                    Resident r = new Resident();
                    r.setFullName(fullName);
                    r.setDateOfBirth(dob);
                    r.setGender(gender);
                    r.setIdNumber(idNum.isBlank() ? null : idNum);
                    r.setRelationship(rel);
                    r.setHouseholdId(hh.getId());
                    r.setStatus(st);
                    res.parsedEntities.add(r);
                    res.validRows++;
                } else {
                    throw new IllegalArgumentException("Loại dữ liệu import chưa hỗ trợ: " + dataType);
                }
            } catch (Exception ex) {
                res.errorRows++;
                res.errors.add("Dòng " + (i + 1) + ": " + ex.getMessage());
            }
        }
        return res;
    }

    public ImportHistory executeCsvImport(User actor, String dataType, String fileName, String csvContent) throws SQLException {
        User admin = SessionContext.requireRole(actor, SessionContext.ROLE_ADMIN);
        ImportPreviewResult preview = previewCsvImport(admin, dataType, csvContent);
        if (preview.errorRows > 0) {
            throw new IllegalArgumentException("Biểu mẫu có " + preview.errorRows + " dòng lỗi: " + String.join("; ", preview.errors));
        }
        if (preview.validRows == 0) {
            throw new IllegalArgumentException("Không có dòng dữ liệu hợp lệ để nhập.");
        }

        try (Connection conn = DatabaseConnection.getConnection()) {
            conn.setAutoCommit(false);
            try {
                for (Object obj : preview.parsedEntities) {
                    if (obj instanceof Apartment apt) {
                        householdDAO.createApartment(conn, apt);
                    } else if (obj instanceof Resident r) {
                        householdDAO.createResident(conn, r);
                    }
                }
                ImportHistory ih = new ImportHistory();
                ih.setDataType(dataType.toUpperCase());
                ih.setFileName(fileName != null ? fileName : "import.csv");
                ih.setValidRows(preview.validRows);
                ih.setErrorRows(0);
                ih.setImportedBy(admin.getId());
                householdDAO.createImportHistory(conn, ih);
                systemService.logAction(conn, admin.getId(), "IMPORT_CSV", ih.getDataType() + ":" + ih.getFileName(), "VALID:" + preview.validRows, false);
                conn.commit();
                return ih;
            } catch (Exception ex) {
                conn.rollback();
                throw ex;
            }
        }
    }

    public List<ImportHistory> listImportHistories(User actor) throws SQLException {
        SessionContext.requireRole(actor, SessionContext.ROLE_ADMIN);
        return householdDAO.findAllImportHistories();
    }
}
