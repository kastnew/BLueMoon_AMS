"""Kiểm thử bổ sung cho toàn bộ các hạng mục Checklist Phần 7 (SRS v1.0, Bảo mật & Hiệu năng NFR)."""

from __future__ import annotations

import base64
import os
import shutil
import sqlite3
import sys
import tempfile
import time
import unittest
from datetime import date, timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

os.environ["BLUEMOON_DISABLE_SCHEDULER"] = "1"

from starlette.testclient import TestClient  # noqa: E402


class BlueMoonComplianceAndNfrTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = Path(tempfile.mkdtemp(prefix="bluemoon_nfr_"))
        self.db_path = self.tmpdir / "test_bluemoon.db"
        self.backup_dir = self.tmpdir / "backups"
        self.upload_dir = self.tmpdir / "uploads"
        os.environ["BLUEMOON_DB_PATH"] = str(self.db_path)
        os.environ["BLUEMOON_BACKUP_DIR"] = str(self.backup_dir)
        os.environ["BLUEMOON_UPLOAD_DIR"] = str(self.upload_dir)
        os.environ["BLUEMOON_SECRET_KEY"] = "test-secret-key-bluemoon-nfr-2026"

        from app.db.database import init_db
        from app.main import app

        init_db(seed_data=True, db_path=self.db_path)
        self.app = app

    def tearDown(self) -> None:
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _login(self, client: TestClient, username: str, password: str = "BlueMoon@2026") -> dict:
        res = client.post("/api/auth/login", json={"username": username, "password": password})
        self.assertEqual(res.status_code, 200, res.text)
        return res.json()["user"]

    def test_security_encryption_at_rest_session_revocation_and_generic_login(self) -> None:
        # 1. NFR-005: Dữ liệu PII trong SQLite phải được mã hóa (enc:v1:), không lưu plaintext
        raw_conn = sqlite3.connect(str(self.db_path))
        try:
            id_num = raw_conn.execute("SELECT id_number FROM residents WHERE id_number IS NOT NULL LIMIT 1").fetchone()[0]
            hh_phone = raw_conn.execute("SELECT phone FROM households WHERE phone IS NOT NULL LIMIT 1").fetchone()[0]
            u_email = raw_conn.execute("SELECT email FROM users WHERE email IS NOT NULL LIMIT 1").fetchone()[0]
            self.assertTrue(str(id_num).startswith("enc:v1:"), f"CCCD không được mã hóa: {id_num}")
            self.assertTrue(str(hh_phone).startswith("enc:v1:"), f"SĐT hộ không được mã hóa: {hh_phone}")
            self.assertTrue(str(u_email).startswith("enc:v1:"), f"Email không được mã hóa: {u_email}")
        finally:
            raw_conn.close()

        # 2. UC002 luồng 2a: Thông báo lỗi đăng nhập sai phải đồng nhất (chống User Enumeration)
        c1 = TestClient(self.app)
        r_unknown = c1.post("/api/auth/login", json={"username": "khong_ton_tai", "password": "Wrong@123"})
        r_wrong_pw = c1.post("/api/auth/login", json={"username": "cudan1201", "password": "Wrong@123"})
        self.assertEqual(r_unknown.status_code, 401)
        self.assertEqual(r_wrong_pw.status_code, 401)
        self.assertEqual(r_unknown.json()["error"], r_wrong_pw.json()["error"])

        # 3. UC002 / NFR-02: Thu hồi phiên phía máy chủ khi đăng xuất
        self._login(c1, "cudan1201")
        stolen_cookie = c1.cookies.get("bluemoon_session")
        self.assertIsNotNone(stolen_cookie)
        self.assertEqual(c1.post("/api/auth/logout").status_code, 200)

        c_replay = TestClient(self.app)
        c_replay.cookies.set("bluemoon_session", stolen_cookie)
        self.assertEqual(c_replay.get("/api/auth/me").status_code, 401)

        # 4. Đổi mật khẩu vô hiệu hóa phiên của thiết bị khác
        c_dev1 = TestClient(self.app)
        c_dev2 = TestClient(self.app)
        self._login(c_dev1, "cudan1201")
        self._login(c_dev2, "cudan1201")
        r_pw = c_dev1.post(
            "/api/auth/change-password",
            json={"current_password": "BlueMoon@2026", "new_password": "Changed@2026", "confirm_password": "Changed@2026"},
        )
        self.assertEqual(r_pw.status_code, 200)
        self.assertEqual(c_dev1.get("/api/auth/me").status_code, 200)  # Thiết bị vừa đổi vẫn hợp lệ
        self.assertEqual(c_dev2.get("/api/auth/me").status_code, 401)  # Thiết bị cũ bị thu hồi

    def test_maker_checker_update_resident_conflict_detection_and_attachment(self) -> None:
        c_res = TestClient(self.app)
        self._login(c_res, "cudan1201")
        members = c_res.get("/api/residents").json()["items"]
        target = next(m for m in members if m["relationship"] != "Chủ hộ")

        # Gửi ticket UPDATE_RESIDENT kèm chứng từ đính kèm PDF
        sample_pdf_b64 = base64.b64encode(b"%PDF-1.4 sample attachment").decode("ascii")
        r_tk = c_res.post(
            "/api/tickets",
            json={
                "type": "NHAN_KHAU",
                "title": "Đề nghị sửa quan hệ nhân khẩu",
                "content": "Đính chính quan hệ thành viên trong hộ.",
                "proposed_data": {
                    "action": "UPDATE_RESIDENT",
                    "resident_id": target["id"],
                    "full_name": target["full_name"],
                    "date_of_birth": target["date_of_birth"],
                    "gender": target["gender"],
                    "id_number": target["id_number"],
                    "relationship": "Thành viên cập nhật",
                },
                "attachment_name": "giay_to.pdf",
                "attachment_data_b64": sample_pdf_b64,
            },
        )
        self.assertEqual(r_tk.status_code, 201, r_tk.text)
        tid = r_tk.json()["ticket"]["id"]
        self.assertTrue(r_tk.json()["ticket"]["has_attachment"])

        # Cư dân khác bị chặn tải chứng từ (RBAC)
        c_other = TestClient(self.app)
        self._login(c_other, "cudan1202")
        self.assertEqual(c_other.get(f"/api/tickets/{tid}/attachment").status_code, 403)

        # BQT xem được chứng từ và đối chiếu cũ/mới
        c_adm = TestClient(self.app)
        self._login(c_adm, "admin_bqt")
        self.assertEqual(c_adm.get(f"/api/tickets/{tid}/attachment").status_code, 200)
        det = c_adm.get(f"/api/tickets/{tid}").json()["ticket"]
        self.assertFalse(det["has_conflict"])
        self.assertTrue(any(d["field"] == "relationship" for d in det["diff_fields"]))

        # Giả lập hồ sơ gốc bị sửa trước khi duyệt -> phát hiện xung đột (UC009 luồng 2b)
        c_adm.put(f"/api/residents/{target['id']}", json={"relationship": "Đã đổi bởi BQT"})
        r_conflict = c_adm.post(
            f"/api/tickets/{tid}/process",
            json={"decision": "APPROVED", "response": "Duyệt", "apply_changes": True, "force_overwrite": False},
        )
        self.assertEqual(r_conflict.status_code, 409)

        # Xác nhận force_overwrite=True sau khi đối chiếu -> thành công
        r_ok = c_adm.post(
            f"/api/tickets/{tid}/process",
            json={"decision": "APPROVED", "response": "Đã đối chiếu và duyệt", "apply_changes": True, "force_overwrite": True},
        )
        self.assertEqual(r_ok.status_code, 200, r_ok.text)

    def test_residence_overlap_extend_end_early_and_excel_import(self) -> None:
        c_adm = TestClient(self.app)
        self._login(c_adm, "admin_bqt")

        # Kiểm tra tải mẫu Excel (.xlsx) và nhập dữ liệu từ tệp .xlsx (UC007)
        r_tpl = c_adm.get("/api/import/template/APARTMENT?format=xlsx")
        self.assertEqual(r_tpl.status_code, 200)
        self.assertTrue(r_tpl.content.startswith(b"PK"))  # File ZIP/OOXML hợp lệ
        xlsx_b64 = base64.b64encode(r_tpl.content).decode("ascii")

        r_prev = c_adm.post("/api/import/preview", json={"data_type": "APARTMENT", "xlsx_base64": xlsx_b64})
        self.assertEqual(r_prev.status_code, 200, r_prev.text)
        self.assertEqual(r_prev.json()["valid_count"], 2)

        r_conf = c_adm.post(
            "/api/import/confirm",
            json={"data_type": "APARTMENT", "file_name": "mau_can_ho.xlsx", "xlsx_base64": xlsx_b64},
        )
        self.assertEqual(r_conf.status_code, 200, r_conf.text)

        # Hồ sơ cư trú: kiểm tra chồng lấn, gia hạn và kết thúc sớm (UC005)
        members = c_adm.get("/api/residents").json()["items"]
        res_id = members[0]["id"]
        today = date.today()
        r_rec1 = c_adm.post(
            "/api/residence-records",
            json={
                "resident_id": res_id,
                "type": "TAM_VANG",
                "from_date": today.isoformat(),
                "to_date": (today + timedelta(days=5)).isoformat(),
                "address": "Đà Nẵng",
                "reason": "Công tác",
            },
        )
        self.assertEqual(r_rec1.status_code, 201, r_rec1.text)
        rec_id = r_rec1.json()["record"]["id"]

        # Tạo hồ sơ chồng lấn -> 409
        r_ov = c_adm.post(
            "/api/residence-records",
            json={
                "resident_id": res_id,
                "type": "TAM_VANG",
                "from_date": (today + timedelta(days=2)).isoformat(),
                "to_date": (today + timedelta(days=10)).isoformat(),
                "address": "Huế",
                "reason": "Trùng lịch",
            },
        )
        self.assertEqual(r_ov.status_code, 409)

        # Lọc sắp hết hạn (EXPIRING_SOON)
        r_soon = c_adm.get("/api/residence-records?validity=EXPIRING_SOON")
        self.assertEqual(r_soon.status_code, 200)
        self.assertTrue(any(x["id"] == rec_id for x in r_soon.json()["items"]))

        # Gia hạn -> EXTENDED
        r_ext = c_adm.put(
            f"/api/residence-records/{rec_id}",
            json={"action": "EXTEND", "to_date": (today + timedelta(days=30)).isoformat(), "reason": "Gia hạn công tác"},
        )
        self.assertEqual(r_ext.status_code, 200)
        self.assertEqual(r_ext.json()["record"]["status"], "EXTENDED")

        # Kết thúc sớm -> ENDED_EARLY
        r_end = c_adm.put(
            f"/api/residence-records/{rec_id}",
            json={"action": "END_EARLY", "to_date": today.isoformat(), "reason": "Về sớm"},
        )
        self.assertEqual(r_end.status_code, 200)
        self.assertEqual(r_end.json()["record"]["status"], "ENDED_EARLY")

    def test_billing_range_debt_closing_guard_voters_missing_dob_noti_expiry_and_auto_backup(self) -> None:
        c_adm = TestClient(self.app)
        self._login(c_adm, "admin_bqt")

        # UC012: Lọc hóa đơn từ kỳ đến kỳ
        r_rng = c_adm.get("/api/invoices?from_month=2026-09&to_month=2026-10&page_size=200")
        self.assertEqual(r_rng.status_code, 200)
        months = {it["billing_month"] for it in r_rng.json()["items"]}
        self.assertEqual(months, {"2026-09", "2026-10"})

        # UC015 luồng 2a: Kỳ 2026-11 đang có giao dịch chờ đối soát -> chặn chốt nếu không force_close
        r_cls_block = c_adm.post("/api/debt-closings/close", json={"billing_month": "2026-11"})
        self.assertEqual(r_cls_block.status_code, 409)
        r_cls_force = c_adm.post("/api/debt-closings/close", json={"billing_month": "2026-11", "force_close": True})
        self.assertEqual(r_cls_force.status_code, 201, r_cls_force.text)

        # UC016 luồng 3a: Báo cáo cử tri đánh dấu Cần xác minh khi thiếu ngày sinh
        raw_conn = sqlite3.connect(str(self.db_path))
        try:
            hh_id = raw_conn.execute("SELECT id FROM households LIMIT 1").fetchone()[0]
            raw_conn.execute(
                "INSERT INTO residents (full_name, date_of_birth, gender, relationship, household_id, status) VALUES ('Cư Dân Thiếu Ngày Sinh', NULL, 'Nam', 'Thành viên', ?, 'THUONG_TRU')",
                (hh_id,),
            )
            raw_conn.commit()
        finally:
            raw_conn.close()

        r_voters = c_adm.get("/api/reports/admin?report_type=CU_TRI&reference_date=2026-11-28")
        self.assertEqual(r_voters.status_code, 200)
        missing_row = next((it for it in r_voters.json()["items"] if it["full_name"] == "Cư Dân Thiếu Ngày Sinh"), None)
        self.assertIsNotNone(missing_row)
        self.assertIn("CẦN XÁC MINH", missing_row["note"])

        # UC016: Báo cáo tài chính theo khoảng & CSV đủ 3 phần
        r_fin_csv = c_adm.get("/api/reports/export?kind=FINANCIAL&from_month=2026-06&to_month=2026-11")
        self.assertEqual(r_fin_csv.status_code, 200)
        csv_body = r_fin_csv.content.decode("utf-8-sig")
        self.assertIn("I. TỔNG HỢP PHÍ BẮT BUỘC", csv_body)
        self.assertIn("II. TỔNG HỢP QUỸ ĐÓNG GÓP TỰ NGUYỆN", csv_body)
        self.assertIn("III. DANH SÁCH HỘ CÒN NỢ", csv_body)

        # UC017-UC018: Thông báo hết hiệu lực tự ẩn khỏi hộp thư cư dân
        yesterday = (date.today() - timedelta(days=1)).isoformat()
        r_exp_noti = c_adm.post(
            "/api/notifications",
            json={
                "title": "Thông báo đã hết hạn",
                "content": "Nội dung đã hết hiệu lực",
                "type": "THONG_BAO",
                "target_group": "ALL",
                "effective_to": yesterday,
                "status": "PUBLISHED",
            },
        )
        self.assertEqual(r_exp_noti.status_code, 201)
        c_res = TestClient(self.app)
        self._login(c_res, "cudan1201")
        inbox = c_res.get("/api/notifications?scope=inbox").json()["items"]
        self.assertFalse(any(n["title"] == "Thông báo đã hết hạn" for n in inbox))

        # UC020: Bộ lập lịch sao lưu tự động hằng ngày
        from app.services.system_service import run_scheduled_backup_if_due

        auto_bk = run_scheduled_backup_if_due(max_age_hours=24)
        self.assertIsNotNone(auto_bk)
        self.assertEqual(auto_bk["type"], "AUTO")
        self.assertEqual(auto_bk["status"], "VERIFIED")

    def test_nfr_scale_500_households_performance(self) -> None:
        """Kiểm thử hiệu năng quy mô 500 hộ (NFR-01, NFR-011): lập kỳ <= 30s, tìm kiếm hộ > 200 <= 2s, báo cáo <= 10s."""
        from app.db.database import transaction

        # Tạo thêm 500 căn hộ & 500 hộ gia đình
        with transaction() as conn:
            for i in range(1, 501):
                floor = (i % 24) + 5
                apt_num = f"S{i:04d}"
                cur_a = conn.execute(
                    "INSERT INTO apartments (apartment_number, floor, area, status) VALUES (?, ?, '80.00', 'OCCUPIED')",
                    (apt_num, floor),
                )
                conn.execute(
                    "INSERT INTO households (household_code, apartment_id, head_resident_id, status) VALUES (?, ?, NULL, 'ACTIVE')",
                    (f"HS{i:04d}", cur_a.lastrowid),
                )

        c_adm = TestClient(self.app)
        self._login(c_adm, "admin_bqt")

        # 1. Tìm kiếm server-side tìm được hộ thứ 500 (vượt qua giới hạn cũ 200 hộ) trong <= 2 giây
        t0 = time.perf_counter()
        r_search = c_adm.get("/api/households?status=ACTIVE&keyword=HS0500")
        t_search = time.perf_counter() - t0
        self.assertEqual(r_search.status_code, 200)
        self.assertEqual(r_search.json()["total"], 1)
        self.assertEqual(r_search.json()["items"][0]["household_code"], "HS0500")
        self.assertLessEqual(t_search, 2.0, f"Tra cứu mất {t_search:.2f}s (> 2s)")

        # 2. Lập kỳ tính phí tự động cho > 500 hộ trong <= 30 giây (NFR-01)
        fees = c_adm.get("/api/fee-categories?type=BAT_BUOC_DIEN_TICH").json()["items"]
        t1 = time.perf_counter()
        r_issue = c_adm.post("/api/billing/issue", json={"billing_month": "2027-01", "fee_category_id": fees[0]["id"]})
        t_issue = time.perf_counter() - t1
        self.assertEqual(r_issue.status_code, 201, r_issue.text)
        self.assertGreaterEqual(r_issue.json()["issued_count"], 500)
        self.assertLessEqual(t_issue, 30.0, f"Lập kỳ 500 hộ mất {t_issue:.2f}s (> 30s)")

        # 3. Xuất báo cáo tài chính khoảng nhiều kỳ trong <= 10 giây (NFR-01)
        t2 = time.perf_counter()
        r_rep = c_adm.get("/api/reports/financial?from_month=2022-01&to_month=2027-01")
        t_rep = time.perf_counter() - t2
        self.assertEqual(r_rep.status_code, 200)
        self.assertLessEqual(t_rep, 10.0, f"Báo cáo 5 năm mất {t_rep:.2f}s (> 10s)")


if __name__ == "__main__":
    unittest.main()
