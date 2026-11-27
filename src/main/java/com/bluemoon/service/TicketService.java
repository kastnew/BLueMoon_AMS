package com.bluemoon.service;

import com.bluemoon.dao.HouseholdDAO;
import com.bluemoon.dao.TicketDAO;
import com.bluemoon.model.Household;
import com.bluemoon.model.ResidenceRecord;
import com.bluemoon.model.Resident;
import com.bluemoon.model.Ticket;
import com.bluemoon.model.User;
import com.bluemoon.util.DatabaseConnection;
import com.bluemoon.util.SessionContext;
import java.sql.Connection;
import java.sql.SQLException;
import java.time.Instant;
import java.time.LocalDate;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * Tầng Service xử lý Gửi và Xử lý Yêu cầu/Phản ánh - Ticket (UC008, UC009).
 */
public class TicketService {
    private final TicketDAO ticketDAO = new TicketDAO();
    private final HouseholdDAO householdDAO = new HouseholdDAO();
    private final SystemService systemService = new SystemService();
    private final NotificationService notificationService = new NotificationService();

    // UC008: Cư dân gửi yêu cầu/phản ánh (không ghi đè dữ liệu chính thức)
    public Ticket submitTicket(User actor, long householdId, String type, String title, String content, String proposedData) throws SQLException {
        User resident = SessionContext.requireRole(actor, SessionContext.ROLE_RESIDENT);
        if (resident.getHouseholdId() == null || resident.getHouseholdId() != householdId) {
            systemService.logActionSafe(resident.getId(), "ACCESS_DENIED", "ticket_hh:" + householdId, "CROSS_HOUSEHOLD_TICKET", true);
            throw new SecurityException("Cư dân chỉ được gửi yêu cầu cho hộ gia đình của mình.");
        }
        if (type == null || type.isBlank() || title == null || title.isBlank() || content == null || content.isBlank()) {
            throw new IllegalArgumentException("Vui lòng nhập đầy đủ Loại, Tiêu đề và Nội dung yêu cầu.");
        }
        if (householdDAO.findHouseholdById(householdId) == null) {
            throw new IllegalArgumentException("Hộ gia đình không tồn tại.");
        }
        if (ticketDAO.existsPendingDuplicate(householdId, type.trim(), title.trim())) {
            throw new IllegalStateException("Đã tồn tại yêu cầu tương tự đang chờ xử lý.");
        }
        if ("TAM_TRU_TAM_VANG".equalsIgnoreCase(type.trim()) && proposedData != null && !proposedData.isBlank()) {
            Map<String, String> map = parseProposedData(proposedData);
            if (map.containsKey("fromDate") && map.containsKey("toDate")) {
                LocalDate f = LocalDate.parse(map.get("fromDate"));
                LocalDate t = LocalDate.parse(map.get("toDate"));
                if (f.isAfter(t)) {
                    throw new IllegalArgumentException("Từ ngày không được sau đến ngày.");
                }
            }
        }

        Ticket t = new Ticket();
        t.setType(type.trim());
        t.setTitle(title.trim());
        t.setContent(content.trim());
        t.setHouseholdId(householdId);
        t.setAuthorId(resident.getId());
        t.setProposedData(proposedData != null ? proposedData.trim() : null);
        t.setStatus("PENDING");

        try (Connection conn = DatabaseConnection.getConnection()) {
            conn.setAutoCommit(false);
            try {
                ticketDAO.create(conn, t);
                systemService.logAction(conn, resident.getId(), "TICKET_SUBMIT", "ticket:" + t.getId(), t.getType(), false);
                conn.commit();
                return t;
            } catch (Exception ex) {
                conn.rollback();
                throw ex;
            }
        }
    }

    public List<Ticket> listTickets(User actor, Long householdId, String type, String status) throws SQLException {
        User u = SessionContext.requireActiveUser(actor);
        if (SessionContext.isResident(u)) {
            if (u.getHouseholdId() == null) return List.of();
            return ticketDAO.findAll(u.getHouseholdId(), type, status);
        }
        return ticketDAO.findAll(householdId, type, status);
    }

    // UC009: BQT xử lý và phản hồi ticket (áp dụng thay đổi trong cùng transaction nếu APPROVED)
    public Ticket processTicket(User actor, long ticketId, String decision, String response) throws SQLException {
        User admin = SessionContext.requireRole(actor, SessionContext.ROLE_ADMIN);
        if (decision == null || decision.isBlank()) {
            throw new IllegalArgumentException("Quyết định xử lý không hợp lệ.");
        }
        String normDecision = decision.trim().toUpperCase();
        if (!List.of("APPROVED", "REJECTED", "NEED_INFO").contains(normDecision)) {
            throw new IllegalArgumentException("Trạng thái xử lý phải là APPROVED, REJECTED hoặc NEED_INFO.");
        }
        if ("REJECTED".equals(normDecision) && (response == null || response.isBlank())) {
            throw new IllegalArgumentException("Khi từ chối yêu cầu bắt buộc phải ghi lý do.");
        }

        try (Connection conn = DatabaseConnection.getConnection()) {
            conn.setAutoCommit(false);
            try {
                Ticket t = ticketDAO.findById(conn, ticketId);
                if (t == null) {
                    throw new IllegalArgumentException("Không tìm thấy yêu cầu #" + ticketId);
                }
                if ("APPROVED".equalsIgnoreCase(t.getStatus()) || "REJECTED".equalsIgnoreCase(t.getStatus())) {
                    throw new IllegalStateException("Yêu cầu #" + ticketId + " đã được xử lý trước đó, không thể áp dụng lần hai.");
                }

                if ("APPROVED".equals(normDecision) && t.getProposedData() != null && !t.getProposedData().isBlank()) {
                    applyProposedChange(conn, t);
                }

                Instant now = Instant.now();
                ticketDAO.updateProcessing(conn, ticketId, normDecision, response != null ? response.trim() : "", admin.getId(), now);
                systemService.logAction(conn, admin.getId(), "TICKET_" + normDecision, "ticket:" + ticketId, response != null ? response.trim() : normDecision, false);
                notificationService.publishEventNotification(
                        conn,
                        "Kết quả xử lý yêu cầu #" + ticketId,
                        "Yêu cầu \"" + t.getTitle() + "\" đã chuyển sang trạng thái: " + normDecision
                                + (response != null && !response.isBlank() ? " (" + response.trim() + ")" : ""),
                        "KET_QUA_TICKET",
                        "HOUSEHOLD:" + t.getHouseholdId(),
                        ticketId,
                        admin.getId()
                );
                conn.commit();
                return ticketDAO.findById(conn, ticketId);
            } catch (Exception ex) {
                conn.rollback();
                throw ex;
            }
        }
    }

    private void applyProposedChange(Connection conn, Ticket t) throws SQLException {
        Map<String, String> map = parseProposedData(t.getProposedData());
        String action = map.getOrDefault("action", "").toUpperCase();
        if ("ADD_RESIDENT".equals(action)) {
            Resident r = new Resident();
            r.setHouseholdId(t.getHouseholdId());
            r.setFullName(map.get("fullName"));
            if (map.containsKey("dateOfBirth") && !map.get("dateOfBirth").isBlank()) {
                r.setDateOfBirth(LocalDate.parse(map.get("dateOfBirth")));
            }
            r.setGender(map.getOrDefault("gender", "Khác"));
            r.setIdNumber(map.get("idNumber"));
            r.setRelationship(map.getOrDefault("relationship", "Thành viên"));
            r.setStatus("THUONG_TRU");
            if (r.getFullName() == null || r.getFullName().isBlank()) {
                throw new IllegalArgumentException("Dữ liệu đề nghị thêm nhân khẩu thiếu họ tên.");
            }
            if (r.getIdNumber() != null && !r.getIdNumber().isBlank() && householdDAO.findResidentByIdNumber(r.getIdNumber()) != null) {
                throw new IllegalArgumentException("Số CCCD đã tồn tại trong hệ thống: " + r.getIdNumber());
            }
            householdDAO.createResident(conn, r);
            ResidenceRecord rr = new ResidenceRecord();
            rr.setResidentId(r.getId());
            rr.setType("CHUYEN_DEN");
            rr.setFromDate(LocalDate.now());
            rr.setReason("Duyệt qua ticket #" + t.getId());
            householdDAO.createResidenceRecord(conn, rr);
        } else if ("TAM_TRU".equals(action) || "TAM_VANG".equals(action)) {
            long residentId = Long.parseLong(map.get("residentId"));
            Resident r = householdDAO.findResidentById(residentId);
            if (r == null || r.getHouseholdId() != t.getHouseholdId()) {
                throw new IllegalArgumentException("Nhân khẩu không thuộc hộ gửi yêu cầu.");
            }
            LocalDate from = LocalDate.parse(map.get("fromDate"));
            LocalDate to = map.containsKey("toDate") && !map.get("toDate").isBlank() ? LocalDate.parse(map.get("toDate")) : null;
            if (to != null && from.isAfter(to)) {
                throw new IllegalArgumentException("Từ ngày không được sau đến ngày.");
            }
            ResidenceRecord rr = new ResidenceRecord();
            rr.setResidentId(residentId);
            rr.setType(action);
            rr.setFromDate(from);
            rr.setToDate(to);
            rr.setReason(map.getOrDefault("reason", t.getTitle()));
            householdDAO.createResidenceRecord(conn, rr);
            r.setStatus(action);
            householdDAO.updateResident(conn, r);
        } else if ("UPDATE_PHONE".equals(action)) {
            Household hh = householdDAO.findHouseholdById(t.getHouseholdId());
            if (hh != null && map.containsKey("phone")) {
                hh.setPhone(map.get("phone"));
                householdDAO.updateHousehold(conn, hh);
            }
        }
    }

    private Map<String, String> parseProposedData(String data) {
        Map<String, String> map = new HashMap<>();
        for (String part : data.split(";")) {
            int eq = part.indexOf('=');
            if (eq > 0) {
                map.put(part.substring(0, eq).trim(), part.substring(eq + 1).trim());
            }
        }
        return map;
    }
}
