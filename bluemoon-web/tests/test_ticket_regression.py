"""PL-22: kiểm thử duyệt đồng thời và phân quyền chứng từ."""

import base64
import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

from starlette.testclient import TestClient

from app.db.database import db_session
from app.main import app


class TicketRegressionTest(unittest.TestCase):
    def _login(self, client, username):
        response = client.post("/api/auth/login", json={"username": username, "password": "BlueMoon@2026"})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["user"]

    def _submit(self, client, ttype, title, proposed, **attachment):
        response = client.post("/api/tickets", json={
            "type": ttype, "title": title, "content": "Đề xuất kiểm thử PL-22", "proposed_data": proposed, **attachment,
        })
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()["ticket"]["id"]

    def _check_workflow(self):
        maker, admin, other, treasurer = (TestClient(app) for _ in range(4))
        for client in (maker, admin, other, treasurer):
            self.addCleanup(client.close)
        household = self._login(maker, "cudan1201")["household_id"]
        self._login(admin, "admin_bqt")
        self._login(other, "cudan1202")
        self._login(treasurer, "thuquy")

        name = "Nhân khẩu kiểm thử duyệt một lần"
        evidence = b"%PDF-1.4\nPL-22"
        ticket = self._submit(maker, "NHAN_KHAU", "Duyệt đồng thời PL-22", {
            "action": "ADD_RESIDENT", "full_name": name,
            "date_of_birth": (date.today() - timedelta(days=365 * 7)).isoformat(),
        }, attachment_name="chung-tu.pdf", attachment_data_b64=base64.b64encode(evidence).decode("ascii"))
        url = f"/api/tickets/{ticket}/attachment"
        for authorized in (maker, admin):
            response = authorized.get(url)
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.content, evidence)
            self.assertIn("no-store", response.headers["cache-control"])
        for denied in (other, treasurer):
            self.assertEqual(denied.get(url).status_code, 403)
        with db_session() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM residents WHERE full_name = ?", (name,)).fetchone()[0], 0)

        start = Barrier(2, timeout=10)

        def approve():
            with TestClient(app) as checker:
                self._login(checker, "admin_bqt")
                start.wait()
                return checker.post(f"/api/tickets/{ticket}/process", json={"decision": "APPROVED", "apply_changes": True})

        with ThreadPoolExecutor(max_workers=2) as executor:
            pending = [executor.submit(approve) for _ in range(2)]
            responses = [job.result(timeout=30) for job in pending]
        self.assertEqual(sorted(r.status_code for r in responses), [200, 409], [r.text for r in responses])
        with db_session() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM residents WHERE full_name = ?", (name,)).fetchone()[0], 1)
            audit = conn.execute("SELECT COUNT(*) FROM audit_logs WHERE action = 'TICKET_PROCESS' AND target = ?", (f"ticket:{ticket}",))
            self.assertEqual(audit.fetchone()[0], 1)
            notifications = conn.execute("SELECT COUNT(*) FROM notifications WHERE type = 'KET_QUA_TICKET' AND related_entity_id = ?", (ticket,))
            self.assertEqual(notifications.fetchone()[0], 1)

        ticket = self._submit(maker, "HO_CAN_HO", "Đối chiếu điện thoại PL-22", {
            "action": "UPDATE_HOUSEHOLD", "phone": "0912345678",
        })
        changed = admin.put(f"/api/households/{household}", json={"phone": "0912345679"})
        self.assertEqual(changed.status_code, 200, changed.text)
        detail = admin.get(f"/api/tickets/{ticket}").json()["ticket"]
        self.assertTrue(detail["has_conflict"])
        route = f"/api/tickets/{ticket}/process"
        self.assertEqual(admin.post(route, json={"decision": "APPROVED"}).status_code, 409)
        self.assertEqual(admin.post(route, json={"decision": "APPROVED", "force_overwrite": "false"}).status_code, 400)
        self.assertEqual(admin.get(f"/api/tickets/{ticket}").json()["ticket"]["status"], "PENDING")
        self.assertEqual(admin.post(route, json={"decision": "APPROVED", "force_overwrite": True}).status_code, 200)
        self.assertEqual(admin.get(f"/api/households/{household}").json()["household"]["phone"], "0912345678")

    def _check_seed_residence_ticket(self):
        """Ticket gia hạn tạm trú mẫu phải duyệt được và nối tiếp hồ sơ cũ."""
        with TestClient(app) as admin:
            self._login(admin, "admin_bqt")
            with db_session() as conn:
                ticket = conn.execute(
                    "SELECT id FROM tickets WHERE type = 'TAM_TRU_TAM_VANG' AND status = 'PENDING'",
                ).fetchone()["id"]
            response = admin.post(f"/api/tickets/{ticket}/process", json={"decision": "APPROVED"})
            self.assertEqual(response.status_code, 200, response.text)
            resident = response.json()["ticket"]["proposed_json"]["resident_id"]
            with db_session() as conn:
                periods = conn.execute(
                    "SELECT from_date, to_date FROM residence_records WHERE resident_id = ? ORDER BY from_date", (resident,),
                ).fetchall()
            self.assertEqual(
                [(str(p["from_date"]), str(p["to_date"])) for p in periods],
                [("2026-10-01", "2027-03-31"), ("2027-04-01", "2027-06-30")],
            )

    def _check_event_notifications(self):
        """Mỗi phản hồi khác nhau tạo một thông báo; phản hồi lặp y hệt và ID trùng giữa hai bảng được xử lý đúng."""
        maker, admin, guest = (TestClient(app) for _ in range(3))
        for client in (maker, admin, guest):
            self.addCleanup(client.close)
        self._login(maker, "cudan1201")
        self._login(admin, "admin_bqt")

        ticket = self._submit(maker, "KHAC", "Thông báo từng lần phản hồi", None)
        for decision, note in (
            ("NEED_INFO", "Cần ảnh CCCD"), ("NEED_INFO", "Cần ảnh CCCD"),
            ("NEED_INFO", "Ảnh mờ, vui lòng gửi lại"), ("APPROVED", "Đã đủ hồ sơ"),
        ):
            response = admin.post(f"/api/tickets/{ticket}/process", json={"decision": decision, "response": note})
            self.assertEqual(response.status_code, 200, response.text)
        inbox = maker.get("/api/notifications?page=1&page_size=100").json()["items"]
        contents = [n["content"] for n in inbox if n["title"].startswith(f"Kết quả xử lý yêu cầu #{ticket}:")]
        self.assertCountEqual(contents, [
            "Trạng thái: NEED_INFO. Phản hồi của BQT: Cần ảnh CCCD",
            "Trạng thái: NEED_INFO. Phản hồi của BQT: Ảnh mờ, vui lòng gửi lại",
            "Trạng thái: APPROVED. Phản hồi của BQT: Đã đủ hồ sơ",
        ])

        # Tạo người đăng ký và ticket có cùng ID: BQT phải nhận cả hai thông báo.
        user = 0
        while user <= ticket:
            response = guest.post("/api/auth/register", json={
                "username": f"trungid{user}", "full_name": "Người đăng ký trùng ID", "household_code": "H1201",
                "password": "BlueMoon@2026", "confirm_password": "BlueMoon@2026",
            })
            self.assertEqual(response.status_code, 201, response.text)
            user = response.json()["user"]["id"]
        while ticket < user:
            ticket = self._submit(maker, "KHAC", f"Trùng ID sau #{ticket}", None)
        self.assertEqual(ticket, user)
        with db_session() as conn:
            titles = [row["title"] for row in conn.execute(
                "SELECT title FROM notifications WHERE target_group = 'ADMIN_BQT' AND type = 'THONG_BAO' AND related_entity_id = ?",
                (ticket,),
            ).fetchall()]
        self.assertEqual(len(titles), 2, titles)
        self.assertTrue(any(title.startswith(f"Yêu cầu mới #{ticket}:") for title in titles), titles)

    def _check_supplement(self):
        """OBS-22: cư dân bổ sung được phiếu BQT trả lại, đúng hộ và đúng trạng thái."""
        maker, admin, other = (TestClient(app) for _ in range(3))
        for client in (maker, admin, other):
            self.addCleanup(client.close)
        self._login(maker, "cudan1201")
        self._login(admin, "admin_bqt")
        self._login(other, "cudan1202")

        first, second = b"%PDF-1.4\nlan 1", b"%PDF-1.4\nlan 2"
        encoded = lambda raw: base64.b64encode(raw).decode("ascii")
        title = "Đèn hành lang bị hỏng"
        ticket = self._submit(maker, "KHAC", title, None, attachment_name="cu.pdf", attachment_data_b64=encoded(first))
        url = f"/api/tickets/{ticket}/supplement"
        extra = {"content": "Đèn cạnh thang máy tầng 12"}
        self.assertEqual(maker.post(url, json=extra).status_code, 409)

        asked = {"decision": "NEED_INFO", "response": "Cho biết vị trí"}
        self.assertEqual(admin.post(f"/api/tickets/{ticket}/process", json=asked).status_code, 200)
        again = maker.post("/api/tickets", json={"type": "KHAC", "title": title, "content": "Gửi lại"})
        self.assertEqual(again.status_code, 409)
        self.assertIn(f"#{ticket}", again.json()["error"])

        self.assertEqual(other.post(url, json=extra).status_code, 403)
        self.assertEqual(admin.post(url, json=extra).status_code, 403)
        self.assertEqual(maker.post(url, json={"content": "  "}).status_code, 400)
        self.assertEqual(maker.post(url, json={
            **extra, "attachment_name": "sai.exe", "attachment_data_b64": encoded(second),
        }).status_code, 400)
        unchanged = maker.get(f"/api/tickets/{ticket}").json()["ticket"]
        self.assertEqual((unchanged["status"], unchanged["content"]), ("NEED_INFO", "Đề xuất kiểm thử PL-22"))

        # Chỉ gửi chữ thì giữ chứng từ cũ.
        response = maker.post(url, json=extra)
        self.assertEqual(response.status_code, 200, response.text)
        detail = response.json()["ticket"]
        self.assertEqual(detail["status"], "PENDING")
        self.assertTrue(detail["content"].startswith("Đề xuất kiểm thử PL-22\n\n[Bổ sung lúc "), detail["content"])
        self.assertTrue(detail["content"].endswith(extra["content"]), detail["content"])
        self.assertEqual(admin.get(f"/api/tickets/{ticket}/attachment").content, first)
        self.assertEqual(maker.post(url, json=extra).status_code, 409)

        # Gửi tệp mới thì thay chứng từ, sau đó BQT duyệt được.
        self.assertEqual(admin.post(f"/api/tickets/{ticket}/process", json=asked).status_code, 200)
        response = maker.post(url, json={
            "content": "Gửi ảnh rõ hơn", "attachment_name": "moi.pdf", "attachment_data_b64": encoded(second),
        })
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(admin.get(f"/api/tickets/{ticket}/attachment").content, second)
        inbox = admin.get("/api/notifications?page=1&page_size=100").json()["items"]
        self.assertEqual(sum(n["title"].startswith(f"Cư dân bổ sung yêu cầu #{ticket}:") for n in inbox), 2)
        response = admin.post(f"/api/tickets/{ticket}/process", json={"decision": "APPROVED"})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(maker.post(url, json=extra).status_code, 409)

    def _run_backend(self, backend, database=""):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {
            "BLUEMOON_DB_BACKEND": backend, "BLUEMOON_MYSQL_DATABASE": database,
            "BLUEMOON_DB_PATH": str(Path(tmp) / "tickets.db"),
            "BLUEMOON_UPLOAD_DIR": str(Path(tmp) / "uploads"), "BLUEMOON_BACKUP_DIR": str(Path(tmp) / "backups"),
            "BLUEMOON_SECRET_KEY": "test-ticket-regression", "BLUEMOON_DISABLE_SCHEDULER": "1",
        }):
            if backend == "mysql":
                with db_session() as conn:
                    self.assertEqual(conn.execute(
                        "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = DATABASE()",
                    ).fetchone()[0], 0)
            with TestClient(app):
                self._check_workflow()
                self._check_seed_residence_ticket()
                self._check_event_notifications()
                self._check_supplement()

    def test_ticket_workflow_sqlite(self):
        self._run_backend("sqlite")

    def test_ticket_workflow_mysql(self):
        database = os.environ.get("BLUEMOON_TEST_TICKET_MYSQL_DATABASE")
        if not database:
            self.skipTest("Cần schema MySQL thử trống BLUEMOON_TEST_TICKET_MYSQL_DATABASE.")
        self.assertTrue(database.startswith("bluemoon_test_"))
        self._run_backend("mysql", database)
