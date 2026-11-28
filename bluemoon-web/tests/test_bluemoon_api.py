"""Kiểm thử tích hợp toàn diện cho 20 Use Case (UC001 - UC020) của BlueMoon AMS Web App."""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from starlette.testclient import TestClient  # noqa: E402


class BlueMoonApiTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = Path(tempfile.mkdtemp(prefix="bluemoon_test_"))
        self.db_path = self.tmpdir / "test_bluemoon.db"
        self.backup_dir = self.tmpdir / "backups"
        os.environ["BLUEMOON_DB_PATH"] = str(self.db_path)
        os.environ["BLUEMOON_BACKUP_DIR"] = str(self.backup_dir)
        os.environ["BLUEMOON_SECRET_KEY"] = "test-secret-key-bluemoon-2026"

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

    def test_uc001_to_uc004_auth_rbac_lockout_and_accounts(self) -> None:
        client = TestClient(self.app)

        # UC001: Đăng ký tài khoản mới -> chờ duyệt, chưa thể đăng nhập
        r = client.post(
            "/api/auth/register",
            json={
                "username": "khach_moi",
                "full_name": "Nguyễn Khách Mới",
                "household_code": "H1201",
                "phone": "0912000999",
                "email": "khach@bluemoon.vn",
                "password": "UserPass@2026",
                "confirm_password": "UserPass@2026",
            },
        )
        self.assertEqual(r.status_code, 201, r.text)
        new_uid = r.json()["user"]["id"]

        # Trùng username -> 409
        r_dup = client.post(
            "/api/auth/register",
            json={
                "username": "khach_moi",
                "full_name": "Trùng Tên",
                "password": "UserPass@2026",
                "confirm_password": "UserPass@2026",
            },
        )
        self.assertEqual(r_dup.status_code, 409)

        # Pending login -> 401
        r_pend = client.post("/api/auth/login", json={"username": "khach_moi", "password": "UserPass@2026"})
        self.assertEqual(r_pend.status_code, 401)

        # UC002: Khóa tài khoản sau 5 lần sai mật khẩu + cảnh báo BQT
        for _ in range(5):
            r_bad = client.post("/api/auth/login", json={"username": "cudan1202", "password": "WrongPassword@1"})
            self.assertEqual(r_bad.status_code, 401)
        r_locked = client.post("/api/auth/login", json={"username": "cudan1202", "password": "BlueMoon@2026"})
        self.assertEqual(r_locked.status_code, 401)
        self.assertIn("khóa", r_locked.json()["error"].lower())

        # Admin đăng nhập, kiểm tra cảnh báo + phê duyệt tài khoản mới + mở khóa cudan1202
        self._login(client, "admin_bqt")
        notis = client.get("/api/notifications?scope=inbox&type=CANH_BAO").json()["items"]
        self.assertTrue(any("cudan1202" in n["title"] for n in notis))

        r_app = client.post(f"/api/accounts/{new_uid}/approve", json={"role": "CU_DAN"})
        self.assertEqual(r_app.status_code, 200, r_app.text)
        self.assertEqual(r_app.json()["user"]["status"], "ACTIVE")

        # UC004: Không được vô hiệu hóa quản trị viên cuối cùng
        me = client.get("/api/auth/me").json()["user"]
        r_last = client.put(
            f"/api/accounts/{me['id']}",
            json={"full_name": me["full_name"], "role": "ADMIN_BQT", "status": "DISABLED"},
        )
        self.assertEqual(r_last.status_code, 409)

        # UC003: Cập nhật hồ sơ & đổi mật khẩu
        r_prof = client.put("/api/auth/profile", json={"full_name": "Trưởng BQT BlueMoon", "email": "bqt@bluemoon.vn", "phone": "0901000001"})
        self.assertEqual(r_prof.status_code, 200)
        r_weak = client.post(
            "/api/auth/change-password",
            json={"current_password": "BlueMoon@2026", "new_password": "123", "confirm_password": "123"},
        )
        self.assertEqual(r_weak.status_code, 400)
        r_pw = client.post(
            "/api/auth/change-password",
            json={"current_password": "BlueMoon@2026", "new_password": "NewAdmin@2026", "confirm_password": "NewAdmin@2026"},
        )
        self.assertEqual(r_pw.status_code, 200)

        # Đăng xuất & đăng nhập bằng mật khẩu mới
        client.post("/api/auth/logout")
        self._login(client, "admin_bqt", "NewAdmin@2026")

    def test_uc005_to_uc009_households_privacy_csv_and_maker_checker(self) -> None:
        c_res = TestClient(self.app)
        res_user = self._login(c_res, "cudan1201")
        own_hh_id = res_user["household_id"]

        # UC006: Cư dân chỉ xem được hộ mình, bị chặn xem hộ khác + ghi log cảnh báo
        hhs = c_res.get("/api/households").json()["items"]
        self.assertEqual(len(hhs), 1)
        self.assertEqual(hhs[0]["id"], own_hh_id)

        other_id = own_hh_id + 1
        r_cross = c_res.get(f"/api/households/{other_id}")
        self.assertEqual(r_cross.status_code, 403)

        # UC008: Cư dân gửi Ticket thêm nhân khẩu + Ticket tạm trú
        r_tk = c_res.post(
            "/api/tickets",
            json={
                "type": "NHAN_KHAU",
                "title": "Bổ sung nhân khẩu mới chuyển về",
                "content": "Xin bổ sung bà Trần Thị Lan về ở cùng gia đình.",
                "proposed_data": {
                    "action": "ADD_RESIDENT",
                    "full_name": "Trần Thị Lan",
                    "date_of_birth": "1962-03-10",
                    "gender": "Nữ",
                    "id_number": "001162099888",
                    "relationship": "Mẹ vợ",
                },
            },
        )
        self.assertEqual(r_tk.status_code, 201, r_tk.text)
        ticket_id = r_tk.json()["ticket"]["id"]

        # Trước khi duyệt, nhân khẩu chưa tồn tại trong bảng chính thức
        res_before = c_res.get("/api/residents").json()["items"]
        self.assertFalse(any(r["full_name"] == "Trần Thị Lan" for r in res_before))

        # Thủ quỹ tra cứu hộ: CCCD bị ẩn (UC006)
        c_tq = TestClient(self.app)
        self._login(c_tq, "thuquy")
        hh_tq = c_tq.get(f"/api/households/{own_hh_id}").json()["household"]
        self.assertTrue(all(m["id_number"].startswith("*") for m in hh_tq["members"] if m["id_number"]))

        # BQT duyệt Ticket -> nhân khẩu được ghi nguyên tử vào CSDL (UC009)
        c_adm = TestClient(self.app)
        self._login(c_adm, "admin_bqt")
        r_proc = c_adm.post(
            f"/api/tickets/{ticket_id}/process",
            json={"decision": "APPROVED", "response": "Đã xác minh và phê duyệt.", "apply_changes": True},
        )
        self.assertEqual(r_proc.status_code, 200, r_proc.text)

        # Không thể duyệt lại lần 2
        r_reproc = c_adm.post(
            f"/api/tickets/{ticket_id}/process",
            json={"decision": "REJECTED", "response": "Thử lại"},
        )
        self.assertEqual(r_reproc.status_code, 409)

        hh_after = c_adm.get(f"/api/households/{own_hh_id}").json()["household"]
        self.assertTrue(any(m["full_name"] == "Trần Thị Lan" for m in hh_after["members"]))

        # UC007: Preview & Confirm CSV import (có 1 dòng hợp lệ, 1 dòng trùng lỗi)
        csv_text = "apartment_number,floor,area,status\n1901,19,88.50,VACANT\n1201,12,85.50,VACANT\n"
        r_prev = c_adm.post("/api/import/preview", json={"data_type": "APARTMENT", "csv_text": csv_text})
        self.assertEqual(r_prev.status_code, 200)
        self.assertEqual(r_prev.json()["valid_count"], 1)
        self.assertEqual(r_prev.json()["error_count"], 1)

        r_imp = c_adm.post(
            "/api/import/confirm",
            json={"data_type": "APARTMENT", "file_name": "can_ho_moi.csv", "csv_text": csv_text},
        )
        self.assertEqual(r_imp.status_code, 200, r_imp.text)
        self.assertEqual(r_imp.json()["valid_count"], 1)

        # UC005: Đổi diện tích căn hộ 1201 không làm thay đổi hóa đơn kỳ 2026-11 đã phát hành
        apts = c_adm.get("/api/apartments?keyword=1201").json()["items"]
        apt_1201 = apts[0]
        inv_before = c_adm.get(f"/api/invoices?household_id={own_hh_id}&billing_month=2026-11").json()["items"]
        c_adm.put(
            f"/api/apartments/{apt_1201['id']}",
            json={"apartment_number": "1201", "floor": 12, "area": "99.00", "status": "OCCUPIED"},
        )
        inv_after = c_adm.get(f"/api/invoices?household_id={own_hh_id}&billing_month=2026-11").json()["items"]
        self.assertEqual(inv_before[0]["amount"], inv_after[0]["amount"])

    def test_uc010_to_uc015_billing_decimal_transfer_reconcile_and_closing(self) -> None:
        c_adm = TestClient(self.app)
        self._login(c_adm, "admin_bqt")

        # UC010: Khoản thu đã phát hành không được sửa hồi tố đơn giá
        fees = c_adm.get("/api/fee-categories").json()["items"]
        mgt_fee = next(f for f in fees if "quản lý" in f["name"].lower())
        r_retro = c_adm.put(
            f"/api/fee-categories/{mgt_fee['id']}",
            json={
                "name": mgt_fee["name"],
                "type": mgt_fee["type"],
                "unit_price": "9999.00",
                "start_date": mgt_fee["start_date"],
            },
        )
        self.assertEqual(r_retro.status_code, 409)

        # UC011: Tính thử & phát hành kỳ mới 2026-12 -> kiểm tra chính xác Decimal (85.50 * 7000 = 598500.00)
        r_prev = c_adm.post("/api/billing/preview", json={"billing_month": "2026-12", "fee_category_id": mgt_fee["id"]})
        self.assertEqual(r_prev.status_code, 200, r_prev.text)
        row_1201 = next(it for it in r_prev.json()["items"] if it["household_code"] == "H1201")
        self.assertEqual(row_1201["amount"], "598500.00")

        r_iss = c_adm.post("/api/billing/issue", json={"billing_month": "2026-12", "fee_category_id": mgt_fee["id"]})
        self.assertEqual(r_iss.status_code, 201, r_iss.text)
        # Không phát hành trùng kỳ
        r_iss_dup = c_adm.post("/api/billing/issue", json={"billing_month": "2026-12", "fee_category_id": mgt_fee["id"]})
        self.assertEqual(r_iss_dup.status_code, 409)

        # UC013 -> UC014: Cư dân H1201 gửi chuyển khoản -> chưa giảm nợ; Thủ quỹ đối soát -> giảm nợ
        c_res = TestClient(self.app)
        self._login(c_res, "cudan1201")
        invs_1201 = c_res.get("/api/invoices?billing_month=2026-12").json()["items"]
        inv_dec = invs_1201[0]
        r_tr = c_res.post(
            "/api/payments/transfer",
            json={"invoice_id": inv_dec["id"], "amount": "200000.00", "reference_code": "FT2612000001"},
        )
        self.assertEqual(r_tr.status_code, 201, r_tr.text)
        pay_id = r_tr.json()["payment"]["id"]

        inv_check = c_res.get("/api/invoices?billing_month=2026-12").json()["items"][0]
        self.assertEqual(inv_check["paid_amount"], "0.00")  # Chưa đối soát không giảm nợ

        c_tq = TestClient(self.app)
        self._login(c_tq, "thuquy")
        r_rec = c_tq.post(f"/api/payments/{pay_id}/reconcile", json={"approve": True, "note": "Khớp sao kê"})
        self.assertEqual(r_rec.status_code, 200, r_rec.text)

        inv_after = c_tq.get(f"/api/invoices?household_id={inv_dec['household_id']}&billing_month=2026-12").json()["items"][0]
        self.assertEqual(inv_after["paid_amount"], "200000.00")
        self.assertEqual(inv_after["remaining_amount"], "398500.00")

        # Nộp vượt dư nợ bị từ chối
        r_over = c_tq.post(
            "/api/payments/record",
            json={
                "household_id": inv_dec["household_id"],
                "invoice_id": inv_dec["id"],
                "fee_category_id": inv_dec["fee_category_id"],
                "amount": "500000.00",
                "method": "CASH",
            },
        )
        self.assertEqual(r_over.status_code, 400)

        # Đóng góp tự nguyện ghi riêng, không tạo nợ
        vol_fee = next(f for f in fees if f["type"] == "TU_NGUYEN")
        r_vol = c_tq.post(
            "/api/payments/record",
            json={
                "household_id": inv_dec["household_id"],
                "fee_category_id": vol_fee["id"],
                "amount": "150000.00",
                "method": "CASH",
            },
        )
        self.assertEqual(r_vol.status_code, 201)

        # UC015: Chốt sổ công nợ kỳ 2026-12 -> không cho chốt lần 2
        r_cls = c_tq.post("/api/debt-closings/close", json={"billing_month": "2026-12"})
        self.assertEqual(r_cls.status_code, 201, r_cls.text)
        r_cls_dup = c_tq.post("/api/debt-closings/close", json={"billing_month": "2026-12"})
        self.assertEqual(r_cls_dup.status_code, 409)

    def test_uc016_to_uc020_reports_notifications_audit_and_backup_restore(self) -> None:
        c_tq = TestClient(self.app)
        self._login(c_tq, "thuquy")

        # UC016: Thủ quỹ được xem báo cáo tài chính nhưng bị chặn báo cáo hành chính (ghi log cảnh báo)
        r_fin = c_tq.get("/api/reports/financial?billing_month=2026-11")
        self.assertEqual(r_fin.status_code, 200)
        self.assertIn("expense_note", r_fin.json())

        r_adm_deny = c_tq.get("/api/reports/admin?report_type=CU_TRI&reference_date=2026-11-28")
        self.assertEqual(r_adm_deny.status_code, 403)

        # BQT xuất 4 loại báo cáo hành chính & CSV UTF-8 BOM
        c_adm = TestClient(self.app)
        self._login(c_adm, "admin_bqt")

        r_voters = c_adm.get("/api/reports/admin?report_type=CU_TRI&reference_date=2026-11-28")
        self.assertEqual(r_voters.status_code, 200)
        self.assertTrue(all(it["age"] >= 18 for it in r_voters.json()["items"]))

        r_charity = c_adm.get("/api/reports/admin?report_type=QUY_TU_THIEN")
        self.assertEqual(r_charity.status_code, 200)
        for item in r_charity.json()["items"]:
            if item["masked_id"]:
                self.assertTrue(item["masked_id"].startswith("*"))
            if item["masked_phone"]:
                self.assertTrue(item["masked_phone"].startswith("*"))

        r_csv = c_adm.get("/api/reports/export?kind=ADMIN&report_type=CU_TRI&reference_date=2026-11-28")
        self.assertEqual(r_csv.status_code, 200)
        self.assertTrue(r_csv.content.startswith(b"\xef\xbb\xbf"))

        # UC017 - UC018: Tạo, phát hành và thu hồi thông báo
        r_noti = c_adm.post(
            "/api/notifications",
            json={"title": "Thông báo thử nghiệm", "content": "Nội dung kiểm thử", "type": "THONG_BAO", "target_group": "ALL", "status": "PUBLISHED"},
        )
        self.assertEqual(r_noti.status_code, 201)
        nid = r_noti.json()["notification"]["id"]
        self.assertEqual(c_adm.post(f"/api/notifications/{nid}/revoke").status_code, 200)

        # UC019: Nhật ký ghi nhận cảnh báo ACCESS_DENIED của Thủ quỹ ở trên
        logs = c_adm.get("/api/audit-logs?is_alert=1").json()
        self.assertTrue(any(l["action"] == "ACCESS_DENIED" for l in logs["items"]))
        alert_id = logs["items"][0]["id"]
        self.assertEqual(c_adm.post(f"/api/audit-logs/{alert_id}/acknowledge", json={"note": "Đã nhắc nhở phân quyền"}).status_code, 200)

        # UC020: Sao lưu thực tế -> Kiểm tra toàn vẹn -> Thêm bản ghi mới -> Phục hồi -> Dữ liệu về đúng trạng thái bản sao
        r_bk = c_adm.post("/api/backups", json={"type": "MANUAL"})
        self.assertEqual(r_bk.status_code, 201, r_bk.text)
        bk_id = r_bk.json()["backup"]["id"]
        self.assertEqual(r_bk.json()["backup"]["status"], "VERIFIED")

        r_ver = c_adm.post(f"/api/backups/{bk_id}/verify")
        self.assertEqual(r_ver.status_code, 200)
        self.assertEqual(r_ver.json()["backup"]["status"], "VERIFIED")

        c_adm.post("/api/apartments", json={"apartment_number": "2909", "floor": 29, "area": "105.00", "status": "VACANT"})
        self.assertEqual(len(c_adm.get("/api/apartments?keyword=2909").json()["items"]), 1)

        r_rst = c_adm.post(f"/api/backups/{bk_id}/restore")
        self.assertEqual(r_rst.status_code, 200, r_rst.text)
        self.assertEqual(len(c_adm.get("/api/apartments?keyword=2909").json()["items"]), 0)


if __name__ == "__main__":
    unittest.main()
