package com.bluemoon.ui;

import com.bluemoon.model.Apartment;
import com.bluemoon.model.Household;
import com.bluemoon.model.ImportHistory;
import com.bluemoon.model.ResidenceRecord;
import com.bluemoon.model.Resident;
import com.bluemoon.model.User;
import com.bluemoon.service.HouseholdService;
import com.bluemoon.util.FormatUtil;
import com.bluemoon.util.SessionContext;
import java.awt.BorderLayout;
import java.awt.FlowLayout;
import java.io.File;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.time.LocalDate;
import java.util.List;
import javax.swing.JButton;
import javax.swing.JComboBox;
import javax.swing.JFileChooser;
import javax.swing.JLabel;
import javax.swing.JOptionPane;
import javax.swing.JPanel;
import javax.swing.JScrollPane;
import javax.swing.JSplitPane;
import javax.swing.JTabbedPane;
import javax.swing.JTable;
import javax.swing.JTextField;
import javax.swing.table.DefaultTableModel;

/**
 * Panel Quản lý & Tra cứu Căn hộ, Hộ gia đình, Nhân khẩu, Cư trú & Import CSV (UC005 - UC007).
 */
public class HouseholdPanel extends JPanel {
    private final User actor;
    private final HouseholdService service = new HouseholdService();

    private final DefaultTableModel aptModel = UiUtil.readOnlyModel("ID", "Số căn hộ", "Tầng", "Diện tích (m²)", "Trạng thái");
    private final DefaultTableModel hhModel = UiUtil.readOnlyModel("ID", "Mã hộ", "Số căn hộ", "Chủ hộ", "SĐT", "Trạng thái");
    private final DefaultTableModel resModel = UiUtil.readOnlyModel("ID", "Họ tên", "Ngày sinh", "Giới tính", "CCCD", "Quan hệ", "ID Hộ", "Cư trú");
    private final DefaultTableModel recModel = UiUtil.readOnlyModel("ID", "Nhân khẩu", "Loại", "Từ ngày", "Đến ngày", "Lý do");

    private final JTable aptTable = new JTable(aptModel);
    private final JTable hhTable = new JTable(hhModel);
    private final JTable resTable = new JTable(resModel);
    private final JTable recTable = new JTable(recModel);
    private final JTextField txtKeyword = new JTextField(18);

    public HouseholdPanel(User actor) {
        this.actor = actor;
        setLayout(new BorderLayout(8, 8));
        initUI();
        reloadAll();
    }

    private void initUI() {
        JPanel top = new JPanel(new FlowLayout(FlowLayout.LEFT, 8, 6));
        top.add(new JLabel("Tra cứu:"));
        top.add(txtKeyword);
        JButton btnSearch = new JButton("Tìm kiếm");
        top.add(btnSearch);

        if (SessionContext.isAdmin(actor)) {
            JButton btnAddApt = UiUtil.primaryButton("+ Căn hộ");
            JButton btnAddHh = UiUtil.primaryButton("+ Hộ gia đình");
            JButton btnAddRes = UiUtil.primaryButton("+ Nhân khẩu");
            JButton btnAddEvent = new JButton("+ Biến động/Tạm trú");
            JButton btnImport = new JButton("Nhập CSV (UC007)");
            top.add(btnAddApt); top.add(btnAddHh); top.add(btnAddRes); top.add(btnAddEvent); top.add(btnImport);
            btnAddApt.addActionListener(e -> addApartment());
            btnAddHh.addActionListener(e -> addHousehold());
            btnAddRes.addActionListener(e -> addResident());
            btnAddEvent.addActionListener(e -> addResidenceEvent());
            btnImport.addActionListener(e -> importCsv());
        }
        add(top, BorderLayout.NORTH);

        JTabbedPane subTabs = new JTabbedPane();
        UiUtil.rightAlignColumn(aptTable, 3);
        subTabs.addTab("Hộ gia đình", new JScrollPane(hhTable));
        subTabs.addTab("Căn hộ", new JScrollPane(aptTable));
        if (!SessionContext.isTreasurer(actor)) {
            JSplitPane resSplit = new JSplitPane(JSplitPane.VERTICAL_SPLIT, new JScrollPane(resTable), new JScrollPane(recTable));
            resSplit.setResizeWeight(0.65);
            subTabs.addTab("Nhân khẩu & Cư trú", resSplit);
        } else {
            subTabs.addTab("Nhân khẩu (ẩn CCCD)", new JScrollPane(resTable));
        }
        add(subTabs, BorderLayout.CENTER);

        btnSearch.addActionListener(e -> reloadAll());
    }

    private void reloadAll() {
        try {
            String kw = txtKeyword.getText();
            List<Apartment> apts = service.lookupApartments(actor, kw);
            aptModel.setRowCount(0);
            for (Apartment a : apts) {
                aptModel.addRow(new Object[]{a.getId(), a.getApartmentNumber(), a.getFloor(), a.getArea(), a.getStatus()});
            }
            List<Household> hhs = service.lookupHouseholds(actor, kw);
            hhModel.setRowCount(0);
            for (Household h : hhs) {
                hhModel.addRow(new Object[]{h.getId(), h.getHouseholdCode(), h.getApartmentNumber(), h.getHeadResidentName(), h.getPhone(), h.getStatus()});
            }
            List<Resident> ress = service.lookupResidents(actor, null, kw, null);
            resModel.setRowCount(0);
            for (Resident r : ress) {
                resModel.addRow(new Object[]{r.getId(), r.getFullName(), FormatUtil.formatDate(r.getDateOfBirth()), r.getGender(), r.getIdNumber(), r.getRelationship(), r.getHouseholdId(), r.getStatus()});
            }
            if (!SessionContext.isTreasurer(actor)) {
                List<ResidenceRecord> recs = service.lookupResidenceRecords(actor, null, null, null);
                recModel.setRowCount(0);
                for (ResidenceRecord rr : recs) {
                    recModel.addRow(new Object[]{rr.getId(), rr.getResidentName(), rr.getType(), FormatUtil.formatDate(rr.getFromDate()), FormatUtil.formatDate(rr.getToDate()), rr.getReason()});
                }
            }
        } catch (Exception ex) {
            UiUtil.showError(this, ex);
        }
    }

    private void addApartment() {
        JTextField fNum = new JTextField();
        JTextField fFloor = new JTextField();
        JTextField fArea = new JTextField();
        if (JOptionPane.showConfirmDialog(this, new Object[]{"Số căn hộ:", fNum, "Tầng:", fFloor, "Diện tích (m²):", fArea}, "Thêm căn hộ (UC005)", JOptionPane.OK_CANCEL_OPTION) == JOptionPane.OK_OPTION) {
            try {
                service.createApartment(actor, fNum.getText(), Integer.parseInt(fFloor.getText().trim()), new BigDecimal(fArea.getText().trim()), "VACANT");
                reloadAll();
            } catch (Exception ex) { UiUtil.showError(this, ex); }
        }
    }

    private void addHousehold() {
        JTextField fCode = new JTextField();
        JTextField fAptId = new JTextField();
        JTextField fPhone = new JTextField();
        if (JOptionPane.showConfirmDialog(this, new Object[]{"Mã hộ:", fCode, "ID Căn hộ:", fAptId, "Số điện thoại:", fPhone}, "Thêm hộ gia đình (UC005)", JOptionPane.OK_CANCEL_OPTION) == JOptionPane.OK_OPTION) {
            try {
                service.createHousehold(actor, fCode.getText(), Long.parseLong(fAptId.getText().trim()), fPhone.getText());
                reloadAll();
            } catch (Exception ex) { UiUtil.showError(this, ex); }
        }
    }

    private void addResident() {
        JTextField fHhId = new JTextField();
        JTextField fName = new JTextField();
        JTextField fDob = new JTextField("1990-01-01");
        JComboBox<String> fGender = new JComboBox<>(new String[]{"Nam", "Nữ", "Khác"});
        JTextField fIdNum = new JTextField();
        JTextField fRel = new JTextField("Thành viên");
        Object[] msg = {"ID Hộ:", fHhId, "Họ tên:", fName, "Ngày sinh (yyyy-MM-dd):", fDob, "Giới tính:", fGender, "CCCD:", fIdNum, "Quan hệ chủ hộ:", fRel};
        if (JOptionPane.showConfirmDialog(this, msg, "Thêm nhân khẩu (UC005)", JOptionPane.OK_CANCEL_OPTION) == JOptionPane.OK_OPTION) {
            try {
                LocalDate dob = fDob.getText().isBlank() ? null : LocalDate.parse(fDob.getText().trim());
                service.createResident(actor, Long.parseLong(fHhId.getText().trim()), fName.getText(), dob, (String) fGender.getSelectedItem(), fIdNum.getText(), fRel.getText(), "THUONG_TRU");
                reloadAll();
            } catch (Exception ex) { UiUtil.showError(this, ex); }
        }
    }

    private void addResidenceEvent() {
        JTextField fResId = new JTextField();
        JComboBox<String> fType = new JComboBox<>(new String[]{"TAM_TRU", "TAM_VANG", "CHUYEN_DI"});
        JTextField fFrom = new JTextField(LocalDate.now().toString());
        JTextField fTo = new JTextField();
        JTextField fReason = new JTextField();
        Object[] msg = {"ID Nhân khẩu:", fResId, "Loại biến động:", fType, "Từ ngày (yyyy-MM-dd):", fFrom, "Đến ngày (yyyy-MM-dd):", fTo, "Lý do:", fReason};
        if (JOptionPane.showConfirmDialog(this, msg, "Đăng ký tạm trú/tạm vắng (UC005)", JOptionPane.OK_CANCEL_OPTION) == JOptionPane.OK_OPTION) {
            try {
                LocalDate from = LocalDate.parse(fFrom.getText().trim());
                LocalDate to = fTo.getText().isBlank() ? null : LocalDate.parse(fTo.getText().trim());
                service.recordResidenceEvent(actor, Long.parseLong(fResId.getText().trim()), (String) fType.getSelectedItem(), from, to, fReason.getText());
                reloadAll();
            } catch (Exception ex) { UiUtil.showError(this, ex); }
        }
    }

    private void importCsv() {
        JComboBox<String> cbType = new JComboBox<>(new String[]{"APARTMENT", "RESIDENT"});
        if (JOptionPane.showConfirmDialog(this, new Object[]{"Chọn loại biểu mẫu CSV:", cbType}, "Nhập dữ liệu chuẩn hóa (UC007)", JOptionPane.OK_CANCEL_OPTION) != JOptionPane.OK_OPTION) {
            return;
        }
        JFileChooser fc = new JFileChooser();
        if (fc.showOpenDialog(this) == JFileChooser.APPROVE_OPTION) {
            try {
                File f = fc.getSelectedFile();
                String content = Files.readString(f.toPath(), StandardCharsets.UTF_8);
                String type = (String) cbType.getSelectedItem();
                HouseholdService.ImportPreviewResult preview = service.previewCsvImport(actor, type, content);
                if (preview.errorRows > 0) {
                    UiUtil.showInfo(this, "Phát hiện " + preview.errorRows + " dòng lỗi:\n" + String.join("\n", preview.errors));
                    return;
                }
                if (JOptionPane.showConfirmDialog(this, "Hợp lệ " + preview.validRows + " dòng. Xác nhận nhập?", "Xác nhận import", JOptionPane.YES_NO_OPTION) == JOptionPane.YES_OPTION) {
                    ImportHistory ih = service.executeCsvImport(actor, type, f.getName(), content);
                    UiUtil.showInfo(this, "Đã nhập thành công " + ih.getValidRows() + " dòng từ " + ih.getFileName());
                    reloadAll();
                }
            } catch (Exception ex) { UiUtil.showError(this, ex); }
        }
    }
}
