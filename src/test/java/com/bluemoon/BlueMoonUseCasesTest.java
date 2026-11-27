package com.bluemoon;

import com.bluemoon.model.Apartment;
import com.bluemoon.model.AuditLog;
import com.bluemoon.model.BackupRecord;
import com.bluemoon.model.FeeCategory;
import com.bluemoon.model.Household;
import com.bluemoon.model.ImportHistory;
import com.bluemoon.model.Invoice;
import com.bluemoon.model.Notification;
import com.bluemoon.model.Payment;
import com.bluemoon.model.Resident;
import com.bluemoon.model.Ticket;
import com.bluemoon.model.User;
import com.bluemoon.service.AuthService;
import com.bluemoon.service.BillingService;
import com.bluemoon.service.HouseholdService;
import com.bluemoon.service.NotificationService;
import com.bluemoon.service.ReportService;
import com.bluemoon.service.SystemService;
import com.bluemoon.service.TicketService;
import com.bluemoon.util.DatabaseConnection;
import com.bluemoon.util.PasswordHasher;
import com.bluemoon.util.SessionContext;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.Statement;
import java.time.LocalDate;
import java.util.List;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static org.junit.jupiter.api.Assertions.*;

/**
 * Kiểm thử tích hợp toàn bộ 20 Use Case (UC001 - UC020) trên H2 MySQL-mode
 * khởi tạo trực tiếp từ database/bluemoon_schema.sql.
 */
public class BlueMoonUseCasesTest {
    private AuthService authService;
    private HouseholdService householdService;
    private TicketService ticketService;
    private BillingService billingService;
    private ReportService reportService;
    private NotificationService notificationService;
    private SystemService systemService;

    private User admin;
    private User treasurer;
    private Household hh1201;
    private Household hh1202;

    @TempDir
    Path tempDir;

    @BeforeEach
    void setUp() throws Exception {
        String dbName = "bm_test_" + System.nanoTime();
        String jdbcUrl = "jdbc:h2:mem:" + dbName + ";MODE=MySQL;DATABASE_TO_LOWER=TRUE;DB_CLOSE_DELAY=-1";
        DatabaseConnection.setConnectionSupplier(() -> DriverManager.getConnection(jdbcUrl, "sa", ""));

        executeSchemaSql();

        authService = new AuthService();
        householdService = new HouseholdService();
        ticketService = new TicketService();
        billingService = new BillingService();
        reportService = new ReportService();
        notificationService = new NotificationService();
        systemService = new SystemService();

        // Seed Admin & Treasurer directly
        try (Connection conn = DatabaseConnection.getConnection()) {
            String hash = PasswordHasher.hash("Admin1234");
            try (PreparedStatement ps = conn.prepareStatement(
                    "INSERT INTO users (username, password_hash, full_name, role, status) VALUES (?, ?, ?, ?, 'ACTIVE')")) {
                ps.setString(1, "admin_bqt"); ps.setString(2, hash); ps.setString(3, "Ban Quản Trị"); ps.setString(4, "ADMIN_BQT");
                ps.executeUpdate();
                ps.setString(1, "thuquy"); ps.setString(2, hash); ps.setString(3, "Thủ Quỹ"); ps.setString(4, "THU_QUY");
                ps.executeUpdate();
            }
        }
        admin = authService.login("admin_bqt", "Admin1234");
        treasurer = authService.login("thuquy", "Admin1234");
        SessionContext.clear();

        Apartment a1 = householdService.createApartment(admin, "1201", 12, new BigDecimal("85.50"), "VACANT");
        Apartment a2 = householdService.createApartment(admin, "1202", 12, new BigDecimal("70.00"), "VACANT");
        hh1201 = householdService.createHousehold(admin, "H1201", a1.getId(), "0912345678");
        hh1202 = householdService.createHousehold(admin, "H1202", a2.getId(), "0988888888");
    }

    @AfterEach
    void tearDown() {
        SessionContext.clear();
        DatabaseConnection.resetDefault();
    }

    private void executeSchemaSql() throws Exception {
        String raw = Files.readString(Path.of("database/bluemoon_schema.sql"), StandardCharsets.UTF_8);
        StringBuilder cleaned = new StringBuilder();
        for (String line : raw.split("\n")) {
            String t = line.trim();
            if (t.startsWith("--") || t.isEmpty()) continue;
            int idx = line.indexOf("--");
            if (idx >= 0 && !line.substring(0, idx).contains("'")) {
                line = line.substring(0, idx);
            }
            cleaned.append(line).append("\n");
        }
        try (Connection conn = DatabaseConnection.getConnection();
             Statement st = conn.createStatement()) {
            for (String stmt : cleaned.toString().split(";")) {
                String s = stmt.trim();
                if (s.isEmpty()) continue;
                String upper = s.toUpperCase();
                if (upper.startsWith("CREATE DATABASE") || upper.startsWith("USE ")) continue;
                st.execute(s);
            }
        }
    }

    @Test
    void testUC001ToUC004_AuthProfileAndAdminCrud() throws Exception {
        // UC001: Guest register, duplicate username rejected, BQT approve
        User pending = authService.registerAccount("cudan1201", "Pass1234", "Pass1234", "Nguyễn Văn A", "a@bm.vn", "0912345678", "H1201");
        assertEquals("PENDING", pending.getStatus());
        assertThrows(IllegalArgumentException.class, () ->
                authService.registerAccount("cudan1201", "Pass1234", "Pass1234", "Trùng", null, null, "H1201"));
        assertThrows(SecurityException.class, () -> authService.login("cudan1201", "Pass1234"));

        User activeResident = authService.approveRegistration(admin, pending.getId(), "CU_DAN", hh1201.getId());
        assertEquals("ACTIVE", activeResident.getStatus());

        // UC002: Login, 5 wrong attempts lock + alert, logout
        User loggedIn = authService.login("cudan1201", "Pass1234");
        assertEquals("CU_DAN", loggedIn.getRole());
        authService.logout(loggedIn);
        assertNull(SessionContext.getCurrentUser());

        for (int i = 0; i < 5; i++) {
            assertThrows(SecurityException.class, () -> authService.login("cudan1201", "Wrong999"));
        }
        assertThrows(SecurityException.class, () -> authService.login("cudan1201", "Pass1234")); // locked

        List<AuditLog> alerts = systemService.searchAuditLogs(admin, null, null, null, null, true);
        assertTrue(alerts.stream().anyMatch(a -> "LOCK_ACCOUNT".equals(a.getAction())));

        // UC004: Unlock & prevent deactivating last active admin
        authService.updateAccountByAdmin(admin, pending.getId(), "Nguyễn Văn A", "a@bm.vn", "0912345678", "CU_DAN", "ACTIVE", hh1201.getId());
        assertThrows(IllegalStateException.class, () -> authService.deactivateAccount(admin, admin.getId()));

        // UC003: Profile update & password change
        User resUser = authService.login("cudan1201", "Pass1234");
        User updated = authService.updateMyProfile(resUser, "Nguyễn Văn An", "an@bm.vn", "0909000111");
        assertEquals("Nguyễn Văn An", updated.getFullName());
        assertThrows(SecurityException.class, () -> authService.changePassword(resUser, "WrongOld1", "NewPass12", "NewPass12"));
        authService.changePassword(resUser, "Pass1234", "NewPass12", "NewPass12");
        assertEquals("CU_DAN", authService.login("cudan1201", "NewPass12").getRole());
    }

    @Test
    void testUC005ToUC009_HouseholdImportTicketsAndRbac() throws Exception {
        User cuDan = authService.createAccountByAdmin(admin, "cd1201", "Pass1234", "Chủ hộ 1201", null, null, "CU_DAN", hh1201.getId());

        // UC005: Residents & residence record
        Resident r1 = householdService.createResident(admin, hh1201.getId(), "Nguyễn Văn A", LocalDate.of(1990, 1, 1), "Nam", "001090000001", "Chủ hộ", "THUONG_TRU");
        householdService.createResident(admin, hh1202.getId(), "Trần Văn B", LocalDate.of(2005, 5, 1), "Nam", "001205000002", "Chủ hộ", "THUONG_TRU");
        householdService.recordResidenceEvent(admin, r1.getId(), "TAM_VANG", LocalDate.of(2026, 11, 1), LocalDate.of(2026, 11, 30), "Công tác");

        // UC006: Resident cross-household blocked; Treasurer sees masked CCCD
        assertEquals(1, householdService.lookupResidents(cuDan, null, null, null).size());
        assertThrows(SecurityException.class, () -> householdService.lookupResidents(cuDan, hh1202.getId(), null, null));
        List<Resident> treasurerView = householdService.lookupResidents(treasurer, null, null, null);
        assertTrue(treasurerView.stream().allMatch(r -> r.getIdNumber().startsWith("********")));

        // UC007: CSV Import preview + atomic execute
        String csv = "fullName,dateOfBirth,gender,idNumber,relationship,householdCode,status\n"
                + "Lê Thị C,2000-03-15,Nữ,001300000003,Vợ,H1201,THUONG_TRU\n";
        HouseholdService.ImportPreviewResult preview = householdService.previewCsvImport(admin, "RESIDENT", csv);
        assertEquals(1, preview.validRows);
        assertEquals(0, preview.errorRows);
        ImportHistory ih = householdService.executeCsvImport(admin, "RESIDENT", "residents.csv", csv);
        assertEquals(1, ih.getValidRows());

        // UC008 & UC009: Ticket submit, duplicate check, BQT approve atomic update + notification
        Ticket t1 = ticketService.submitTicket(cuDan, hh1201.getId(), "NHAN_KHAU", "Thêm con nhỏ", "Xin bổ sung nhân khẩu mới",
                "action=ADD_RESIDENT;fullName=Nguyễn Bé;dateOfBirth=2024-01-10;gender=Nam;relationship=Con");
        assertThrows(IllegalStateException.class, () ->
                ticketService.submitTicket(cuDan, hh1201.getId(), "NHAN_KHAU", "Thêm con nhỏ", "Gửi trùng", null));

        Ticket approved = ticketService.processTicket(admin, t1.getId(), "APPROVED", "Đã kiểm tra hồ sơ hợp lệ");
        assertEquals("APPROVED", approved.getStatus());
        assertEquals(3, householdService.lookupResidents(admin, hh1201.getId(), null, null).size());
        assertThrows(IllegalStateException.class, () -> ticketService.processTicket(admin, t1.getId(), "REJECTED", "Xử lý lại"));
    }

    @Test
    void testUC010ToUC016_BillingPaymentsDebtClosingAndReports() throws Exception {
        User cuDan = authService.createAccountByAdmin(admin, "cd1201_fee", "Pass1234", "Cư dân 1201", null, null, "CU_DAN", hh1201.getId());
        householdService.createResident(admin, hh1201.getId(), "Cử tri Đủ Tuổi", LocalDate.of(2000, 1, 1), "Nam", "001200000010", "Chủ hộ", "THUONG_TRU");
        householdService.createResident(admin, hh1201.getId(), "Trẻ Em", LocalDate.of(2015, 1, 1), "Nữ", "001215000011", "Con", "THUONG_TRU");

        // UC010: Fee categories (mandatory + voluntary)
        FeeCategory mgmtFee = billingService.createFeeCategory(admin, "Phí quản lý chung cư", "BAT_BUOC_DIEN_TICH", new BigDecimal("7000.00"), LocalDate.of(2026, 1, 1), null, 25);
        FeeCategory poorFund = billingService.createFeeCategory(admin, "Quỹ vì người nghèo", "TU_NGUYEN", BigDecimal.ZERO, LocalDate.of(2026, 11, 1), LocalDate.of(2026, 12, 31), null);

        // UC011: Issue monthly billing (85.50 * 7000 = 598,500.00) + block duplicate period
        List<Invoice> issued = billingService.issueMonthlyBilling(treasurer, "2026-11", mgmtFee.getId());
        assertEquals(2, issued.size());
        Invoice inv1201 = issued.stream().filter(i -> i.getHouseholdId() == hh1201.getId()).findFirst().orElseThrow();
        assertEquals(new BigDecimal("598500.00"), inv1201.getAmount());
        assertThrows(IllegalStateException.class, () -> billingService.issueMonthlyBilling(treasurer, "2026-11", mgmtFee.getId()));

        // Area update must NOT retroactively change issued invoice
        Apartment apt1201 = householdService.lookupApartments(admin, "1201").get(0);
        householdService.updateApartment(admin, apt1201.getId(), "1201", 12, new BigDecimal("90.00"), "OCCUPIED");

        // UC012 & UC013: Bank transfer stays PENDING_RECONCILIATION without lowering debt
        Payment transfer = billingService.submitBankTransfer(cuDan, inv1201.getId(), mgmtFee.getId(), new BigDecimal("200000.00"), "VCB-999111");
        assertEquals("PENDING_RECONCILIATION", transfer.getStatus());
        assertEquals(new BigDecimal("598500.00"), billingService.lookupBilling(cuDan, null, "2026-11", "2026-11", null, null).get(0).getRemainingCurrentPeriod());

        // UC014: Reconcile transfer -> paid = 200,000, remaining = 398,500; voluntary contribution creates no debt
        billingService.reconcileBankTransfer(treasurer, transfer.getId(), true, "Đã đối soát sao kê");
        Invoice afterTransfer = billingService.lookupBilling(cuDan, null, "2026-11", "2026-11", null, null).get(0);
        assertEquals(new BigDecimal("200000.00"), afterTransfer.getPaidAmount());
        assertEquals("PARTIAL", afterTransfer.getStatus());
        assertEquals(new BigDecimal("398500.00"), afterTransfer.getRemainingCurrentPeriod());

        // Overpayment blocked
        Payment over = new Payment();
        over.setHouseholdId(hh1201.getId());
        over.setInvoiceId(inv1201.getId());
        over.setFeeCategoryId(mgmtFee.getId());
        over.setAmount(new BigDecimal("500000.00"));
        over.setMethod("CASH");
        assertThrows(IllegalArgumentException.class, () -> billingService.recordPayment(treasurer, over));

        // Voluntary contribution
        Payment vol = new Payment();
        vol.setHouseholdId(hh1201.getId());
        vol.setFeeCategoryId(poorFund.getId());
        vol.setAmount(new BigDecimal("100000.00"));
        vol.setMethod("CASH");
        billingService.recordPayment(treasurer, vol);

        // UC015: Debt closing (excludes voluntary, sends reminders, blocks duplicate closing)
        BillingService.DebtClosingSummary closed = billingService.closeDebtPeriod(treasurer, "2026-11");
        assertEquals(new BigDecimal("1088500.00"), closed.closing.getTotalReceivable()); // 598,500 + 490,000
        assertEquals(new BigDecimal("200000.00"), closed.closing.getTotalCollected());
        assertEquals(new BigDecimal("888500.00"), closed.closing.getTotalRemaining());
        assertEquals(2, closed.remindedHouseholdsCount);
        assertThrows(IllegalStateException.class, () -> billingService.closeDebtPeriod(treasurer, "2026-11"));

        // UC016: Financial & Admin reports + CSV export
        ReportService.FinancialReport fin = reportService.generateFinancialReport(treasurer, "2026-11");
        assertEquals(new BigDecimal("100000.00"), fin.voluntaryCollected);
        assertTrue(fin.expenseStatusNote.contains("Thiếu dữ liệu nguồn chi"));

        List<ReportService.AdminReportRow> voters = reportService.generateAdminReport(admin, "CU_TRI", LocalDate.of(2026, 5, 23));
        assertEquals(1, voters.size());
        assertThrows(SecurityException.class, () -> reportService.generateAdminReport(treasurer, "CU_TRI", LocalDate.of(2026, 5, 23)));

        Path exportCsv = tempDir.resolve("report_voters.csv");
        reportService.exportCsvReport(admin, "CU_TRI", List.of("ID", "Họ tên"), List.of(List.of("1", voters.get(0).fullName)), exportCsv);
        assertTrue(Files.exists(exportCsv));
    }

    @Test
    void testUC017ToUC020_NotificationsAuditAndBackupRestore() throws Exception {
        User cuDan = authService.createAccountByAdmin(admin, "cd1201_sys", "Pass1234", "Cư dân Sys", null, null, "CU_DAN", hh1201.getId());

        // UC017 & UC018: Publish, read, revoke notification
        Notification n = notificationService.publishNotification(admin, "Nội quy PCCC", "Không để xe ở hành lang.", "NOI_QUY", "ALL", true);
        assertEquals(1, notificationService.listMyNotifications(cuDan, "NOI_QUY").size());
        assertEquals("Nội quy PCCC", notificationService.readNotification(cuDan, n.getId()).getTitle());
        notificationService.revokeNotification(admin, n.getId());
        assertEquals(0, notificationService.listMyNotifications(cuDan, "NOI_QUY").size());

        // UC020: Backup -> verify -> mutate -> restore -> verify restored state
        BackupRecord bk = systemService.createBackup(admin, tempDir.resolve("backups"), "MANUAL");
        assertTrue(systemService.verifyBackup(admin, bk.getId()));

        // Mutate DB after backup
        householdService.createApartment(admin, "9999", 99, new BigDecimal("150.00"), "VACANT");
        assertEquals(3, householdService.lookupApartments(admin, null).size());

        // Restore backup -> apartment 9999 disappears!
        systemService.restoreBackup(admin, bk.getId());
        assertEquals(2, householdService.lookupApartments(admin, null).size());

        // UC019: Audit logs search & alert handling
        List<AuditLog> logs = systemService.searchAuditLogs(admin, null, null, null, null, false);
        assertFalse(logs.isEmpty());
        AuditLog resolution = systemService.recordAlertHandling(admin, logs.get(0).getId(), "Đã kiểm tra và xử lý xong");
        assertEquals("HANDLE_ALERT", resolution.getAction());
    }
}
