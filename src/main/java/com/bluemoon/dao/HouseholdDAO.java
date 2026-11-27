package com.bluemoon.dao;

import com.bluemoon.model.Apartment;
import com.bluemoon.model.Household;
import com.bluemoon.model.ImportHistory;
import com.bluemoon.model.ResidenceRecord;
import com.bluemoon.model.Resident;
import com.bluemoon.util.DatabaseConnection;
import java.sql.Connection;
import java.sql.Date;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.sql.Timestamp;
import java.sql.Types;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;

/**
 * Tầng DAO quản lý Căn hộ, Hộ gia đình, Nhân khẩu, Hồ sơ cư trú & Lịch sử nhập liệu (UC005 - UC007, UC016).
 */
public class HouseholdDAO {
    private static Apartment mapApartment(ResultSet rs) throws SQLException {
        return new Apartment(
                rs.getLong("id"),
                rs.getString("apartment_number"),
                rs.getInt("floor"),
                rs.getBigDecimal("area"),
                rs.getString("status")
        );
    }

    private static Household mapHousehold(ResultSet rs) throws SQLException {
        Household h = new Household();
        h.setId(rs.getLong("id"));
        h.setHouseholdCode(rs.getString("household_code"));
        h.setApartmentId(rs.getLong("apartment_id"));
        long headId = rs.getLong("head_resident_id");
        h.setHeadResidentId(rs.wasNull() ? null : headId);
        h.setPhone(rs.getString("phone"));
        h.setStatus(rs.getString("status"));
        return h;
    }

    private static Resident mapResident(ResultSet rs) throws SQLException {
        Resident r = new Resident();
        r.setId(rs.getLong("id"));
        r.setFullName(rs.getString("full_name"));
        Date dob = rs.getDate("date_of_birth");
        r.setDateOfBirth(dob != null ? dob.toLocalDate() : null);
        r.setGender(rs.getString("gender"));
        r.setIdNumber(rs.getString("id_number"));
        r.setRelationship(rs.getString("relationship"));
        r.setHouseholdId(rs.getLong("household_id"));
        r.setStatus(rs.getString("status"));
        return r;
    }

    // --- APARTMENTS ---
    public Apartment createApartment(Connection conn, Apartment apt) throws SQLException {
        String sql = "INSERT INTO apartments (apartment_number, floor, area, status) VALUES (?, ?, ?, ?)";
        try (PreparedStatement ps = conn.prepareStatement(sql, Statement.RETURN_GENERATED_KEYS)) {
            ps.setString(1, apt.getApartmentNumber());
            ps.setInt(2, apt.getFloor());
            ps.setBigDecimal(3, apt.getArea());
            ps.setString(4, apt.getStatus());
            ps.executeUpdate();
            try (ResultSet keys = ps.getGeneratedKeys()) {
                if (keys.next()) apt.setId(keys.getLong(1));
            }
            return apt;
        }
    }

    public void updateApartment(Connection conn, Apartment apt) throws SQLException {
        String sql = "UPDATE apartments SET apartment_number = ?, floor = ?, area = ?, status = ? WHERE id = ?";
        try (PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setString(1, apt.getApartmentNumber());
            ps.setInt(2, apt.getFloor());
            ps.setBigDecimal(3, apt.getArea());
            ps.setString(4, apt.getStatus());
            ps.setLong(5, apt.getId());
            ps.executeUpdate();
        }
    }

    public Apartment findApartmentById(long id) throws SQLException {
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement("SELECT * FROM apartments WHERE id = ?")) {
            ps.setLong(1, id);
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next() ? mapApartment(rs) : null;
            }
        }
    }

    public Apartment findApartmentByNumber(String number) throws SQLException {
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement("SELECT * FROM apartments WHERE apartment_number = ?")) {
            ps.setString(1, number);
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next() ? mapApartment(rs) : null;
            }
        }
    }

    public List<Apartment> findAllApartments(String keyword) throws SQLException {
        StringBuilder sb = new StringBuilder("SELECT * FROM apartments WHERE 1=1");
        if (keyword != null && !keyword.isBlank()) {
            sb.append(" AND LOWER(apartment_number) LIKE ?");
        }
        sb.append(" ORDER BY floor ASC, apartment_number ASC");
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement(sb.toString())) {
            if (keyword != null && !keyword.isBlank()) {
                ps.setString(1, "%" + keyword.trim().toLowerCase() + "%");
            }
            List<Apartment> list = new ArrayList<>();
            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) list.add(mapApartment(rs));
            }
            return list;
        }
    }

    public boolean hasApartmentLinks(long apartmentId) throws SQLException {
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement("SELECT 1 FROM households WHERE apartment_id = ? LIMIT 1")) {
            ps.setLong(1, apartmentId);
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next();
            }
        }
    }

    // --- HOUSEHOLDS ---
    public Household createHousehold(Connection conn, Household hh) throws SQLException {
        String sql = "INSERT INTO households (household_code, apartment_id, head_resident_id, phone, status) VALUES (?, ?, ?, ?, ?)";
        try (PreparedStatement ps = conn.prepareStatement(sql, Statement.RETURN_GENERATED_KEYS)) {
            ps.setString(1, hh.getHouseholdCode());
            ps.setLong(2, hh.getApartmentId());
            if (hh.getHeadResidentId() != null) ps.setLong(3, hh.getHeadResidentId());
            else ps.setNull(3, Types.BIGINT);
            ps.setString(4, hh.getPhone());
            ps.setString(5, hh.getStatus());
            ps.executeUpdate();
            try (ResultSet keys = ps.getGeneratedKeys()) {
                if (keys.next()) hh.setId(keys.getLong(1));
            }
            return hh;
        }
    }

    public void updateHousehold(Connection conn, Household hh) throws SQLException {
        String sql = "UPDATE households SET household_code = ?, apartment_id = ?, head_resident_id = ?, phone = ?, status = ? WHERE id = ?";
        try (PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setString(1, hh.getHouseholdCode());
            ps.setLong(2, hh.getApartmentId());
            if (hh.getHeadResidentId() != null) ps.setLong(3, hh.getHeadResidentId());
            else ps.setNull(3, Types.BIGINT);
            ps.setString(4, hh.getPhone());
            ps.setString(5, hh.getStatus());
            ps.setLong(6, hh.getId());
            ps.executeUpdate();
        }
    }

    public Household findHouseholdById(long id) throws SQLException {
        String sql = "SELECT h.*, a.apartment_number, r.full_name AS head_name FROM households h "
                + "JOIN apartments a ON h.apartment_id = a.id "
                + "LEFT JOIN residents r ON h.head_resident_id = r.id WHERE h.id = ?";
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setLong(1, id);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) return null;
                Household h = mapHousehold(rs);
                h.setApartmentNumber(rs.getString("apartment_number"));
                h.setHeadResidentName(rs.getString("head_name"));
                return h;
            }
        }
    }

    public Household findHouseholdByCode(String code) throws SQLException {
        String sql = "SELECT h.*, a.apartment_number, r.full_name AS head_name FROM households h "
                + "JOIN apartments a ON h.apartment_id = a.id "
                + "LEFT JOIN residents r ON h.head_resident_id = r.id WHERE h.household_code = ?";
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setString(1, code);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) return null;
                Household h = mapHousehold(rs);
                h.setApartmentNumber(rs.getString("apartment_number"));
                h.setHeadResidentName(rs.getString("head_name"));
                return h;
            }
        }
    }

    public List<Household> findActiveHouseholds() throws SQLException {
        String sql = "SELECT h.*, a.apartment_number, r.full_name AS head_name FROM households h "
                + "JOIN apartments a ON h.apartment_id = a.id "
                + "LEFT JOIN residents r ON h.head_resident_id = r.id WHERE h.status = 'ACTIVE' ORDER BY h.id ASC";
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement(sql);
             ResultSet rs = ps.executeQuery()) {
            List<Household> list = new ArrayList<>();
            while (rs.next()) {
                Household h = mapHousehold(rs);
                h.setApartmentNumber(rs.getString("apartment_number"));
                h.setHeadResidentName(rs.getString("head_name"));
                list.add(h);
            }
            return list;
        }
    }

    public List<Household> searchHouseholds(String keyword) throws SQLException {
        StringBuilder sb = new StringBuilder(
                "SELECT h.*, a.apartment_number, r.full_name AS head_name FROM households h "
                + "JOIN apartments a ON h.apartment_id = a.id "
                + "LEFT JOIN residents r ON h.head_resident_id = r.id WHERE 1=1");
        if (keyword != null && !keyword.isBlank()) {
            sb.append(" AND (LOWER(h.household_code) LIKE ? OR LOWER(a.apartment_number) LIKE ? OR LOWER(COALESCE(r.full_name, '')) LIKE ?)");
        }
        sb.append(" ORDER BY h.id ASC");
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement(sb.toString())) {
            if (keyword != null && !keyword.isBlank()) {
                String like = "%" + keyword.trim().toLowerCase() + "%";
                ps.setString(1, like);
                ps.setString(2, like);
                ps.setString(3, like);
            }
            List<Household> list = new ArrayList<>();
            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    Household h = mapHousehold(rs);
                    h.setApartmentNumber(rs.getString("apartment_number"));
                    h.setHeadResidentName(rs.getString("head_name"));
                    list.add(h);
                }
            }
            return list;
        }
    }

    public boolean hasHouseholdLinks(long householdId) throws SQLException {
        String[] queries = {
            "SELECT 1 FROM residents WHERE household_id = ? LIMIT 1",
            "SELECT 1 FROM invoices WHERE household_id = ? LIMIT 1",
            "SELECT 1 FROM payments WHERE household_id = ? LIMIT 1"
        };
        try (Connection conn = DatabaseConnection.getConnection()) {
            for (String q : queries) {
                try (PreparedStatement ps = conn.prepareStatement(q)) {
                    ps.setLong(1, householdId);
                    try (ResultSet rs = ps.executeQuery()) {
                        if (rs.next()) return true;
                    }
                }
            }
        }
        return false;
    }

    // --- RESIDENTS ---
    public Resident createResident(Connection conn, Resident res) throws SQLException {
        String sql = "INSERT INTO residents (full_name, date_of_birth, gender, id_number, relationship, household_id, status) "
                + "VALUES (?, ?, ?, ?, ?, ?, ?)";
        try (PreparedStatement ps = conn.prepareStatement(sql, Statement.RETURN_GENERATED_KEYS)) {
            ps.setString(1, res.getFullName());
            if (res.getDateOfBirth() != null) ps.setDate(2, Date.valueOf(res.getDateOfBirth()));
            else ps.setNull(2, Types.DATE);
            ps.setString(3, res.getGender());
            if (res.getIdNumber() != null && !res.getIdNumber().isBlank()) ps.setString(4, res.getIdNumber().trim());
            else ps.setNull(4, Types.VARCHAR);
            ps.setString(5, res.getRelationship());
            ps.setLong(6, res.getHouseholdId());
            ps.setString(7, res.getStatus());
            ps.executeUpdate();
            try (ResultSet keys = ps.getGeneratedKeys()) {
                if (keys.next()) res.setId(keys.getLong(1));
            }
            return res;
        }
    }

    public void updateResident(Connection conn, Resident res) throws SQLException {
        String sql = "UPDATE residents SET full_name = ?, date_of_birth = ?, gender = ?, id_number = ?, relationship = ?, household_id = ?, status = ? WHERE id = ?";
        try (PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setString(1, res.getFullName());
            if (res.getDateOfBirth() != null) ps.setDate(2, Date.valueOf(res.getDateOfBirth()));
            else ps.setNull(2, Types.DATE);
            ps.setString(3, res.getGender());
            if (res.getIdNumber() != null && !res.getIdNumber().isBlank()) ps.setString(4, res.getIdNumber().trim());
            else ps.setNull(4, Types.VARCHAR);
            ps.setString(5, res.getRelationship());
            ps.setLong(6, res.getHouseholdId());
            ps.setString(7, res.getStatus());
            ps.setLong(8, res.getId());
            ps.executeUpdate();
        }
    }

    public Resident findResidentById(long id) throws SQLException {
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement("SELECT * FROM residents WHERE id = ?")) {
            ps.setLong(1, id);
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next() ? mapResident(rs) : null;
            }
        }
    }

    public Resident findResidentByIdNumber(String idNumber) throws SQLException {
        if (idNumber == null || idNumber.isBlank()) return null;
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement("SELECT * FROM residents WHERE id_number = ?")) {
            ps.setString(1, idNumber.trim());
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next() ? mapResident(rs) : null;
            }
        }
    }

    public List<Resident> searchResidents(Long householdId, String keyword, String status) throws SQLException {
        StringBuilder sb = new StringBuilder("SELECT * FROM residents WHERE 1=1");
        List<Object> params = new ArrayList<>();
        if (householdId != null) {
            sb.append(" AND household_id = ?");
            params.add(householdId);
        }
        if (keyword != null && !keyword.isBlank()) {
            sb.append(" AND (LOWER(full_name) LIKE ? OR LOWER(COALESCE(id_number, '')) LIKE ?)");
            String like = "%" + keyword.trim().toLowerCase() + "%";
            params.add(like);
            params.add(like);
        }
        if (status != null && !status.isBlank()) {
            sb.append(" AND status = ?");
            params.add(status.trim());
        }
        sb.append(" ORDER BY id ASC");
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement(sb.toString())) {
            for (int i = 0; i < params.size(); i++) ps.setObject(i + 1, params.get(i));
            List<Resident> list = new ArrayList<>();
            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) list.add(mapResident(rs));
            }
            return list;
        }
    }

    public List<Resident> findEligibleVoters(LocalDate electionDate) throws SQLException {
        LocalDate cutoff = electionDate.minusYears(18);
        String sql = "SELECT * FROM residents WHERE status IN ('THUONG_TRU', 'TAM_TRU') AND date_of_birth IS NOT NULL AND date_of_birth <= ? ORDER BY full_name ASC";
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setDate(1, Date.valueOf(cutoff));
            List<Resident> list = new ArrayList<>();
            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) list.add(mapResident(rs));
            }
            return list;
        }
    }

    public List<Resident> findAllActiveResidents() throws SQLException {
        String sql = "SELECT * FROM residents WHERE status NOT IN ('CHUYEN_DI', 'INACTIVE') ORDER BY household_id ASC, id ASC";
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement(sql);
             ResultSet rs = ps.executeQuery()) {
            List<Resident> list = new ArrayList<>();
            while (rs.next()) list.add(mapResident(rs));
            return list;
        }
    }

    // --- RESIDENCE RECORDS ---
    public ResidenceRecord createResidenceRecord(Connection conn, ResidenceRecord rec) throws SQLException {
        String sql = "INSERT INTO residence_records (resident_id, type, from_date, to_date, reason) VALUES (?, ?, ?, ?, ?)";
        try (PreparedStatement ps = conn.prepareStatement(sql, Statement.RETURN_GENERATED_KEYS)) {
            ps.setLong(1, rec.getResidentId());
            ps.setString(2, rec.getType());
            ps.setDate(3, Date.valueOf(rec.getFromDate()));
            if (rec.getToDate() != null) ps.setDate(4, Date.valueOf(rec.getToDate()));
            else ps.setNull(4, Types.DATE);
            ps.setString(5, rec.getReason());
            ps.executeUpdate();
            try (ResultSet keys = ps.getGeneratedKeys()) {
                if (keys.next()) rec.setId(keys.getLong(1));
            }
            return rec;
        }
    }

    public List<ResidenceRecord> findResidenceRecords(Long residentId, String type, LocalDate activeOnDate) throws SQLException {
        StringBuilder sb = new StringBuilder(
                "SELECT rr.*, r.full_name AS resident_name FROM residence_records rr "
                + "JOIN residents r ON rr.resident_id = r.id WHERE 1=1");
        List<Object> params = new ArrayList<>();
        if (residentId != null) {
            sb.append(" AND rr.resident_id = ?");
            params.add(residentId);
        }
        if (type != null && !type.isBlank()) {
            sb.append(" AND rr.type = ?");
            params.add(type.trim());
        }
        if (activeOnDate != null) {
            sb.append(" AND rr.from_date <= ? AND (rr.to_date IS NULL OR rr.to_date >= ?)");
            params.add(Date.valueOf(activeOnDate));
            params.add(Date.valueOf(activeOnDate));
        }
        sb.append(" ORDER BY rr.id DESC");
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement(sb.toString())) {
            for (int i = 0; i < params.size(); i++) ps.setObject(i + 1, params.get(i));
            List<ResidenceRecord> list = new ArrayList<>();
            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    ResidenceRecord rec = new ResidenceRecord();
                    rec.setId(rs.getLong("id"));
                    rec.setResidentId(rs.getLong("resident_id"));
                    rec.setType(rs.getString("type"));
                    rec.setFromDate(rs.getDate("from_date").toLocalDate());
                    Date td = rs.getDate("to_date");
                    rec.setToDate(td != null ? td.toLocalDate() : null);
                    rec.setReason(rs.getString("reason"));
                    rec.setResidentName(rs.getString("resident_name"));
                    list.add(rec);
                }
            }
            return list;
        }
    }

    // --- IMPORT HISTORIES ---
    public ImportHistory createImportHistory(Connection conn, ImportHistory ih) throws SQLException {
        String sql = "INSERT INTO import_histories (data_type, file_name, valid_rows, error_rows, imported_by) VALUES (?, ?, ?, ?, ?)";
        try (PreparedStatement ps = conn.prepareStatement(sql, Statement.RETURN_GENERATED_KEYS)) {
            ps.setString(1, ih.getDataType());
            ps.setString(2, ih.getFileName());
            ps.setInt(3, ih.getValidRows());
            ps.setInt(4, ih.getErrorRows());
            ps.setLong(5, ih.getImportedBy());
            ps.executeUpdate();
            try (ResultSet keys = ps.getGeneratedKeys()) {
                if (keys.next()) ih.setId(keys.getLong(1));
            }
            return ih;
        }
    }

    public List<ImportHistory> findAllImportHistories() throws SQLException {
        String sql = "SELECT * FROM import_histories ORDER BY id DESC";
        try (Connection conn = DatabaseConnection.getConnection();
             PreparedStatement ps = conn.prepareStatement(sql);
             ResultSet rs = ps.executeQuery()) {
            List<ImportHistory> list = new ArrayList<>();
            while (rs.next()) {
                ImportHistory ih = new ImportHistory();
                ih.setId(rs.getLong("id"));
                ih.setDataType(rs.getString("data_type"));
                ih.setFileName(rs.getString("file_name"));
                ih.setValidRows(rs.getInt("valid_rows"));
                ih.setErrorRows(rs.getInt("error_rows"));
                ih.setImportedBy(rs.getLong("imported_by"));
                Timestamp ts = rs.getTimestamp("created_at");
                ih.setCreatedAt(ts != null ? ts.toInstant() : null);
                list.add(ih);
            }
            return list;
        }
    }
}
