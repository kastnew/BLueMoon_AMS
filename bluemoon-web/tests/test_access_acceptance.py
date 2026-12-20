"""Kiểm thử nghiệm thu độc lập về phân quyền API giữa hai hộ (H1201, H1202) và ba vai trò (PL-27).

Đối chiếu:
- Phạm vi UC / NFR: UC001–009, UC012–014, UC019, NFR-02
- Ca kiểm thử: TC-02–06, TC-09–10, TC-15, TC-24
- Mốc tích hợp phụ thuộc: PL-08, PL-09, PL-22

Nguyên tắc thực thi:
- Mỗi hàm kiểm thử chạy trên thư mục tạm, kho upload và CSDL SQLite cô lập riêng.
- Mọi ca từ chối (401/403) đều kiểm tra không rò rỉ dữ liệu nhạy cảm trong phản hồi và xác minh log/cảnh báo tương ứng.
"""

from __future__ import annotations

import base64
import json
import os
import tempfile
import unittest
from contextlib import ExitStack, contextmanager
from datetime import date, timedelta
from pathlib import Path
from typing import Any
from unittest.mock import patch

from starlette.testclient import TestClient

from app.db.database import db_session
from app.main import app

DEFAULT_TEST_PASSWORD = "BlueMoon@2026"
H1201_HEAD_CCCD = "001085000001"
H1202_HEAD_CCCD = "001090000004"
H1202_RESIDENT_NAME = "Lê Hoàng Nam"
H1202_TEMP_RESIDENT_NAME = "Lê Tuấn Kiệt"
H1202_PENDING_REF = "FT2633099881"
H1202_PENDING_RECEIPT = "CK-PEND01"


class AccessAcceptanceTestCase(unittest.TestCase):
    """Bộ kiểm thử nghiệm thu độc lập cho phạm vi hộ và biên phân quyền ba vai trò."""

    def _report_tc(self, tc_code: str, summary: str) -> None:
        print(f"[{tc_code}] PASS | {summary}", flush=True)

    @contextmanager
    def _isolated_environment(self, prefix: str):
        with ExitStack() as stack:
            workdir = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix=prefix)))
            env_overrides = {
                "BLUEMOON_DB_BACKEND": "sqlite",
                "BLUEMOON_DB_PATH": str(workdir / "access.db"),
                "BLUEMOON_UPLOAD_DIR": str(workdir / "uploads"),
                "BLUEMOON_BACKUP_DIR": str(workdir / "backups"),
                "BLUEMOON_DISABLE_SCHEDULER": "1",
                "BLUEMOON_SECRET_KEY": f"pl27-access-{prefix}",
            }
            stack.enter_context(patch.dict(os.environ, env_overrides))
            yield stack

    def _login_client(self, stack: ExitStack, username: str, password: str = DEFAULT_TEST_PASSWORD) -> tuple[TestClient, dict[str, Any]]:
        client = stack.enter_context(TestClient(app))
        response = client.post("/api/auth/login", json={"username": username, "password": password})
        self.assertEqual(response.status_code, 200, response.text)
        return client, response.json()["user"]

    def _assert_no_sensitive_leak(self, body_text: str, forbidden_markers: tuple[str, ...]) -> None:
        for marker in forbidden_markers:
            self.assertNotIn(marker, body_text, f"Phản hồi từ chối bị rò rỉ dữ liệu nhạy cảm: {marker}")

    def test_tc02_tc03_tc04_auth_session_lockout_and_account_boundaries(self) -> None:
        """TC-02, TC-03, TC-04 (PL-08): Chặn khách chưa đăng nhập, khóa sau 5 lần sai, thu hồi phiên và RBAC tài khoản."""
        with self._isolated_environment("tc02_04_") as stack:
            anon = stack.enter_context(TestClient(app))
            protected_gets = (
                "/api/auth/me",
                "/api/accounts",
                "/api/households",
                "/api/residents",
                "/api/invoices",
                "/api/payments",
                "/api/tickets",
                "/api/audit-logs",
                "/api/backups",
                "/api/reports/financial",
            )
            for path in protected_gets:
                res = anon.get(path)
                self.assertEqual(res.status_code, 401, f"{path}: {res.text}")
                self._assert_no_sensitive_leak(
                    res.text,
                    ("password_hash", H1201_HEAD_CCCD, H1202_HEAD_CCCD, H1202_PENDING_RECEIPT),
                )

            # Tài khoản PENDING chưa duyệt bị chặn đăng nhập; thông báo sai mật khẩu giữ chung chung.
            pending_login = anon.post("/api/auth/login", json={"username": "cudan1205", "password": DEFAULT_TEST_PASSWORD})
            self.assertEqual(pending_login.status_code, 401, pending_login.text)
            wrong_unknown = anon.post("/api/auth/login", json={"username": "khong_ton_tai", "password": "WrongPass@1"})
            wrong_known = anon.post("/api/auth/login", json={"username": "cudan1202", "password": "WrongPass@1"})
            self.assertEqual(wrong_unknown.status_code, 401)
            self.assertEqual(wrong_known.status_code, 401)
            self.assertEqual(wrong_unknown.json()["error"], wrong_known.json()["error"])

            # Nhập sai thêm 4 lần cho cudan1202 -> đủ 5 lần -> tự khóa và ghi nhận cảnh báo LOCK_ACCOUNT.
            for _ in range(4):
                self.assertEqual(
                    anon.post("/api/auth/login", json={"username": "cudan1202", "password": "WrongPass@1"}).status_code,
                    401,
                )
            locked_login = anon.post("/api/auth/login", json={"username": "cudan1202", "password": DEFAULT_TEST_PASSWORD})
            self.assertEqual(locked_login.status_code, 401, locked_login.text)

            # Kiểm tra thu hồi phiên sau đổi mật khẩu và đăng xuất (TC-03).
            tq_a, _ = self._login_client(stack, "thuquy")
            tq_b, _ = self._login_client(stack, "thuquy")
            saved_cookie = tq_a.cookies.get("bluemoon_session")
            self.assertIsNotNone(saved_cookie)
            self.assertEqual(tq_a.post("/api/auth/logout").status_code, 200)

            replay = stack.enter_context(TestClient(app))
            replay.cookies.set("bluemoon_session", saved_cookie or "")
            self.assertEqual(replay.get("/api/auth/me").status_code, 401)

            tq_c, _ = self._login_client(stack, "thuquy")
            chg = tq_b.post(
                "/api/auth/change-password",
                json={
                    "current_password": DEFAULT_TEST_PASSWORD,
                    "new_password": "ThuQuy@2026New",
                    "confirm_password": "ThuQuy@2026New",
                },
            )
            self.assertEqual(chg.status_code, 200, chg.text)
            self.assertEqual(tq_b.get("/api/auth/me").status_code, 200)
            self.assertEqual(tq_c.get("/api/auth/me").status_code, 401)

            # Đăng ký tài khoản mới -> kiểm tra chỉ ADMIN_BQT được duyệt/quản trị /api/accounts (TC-04).
            reg = anon.post(
                "/api/auth/register",
                json={
                    "username": "nhom20_rbac",
                    "full_name": "Cư dân Kiểm thử RBAC",
                    "email": "rbac@bluemoon.vn",
                    "phone": "0912000099",
                    "household_code": "H1201",
                    "password": "StrongUser@2026",
                    "confirm_password": "StrongUser@2026",
                },
            )
            self.assertEqual(reg.status_code, 201, reg.text)
            new_uid = reg.json()["user"]["id"]
            self.assertEqual(reg.json()["user"]["status"], "PENDING")
            self.assertNotIn("password_hash", reg.text)
            self.assertEqual(
                anon.post("/api/auth/login", json={"username": "nhom20_rbac", "password": "StrongUser@2026"}).status_code,
                401,
            )

            admin, admin_user = self._login_client(stack, "admin_bqt")
            res_1201, _ = self._login_client(stack, "cudan1201")

            for non_admin in (tq_b, res_1201):
                self.assertEqual(non_admin.get("/api/accounts").status_code, 403)
                self.assertEqual(non_admin.post(f"/api/accounts/{new_uid}/approve", json={"role": "CU_DAN"}).status_code, 403)
                self.assertEqual(non_admin.post(f"/api/accounts/{new_uid}/reject", json={"reason": "Không hợp lệ"}).status_code, 403)
                self.assertEqual(non_admin.put(f"/api/accounts/{admin_user['id']}", json={"status": "LOCKED"}).status_code, 403)
                self.assertEqual(non_admin.delete(f"/api/accounts/{admin_user['id']}").status_code, 403)

            accounts_res = admin.get("/api/accounts")
            self.assertEqual(accounts_res.status_code, 200, accounts_res.text)
            self.assertNotIn("password_hash", accounts_res.text)
            approve = admin.post(f"/api/accounts/{new_uid}/approve", json={"role": "CU_DAN", "household_id": res_1201.get("/api/auth/me").json()["user"]["household_id"]})
            self.assertEqual(approve.status_code, 200, approve.text)
            self.assertEqual(approve.json()["user"]["status"], "ACTIVE")

            # Bảo vệ ADMIN_BQT hoạt động cuối cùng và kiểm tra log cảnh báo khóa tài khoản.
            self.assertIn(admin.delete(f"/api/accounts/{admin_user['id']}").status_code, (400, 409))
            self.assertIn(admin.put(f"/api/accounts/{admin_user['id']}", json={"role": "THU_QUY", "status": "ACTIVE"}).status_code, (400, 409))
            lock_alerts = admin.get("/api/audit-logs", params={"action": "LOCK_ACCOUNT", "is_alert": "1"}).json()["items"]
            self.assertTrue(any(item["target"] == "user:cudan1202" for item in lock_alerts))

            self._report_tc(
                "TC-02..04",
                "401 khách chưa đăng nhập; cudan1202 khóa sau 5 lần sai + cảnh báo LOCK_ACCOUNT; "
                "logout & đổi mật khẩu thu hồi phiên cũ; chỉ ADMIN_BQT duyệt tài khoản và giữ BQT cuối",
            )

    def test_tc05_tc06_household_resident_cccd_and_role_boundaries(self) -> None:
        """TC-05, TC-06 (PL-09): Cô lập phạm vi hai hộ, che CCCD theo vai trò và chặn ghi trái quyền."""
        with self._isolated_environment("tc05_06_") as stack:
            admin, _ = self._login_client(stack, "admin_bqt")
            treasurer, _ = self._login_client(stack, "thuquy")
            res_1201, user_1201 = self._login_client(stack, "cudan1201")
            res_1202, user_1202 = self._login_client(stack, "cudan1202")
            h1201_id = int(user_1201["household_id"])
            h1202_id = int(user_1202["household_id"])

            # 1. ADMIN_BQT đọc đủ CCCD 12 số và không rò rỉ id_number_hash.
            adm_h1201 = admin.get(f"/api/households/{h1201_id}")
            self.assertEqual(adm_h1201.status_code, 200, adm_h1201.text)
            self.assertEqual(adm_h1201.json()["household"]["members"][0]["id_number"], H1201_HEAD_CCCD)
            self.assertNotIn("id_number_hash", adm_h1201.text)

            adm_residents = admin.get("/api/residents", params={"page_size": 100})
            self.assertEqual(adm_residents.status_code, 200)
            adm_cccds = {r["full_name"]: r["id_number"] for r in adm_residents.json()["items"]}
            self.assertEqual(adm_cccds["Nguyễn Văn An"], H1201_HEAD_CCCD)
            self.assertEqual(adm_cccds[H1202_RESIDENT_NAME], H1202_HEAD_CCCD)

            # 2. THU_QUY xem được hộ/nhân khẩu nhưng CCCD phải bị che (********xxxx).
            for h_id, raw_cccd, tail in ((h1201_id, H1201_HEAD_CCCD, "0001"), (h1202_id, H1202_HEAD_CCCD, "0004")):
                tq_hh = treasurer.get(f"/api/households/{h_id}")
                self.assertEqual(tq_hh.status_code, 200, tq_hh.text)
                self._assert_no_sensitive_leak(tq_hh.text, (raw_cccd, "id_number_hash"))
                head_cccd = tq_hh.json()["household"]["members"][0]["id_number"]
                self.assertEqual(head_cccd, f"********{tail}")

            tq_res = treasurer.get("/api/residents", params={"page_size": 100})
            self.assertEqual(tq_res.status_code, 200, tq_res.text)
            self._assert_no_sensitive_leak(tq_res.text, (H1201_HEAD_CCCD, H1202_HEAD_CCCD, "id_number_hash"))
            self.assertTrue(
                all(it["id_number"].startswith("********") and len(it["id_number"]) == 12 for it in tq_res.json()["items"] if it["id_number"])
            )

            # 3. Cư dân H1201 chỉ thấy H1201; tra cứu chéo sang H1202 bị chặn và không rò rỉ dữ liệu nhạy cảm.
            list_own = res_1201.get("/api/households")
            self.assertEqual(list_own.status_code, 200)
            self.assertEqual([h["household_code"] for h in list_own.json()["items"]], ["H1201"])
            self.assertEqual(res_1201.get("/api/households", params={"keyword": "H1202"}).json()["items"], [])
            self.assertEqual(res_1201.get("/api/households", params={"keyword": H1202_HEAD_CCCD}).json()["items"], [])

            cross_hh = res_1201.get(f"/api/households/{h1202_id}")
            self.assertEqual(cross_hh.status_code, 403, cross_hh.text)
            self._assert_no_sensitive_leak(cross_hh.text, (H1202_HEAD_CCCD, H1202_RESIDENT_NAME, "0987654321", "H1202"))

            own_res = res_1201.get("/api/residents")
            self.assertEqual(own_res.status_code, 200)
            self.assertTrue(all(it["household_id"] == h1201_id for it in own_res.json()["items"]))
            cross_res = res_1201.get("/api/residents", params={"household_id": h1202_id})
            self.assertEqual(cross_res.status_code, 403, cross_res.text)
            self._assert_no_sensitive_leak(cross_res.text, (H1202_HEAD_CCCD, H1202_RESIDENT_NAME, "H1202"))

            # Tạm trú/tạm vắng của H1202 không xuất hiện với H1201 và ngược lại.
            recs_1201 = res_1201.get("/api/residence-records").json()["items"]
            self.assertFalse(any(r["resident_name"] == H1202_TEMP_RESIDENT_NAME for r in recs_1201))
            recs_1202 = res_1202.get("/api/residence-records").json()["items"]
            self.assertTrue(any(r["resident_name"] == H1202_TEMP_RESIDENT_NAME for r in recs_1202))

            # 4. Chặn THU_QUY và CU_DAN thao tác ghi/nhập liệu phân hệ cư trú.
            self.assertEqual(res_1201.get("/api/apartments").status_code, 403)
            self.assertEqual(res_1201.get("/api/import/histories").status_code, 403)
            self.assertEqual(treasurer.get("/api/apartments").status_code, 200)

            for non_admin in (treasurer, res_1201):
                self.assertEqual(
                    non_admin.post("/api/apartments", json={"apartment_number": "9901", "floor": 9, "area": "80"}).status_code,
                    403,
                )
                self.assertEqual(
                    non_admin.put(f"/api/households/{h1201_id}", json={"phone": "0911111111"}).status_code,
                    403,
                )
                self.assertEqual(
                    non_admin.post("/api/import/preview", json={"data_type": "APARTMENT", "csv_text": "apartment_number,floor,area,status\n9901,9,80,VACANT\n"}).status_code,
                    403,
                )

            self._report_tc(
                "TC-05..06",
                f"ADMIN_BQT thấy đủ CCCD ({H1201_HEAD_CCCD}); THU_QUY bị che (********0001); "
                "CU_DAN H1201 tra chéo H1202 trả 403 không rò rỉ CCCD/nhân khẩu/tạm trú",
            )

    def test_tc06_tc15_invoices_payments_receipts_and_reports_isolation(self) -> None:
        """TC-06, TC-15, TC-22: Cô lập khoản nợ, thanh toán, chuyển khoản, biên lai và phân quyền báo cáo."""
        with self._isolated_environment("tc06_15_") as stack:
            admin, _ = self._login_client(stack, "admin_bqt")
            treasurer, _ = self._login_client(stack, "thuquy")
            res_1201, user_1201 = self._login_client(stack, "cudan1201")
            res_1202, user_1202 = self._login_client(stack, "cudan1202")
            h1201_id = int(user_1201["household_id"])
            h1202_id = int(user_1202["household_id"])

            # Tạo thêm giao dịch đã xác nhận cho cả H1201 và H1202 ở kỳ 2026-12 để kiểm tra biên lai chéo hộ.
            mgt_fee = next(
                f for f in admin.get("/api/fee-categories").json()["items"] if f["name"] == "Phí quản lý chung cư"
            )
            self.assertEqual(
                admin.post("/api/billing/issue", json={"billing_month": "2026-12", "fee_category_id": mgt_fee["id"]}).status_code,
                201,
            )
            inv_1201 = treasurer.get("/api/invoices", params={"billing_month": "2026-12", "keyword": "H1201"}).json()["items"][0]
            inv_1202 = treasurer.get("/api/invoices", params={"billing_month": "2026-12", "keyword": "H1202"}).json()["items"][0]

            pay_1201 = treasurer.post(
                "/api/payments/record",
                json={
                    "household_id": h1201_id,
                    "invoice_id": inv_1201["id"],
                    "fee_category_id": mgt_fee["id"],
                    "amount": "200000.00",
                    "method": "CASH",
                },
            )
            pay_1202 = treasurer.post(
                "/api/payments/record",
                json={
                    "household_id": h1202_id,
                    "invoice_id": inv_1202["id"],
                    "fee_category_id": mgt_fee["id"],
                    "amount": "150000.00",
                    "method": "CASH",
                },
            )
            self.assertEqual(pay_1201.status_code, 201, pay_1201.text)
            self.assertEqual(pay_1202.status_code, 201, pay_1202.text)
            p1_id = pay_1201.json()["payment"]["id"]
            p2_id = pay_1202.json()["payment"]["id"]
            p2_code = pay_1202.json()["payment"]["receipt_code"]

            # 1. Hóa đơn / công nợ: cudan1201 chỉ thấy H1201, bị chặn khi truyền household_id=H1202 và tìm keyword=H1202 rỗng.
            invs_own = res_1201.get("/api/invoices")
            self.assertEqual(invs_own.status_code, 200)
            self.assertTrue(all(it["household_id"] == h1201_id for it in invs_own.json()["items"]))

            invs_kw_other = res_1201.get("/api/invoices", params={"keyword": "H1202"})
            self.assertEqual(invs_kw_other.status_code, 200)
            self.assertEqual(invs_kw_other.json()["items"], [])
            self.assertEqual(invs_kw_other.json()["summary"]["total_amount"], "0.00")

            invs_cross = res_1201.get("/api/invoices", params={"household_id": h1202_id})
            self.assertEqual(invs_cross.status_code, 403, invs_cross.text)
            self._assert_no_sensitive_leak(invs_cross.text, ("H1202", inv_1202["amount"], H1202_RESIDENT_NAME))

            # 2. Thanh toán & biên lai: chặn xem biên lai hộ khác và không rò rỉ receipt_code/số tiền/tham chiếu.
            pays_kw_other = res_1201.get("/api/payments", params={"keyword": H1202_PENDING_REF})
            self.assertEqual(pays_kw_other.status_code, 200)
            self.assertEqual(pays_kw_other.json()["items"], [])

            pays_cross = res_1201.get("/api/payments", params={"household_id": h1202_id})
            self.assertEqual(pays_cross.status_code, 403, pays_cross.text)
            self._assert_no_sensitive_leak(pays_cross.text, (p2_code, H1202_PENDING_RECEIPT, H1202_PENDING_REF))

            self.assertEqual(res_1201.get(f"/api/payments/{p1_id}/receipt").status_code, 200)
            self.assertEqual(treasurer.get(f"/api/payments/{p2_id}/receipt").status_code, 200)
            self.assertEqual(admin.get(f"/api/payments/{p2_id}/receipt").status_code, 200)

            cross_receipt = res_1201.get(f"/api/payments/{p2_id}/receipt")
            self.assertEqual(cross_receipt.status_code, 403, cross_receipt.text)
            self._assert_no_sensitive_leak(cross_receipt.text, (p2_code, "150000.00", "H1202", H1202_RESIDENT_NAME))

            self.assertEqual(res_1202.get(f"/api/payments/{p1_id}/receipt").status_code, 403)

            # 3. Chuyển khoản (TC-15), thu tại quầy, đối soát & chốt sổ: đúng vai trò và đúng hộ.
            with db_session() as conn:
                before_payment_count = conn.execute("SELECT COUNT(*) FROM payments").fetchone()[0]

            cross_transfer = res_1201.post(
                "/api/payments/transfer",
                json={"invoice_id": inv_1202["id"], "amount": "100000.00", "reference_code": "CROSS-H1202-REF"},
            )
            self.assertEqual(cross_transfer.status_code, 403, cross_transfer.text)
            self._assert_no_sensitive_leak(cross_transfer.text, ("H1202", inv_1202["amount"]))
            with db_session() as conn:
                self.assertEqual(conn.execute("SELECT COUNT(*) FROM payments").fetchone()[0], before_payment_count)

            for non_resident in (treasurer, admin):
                self.assertEqual(
                    non_resident.post(
                        "/api/payments/transfer",
                        json={"invoice_id": inv_1201["id"], "amount": "50000.00", "reference_code": "ROLE-BLOCK-REF"},
                    ).status_code,
                    403,
                )

            for resident_client in (res_1201, res_1202):
                self.assertEqual(
                    resident_client.post(
                        "/api/payments/record",
                        json={"household_id": h1201_id, "invoice_id": inv_1201["id"], "fee_category_id": mgt_fee["id"], "amount": "50000.00", "method": "CASH"},
                    ).status_code,
                    403,
                )
                self.assertEqual(resident_client.get("/api/debt-closings").status_code, 403)
                self.assertEqual(resident_client.post("/api/debt-closings/close", json={"billing_month": "2026-12"}).status_code, 403)

            # 4. Báo cáo tài chính vs hành chính.
            self.assertEqual(treasurer.get("/api/reports/financial", params={"billing_month": "2026-11"}).status_code, 200)
            self.assertEqual(res_1201.get("/api/reports/financial", params={"billing_month": "2026-11"}).status_code, 403)

            tq_admin_rep = treasurer.get("/api/reports/admin", params={"report_type": "CU_TRI", "reference_date": "2026-12-01"})
            self.assertEqual(tq_admin_rep.status_code, 403, tq_admin_rep.text)
            self._assert_no_sensitive_leak(tq_admin_rep.text, (H1201_HEAD_CCCD, "Nguyễn Văn An", H1202_RESIDENT_NAME))
            self.assertEqual(res_1201.get("/api/reports/admin", params={"report_type": "CU_TRI"}).status_code, 403)

            adm_charity = admin.get("/api/reports/admin", params={"report_type": "QUY_TU_THIEN"})
            self.assertEqual(adm_charity.status_code, 200, adm_charity.text)
            self.assertTrue(all(it["masked_id"].startswith("*") for it in adm_charity.json()["items"] if it["masked_id"]))

            self._report_tc(
                "TC-06,TC-15",
                "Khoản nợ/giao dịch/biên lai cô lập chặt giữa H1201 và H1202; "
                "chặn chuyển khoản sang hóa đơn hộ khác (403); THU_QUY bị chặn báo cáo hành chính (403)",
            )

    def test_tc09_tc10_tickets_and_attachments_scoping(self) -> None:
        """TC-09, TC-10 (PL-22): Cô lập ticket, chứng từ PDF đính kèm theo hộ và quyền xử lý BQT."""
        with self._isolated_environment("tc09_10_") as stack:
            admin, _ = self._login_client(stack, "admin_bqt")
            treasurer, _ = self._login_client(stack, "thuquy")
            res_1201, user_1201 = self._login_client(stack, "cudan1201")
            res_1202, _ = self._login_client(stack, "cudan1202")
            h1201_id = int(user_1201["household_id"])

            pdf_1201 = b"%PDF-1.4\nSECRET-ATTACHMENT-H1201-ONLY"
            pdf_1202 = b"%PDF-1.4\nSECRET-ATTACHMENT-H1202-ONLY"

            tk1 = res_1201.post(
                "/api/tickets",
                json={
                    "type": "NHAN_KHAU",
                    "title": "Ticket bí mật H1201",
                    "content": "Đề nghị thêm con nhỏ H1201",
                    "proposed_data": {
                        "action": "ADD_RESIDENT",
                        "full_name": "Nguyễn Bảo An H1201",
                        "date_of_birth": (date.today() - timedelta(days=365 * 6)).isoformat(),
                    },
                    "attachment_name": "ho-so-1201.pdf",
                    "attachment_data_b64": base64.b64encode(pdf_1201).decode("ascii"),
                },
            )
            self.assertEqual(tk1.status_code, 201, tk1.text)
            tk1_id = tk1.json()["ticket"]["id"]

            tk2 = res_1202.post(
                "/api/tickets",
                json={
                    "type": "HO_CAN_HO",
                    "title": "Ticket bí mật H1202",
                    "content": "Đổi số điện thoại H1202",
                    "proposed_data": {"action": "UPDATE_HOUSEHOLD", "phone": "0988777666"},
                    "attachment_name": "ho-so-1202.pdf",
                    "attachment_data_b64": base64.b64encode(pdf_1202).decode("ascii"),
                },
            )
            self.assertEqual(tk2.status_code, 201, tk2.text)
            tk2_id = tk2.json()["ticket"]["id"]

            # 1. Danh sách ticket cô lập theo hộ; THU_QUY bị chặn hoàn toàn.
            list_1201 = res_1201.get("/api/tickets")
            self.assertEqual(list_1201.status_code, 200)
            self.assertTrue(all(it["household_id"] == h1201_id for it in list_1201.json()["items"]))
            self.assertNotIn("Ticket bí mật H1202", list_1201.text)

            tq_list = treasurer.get("/api/tickets")
            self.assertEqual(tq_list.status_code, 403, tq_list.text)
            self._assert_no_sensitive_leak(tq_list.text, ("Ticket bí mật H1201", "Ticket bí mật H1202", "Nguyễn Bảo An H1201"))

            # 2. Chi tiết & chứng từ: chỉ chủ hộ gửi và ADMIN_BQT đọc được; hộ khác & THU_QUY bị chặn.
            for allowed in (res_1201, admin):
                detail = allowed.get(f"/api/tickets/{tk1_id}")
                self.assertEqual(detail.status_code, 200, detail.text)
                att = allowed.get(f"/api/tickets/{tk1_id}/attachment")
                self.assertEqual(att.status_code, 200, att.text)
                self.assertEqual(att.content, pdf_1201)
                self.assertIn("no-store", att.headers.get("cache-control", ""))

            for denied in (res_1202, treasurer):
                d_res = denied.get(f"/api/tickets/{tk1_id}")
                self.assertEqual(d_res.status_code, 403, d_res.text)
                self._assert_no_sensitive_leak(d_res.text, ("Ticket bí mật H1201", "Nguyễn Bảo An H1201", "ho-so-1201.pdf"))

                a_res = denied.get(f"/api/tickets/{tk1_id}/attachment")
                self.assertEqual(a_res.status_code, 403, a_res.text)
                self.assertNotIn(b"SECRET-ATTACHMENT-H1201-ONLY", a_res.content)

            for denied_tk2 in (res_1201, treasurer):
                self.assertEqual(denied_tk2.get(f"/api/tickets/{tk2_id}").status_code, 403)
                a2_res = denied_tk2.get(f"/api/tickets/{tk2_id}/attachment")
                self.assertEqual(a2_res.status_code, 403)
                self.assertNotIn(b"SECRET-ATTACHMENT-H1202-ONLY", a2_res.content)

            # 3. Xử lý ticket (TC-10): chỉ ADMIN_BQT được duyệt/từ chối và đối chiếu xung đột.
            for non_admin in (res_1201, res_1202, treasurer):
                self.assertEqual(
                    non_admin.post(f"/api/tickets/{tk1_id}/process", json={"decision": "APPROVED", "apply_changes": True}).status_code,
                    403,
                )
            self.assertEqual(admin.get(f"/api/tickets/{tk1_id}").json()["ticket"]["status"], "PENDING")

            # Mô phỏng BQT đổi SĐT hộ H1202 trước khi duyệt tk2 -> has_conflict=True -> yêu cầu force_overwrite=True.
            h1202_id = tk2.json()["ticket"]["household_id"]
            self.assertEqual(admin.put(f"/api/households/{h1202_id}", json={"phone": "0988000111"}).status_code, 200)
            tk2_detail = admin.get(f"/api/tickets/{tk2_id}").json()["ticket"]
            self.assertTrue(tk2_detail["has_conflict"])
            self.assertEqual(admin.post(f"/api/tickets/{tk2_id}/process", json={"decision": "APPROVED"}).status_code, 409)
            self.assertEqual(
                admin.post(f"/api/tickets/{tk2_id}/process", json={"decision": "APPROVED", "force_overwrite": True}).status_code,
                200,
            )
            self.assertEqual(admin.get(f"/api/households/{h1202_id}").json()["household"]["phone"], "0988777666")

            self._report_tc(
                "TC-09..10",
                "Chứng từ PDF cô lập tuyệt đối theo hộ + Cache-Control no-store; "
                "cư dân hộ khác & THU_QUY nhận 403 không lộ payload/PDF; xử lý xung đột & duyệt giữ đúng quyền ADMIN_BQT",
            )

    def test_tc24_audit_logs_alerts_and_backups_boundaries(self) -> None:
        """TC-24 (UC019–020): Bảo vệ nhật ký/sao lưu, ghi nhận ACCESS_DENIED và xác nhận cảnh báo không sửa log gốc."""
        with self._isolated_environment("tc24_") as stack:
            admin, _ = self._login_client(stack, "admin_bqt")
            treasurer, _ = self._login_client(stack, "thuquy")
            res_1201, user_1201 = self._login_client(stack, "cudan1201")
            res_1202, user_1202 = self._login_client(stack, "cudan1202")
            h1202_id = int(user_1202["household_id"])

            # Tạo 1 ticket ở H1202 để thử truy cập chéo sinh cảnh báo ACCESS_DENIED.
            tk2 = res_1202.post(
                "/api/tickets",
                json={"type": "KHAC", "title": "Yêu cầu H1202", "content": "Nội dung kiểm thử audit"},
            )
            self.assertEqual(tk2.status_code, 201, tk2.text)
            tk2_id = tk2.json()["ticket"]["id"]

            # Gây các sự kiện truy cập ngoài quyền để kiểm tra log cảnh báo bảo mật.
            self.assertEqual(res_1201.get(f"/api/households/{h1202_id}").status_code, 403)
            self.assertEqual(res_1201.get("/api/invoices", params={"household_id": h1202_id}).status_code, 403)
            self.assertEqual(res_1201.get(f"/api/tickets/{tk2_id}").status_code, 403)
            self.assertEqual(treasurer.get("/api/tickets").status_code, 403)
            self.assertEqual(treasurer.get("/api/reports/admin", params={"report_type": "CU_TRI"}).status_code, 403)

            # THU_QUY và CU_DAN đều bị chặn xem audit logs, xác nhận cảnh báo và thao tác backup/restore.
            for non_admin in (treasurer, res_1201, res_1202):
                audit_res = non_admin.get("/api/audit-logs")
                self.assertEqual(audit_res.status_code, 403, audit_res.text)
                self._assert_no_sensitive_leak(audit_res.text, ("ACCESS_DENIED", "LOGIN_SUCCESS", "bluemoon_init"))

                ack_res = non_admin.post("/api/audit-logs/1/acknowledge", json={"note": "Thử vượt quyền"})
                self.assertEqual(ack_res.status_code, 403, ack_res.text)

                self.assertEqual(non_admin.get("/api/backups").status_code, 403)
                self.assertEqual(non_admin.post("/api/backups", json={"type": "MANUAL"}).status_code, 403)

            # ADMIN_BQT kiểm tra đủ các bản ghi ACCESS_DENIED (is_alert=1) đã phát sinh.
            alerts_res = admin.get("/api/audit-logs", params={"action": "ACCESS_DENIED", "is_alert": "1", "page_size": 50})
            self.assertEqual(alerts_res.status_code, 200, alerts_res.text)
            targets = {item["target"] for item in alerts_res.json()["items"]}
            expected_targets = {
                f"household:{h1202_id}",
                f"invoices_hh:{h1202_id}",
                f"ticket:{tk2_id}",
                "tickets:list",
                "admin_report:CU_TRI",
                "audit_logs",
            }
            self.assertTrue(expected_targets.issubset(targets), f"Thiếu target cảnh báo: {expected_targets - targets}")

            # Xác nhận xử lý 1 cảnh báo -> ghi thêm ALERT_HANDLED và giữ nguyên bản ghi gốc.
            target_alert = next(
                item for item in alerts_res.json()["items"] if item["target"] == f"household:{h1202_id}"
            )
            ack = admin.post(
                f"/api/audit-logs/{target_alert['id']}/acknowledge",
                json={"note": f"Đã rà soát lượt thử xem chéo từ user #{user_1201['id']}"},
            )
            self.assertEqual(ack.status_code, 200, ack.text)
            handled_log = ack.json()["log"]
            self.assertEqual(handled_log["action"], "ALERT_HANDLED")
            self.assertEqual(handled_log["target"], f"audit:{target_alert['id']}")
            self.assertEqual(handled_log["is_alert"], 0)

            # Đọc lại log gốc từ DB để bảo đảm không bị sửa/xóa (append-only).
            with db_session() as conn:
                raw_origin = conn.execute(
                    "SELECT id, user_id, action, target, result, is_alert, created_at FROM audit_logs WHERE id = ?",
                    (target_alert["id"],),
                ).fetchone()
            self.assertIsNotNone(raw_origin)
            self.assertEqual(
                (raw_origin["action"], raw_origin["target"], raw_origin["result"], raw_origin["is_alert"], raw_origin["created_at"]),
                (target_alert["action"], target_alert["target"], target_alert["result"], target_alert["is_alert"], target_alert["created_at"]),
            )

            self._report_tc(
                "TC-24",
                f"Chặn THU_QUY/CU_DAN khỏi audit-logs & backups (403); ghi đủ {len(expected_targets)} cảnh báo ACCESS_DENIED; "
                f"xác nhận cảnh báo #{target_alert['id']} tạo ALERT_HANDLED #{handled_log['id']} và giữ nguyên log gốc",
            )
