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

    def test_ticket_workflow_sqlite(self):
        self._run_backend("sqlite")

    def test_ticket_workflow_mysql(self):
        database = os.environ.get("BLUEMOON_TEST_TICKET_MYSQL_DATABASE")
        if not database:
            self.skipTest("Cần schema MySQL thử trống BLUEMOON_TEST_TICKET_MYSQL_DATABASE.")
        self.assertTrue(database.startswith("bluemoon_test_"))
        self._run_backend("mysql", database)
