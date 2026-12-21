"""Hồi quy Nhật ký hoạt động, bộ lọc, cảnh báo và xác nhận append-only (PL-28 / TC-24)."""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from starlette.testclient import TestClient  # noqa: E402


class AuditLogAndAlertRegressionTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = Path(tempfile.mkdtemp(prefix="bluemoon_audit_"))
        self.db_path = self.tmpdir / "test_audit.db"
        os.environ["BLUEMOON_DB_PATH"] = str(self.db_path)
        os.environ["BLUEMOON_BACKUP_DIR"] = str(self.tmpdir / "backups")
        os.environ["BLUEMOON_SECRET_KEY"] = "test-secret-audit-regression"

        from app.db.database import init_db
        from app.main import app

        init_db(seed_data=True, db_path=self.db_path)
        self.app = app

    def tearDown(self) -> None:
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _login(self, username: str, password: str = "BlueMoon@2026") -> TestClient:
        client = TestClient(self.app)
        res = client.post("/api/auth/login", json={"username": username, "password": password})
        self.assertEqual(res.status_code, 200, res.text)
        return client

    def test_filters_by_user_action_alert_and_date_range(self) -> None:
        from app.dao import system_dao
        from app.db.database import get_connection

        today = date.today()
        yesterday = (today - timedelta(days=1)).isoformat()
        two_days_ago = (today - timedelta(days=2)).isoformat()
        tomorrow = (today + timedelta(days=1)).isoformat()

        with get_connection() as conn:
            uid = conn.execute("SELECT id FROM users WHERE username = 'thuquy'").fetchone()["id"]
            system_dao.insert_audit_log(
                conn, uid, "PL28_OLD_EVENT", "invoice:10", "OK", 0, f"{two_days_ago} 09:00:00"
            )
            system_dao.insert_audit_log(
                conn, uid, "PL28_YESTERDAY_ALERT", "auth:thuquy", "WARN", 1, f"{yesterday} 14:30:00"
            )
            conn.commit()

        admin = self._login("admin_bqt")

        # Lọc theo người dùng (keyword='thuquy') và action
        r_user = admin.get("/api/audit-logs?keyword=thuquy&action=PL28_YESTERDAY_ALERT&page=1&page_size=20")
        self.assertEqual(r_user.status_code, 200, r_user.text)
        items = r_user.json()["items"]
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["action"], "PL28_YESTERDAY_ALERT")
        self.assertEqual(items[0]["is_alert"], 1)

        # Lọc theo khoảng ngày: từ yesterday đến yesterday chỉ thấy bản ghi hôm qua
        r_range = admin.get(
            f"/api/audit-logs?from_date={yesterday}&to_date={yesterday}&page=1&page_size=50"
        )
        self.assertEqual(r_range.status_code, 200, r_range.text)
        actions = {row["action"] for row in r_range.json()["items"]}
        self.assertIn("PL28_YESTERDAY_ALERT", actions)
        self.assertNotIn("PL28_OLD_EVENT", actions)

        # Khoảng ngày tương lai trả rỗng
        r_empty = admin.get(f"/api/audit-logs?from_date={tomorrow}&to_date={tomorrow}")
        self.assertEqual(r_empty.status_code, 200, r_empty.text)
        self.assertEqual(r_empty.json()["total"], 0)

        # Lọc is_alert=1 chỉ trả cảnh báo
        r_alerts = admin.get("/api/audit-logs?is_alert=1&page=1&page_size=50")
        self.assertEqual(r_alerts.status_code, 200, r_alerts.text)
        self.assertTrue(all(int(row["is_alert"]) == 1 for row in r_alerts.json()["items"]))

    def test_append_only_alert_acknowledgement(self) -> None:
        from app.dao import system_dao
        from app.db.database import get_connection

        with get_connection() as conn:
            orig_id = system_dao.insert_audit_log(
                conn, None, "LOCK_ACCOUNT", "user:cudan1201", "5 failed logins", 1, "2026-12-20 10:00:00"
            )
            orig_before = dict(conn.execute("SELECT * FROM audit_logs WHERE id = ?", (orig_id,)).fetchone())
            conn.commit()

        admin = self._login("admin_bqt")

        # Ghi chú rỗng bị từ chối
        r_empty_note = admin.post(f"/api/audit-logs/{orig_id}/acknowledge", json={"note": "   "})
        self.assertEqual(r_empty_note.status_code, 400, r_empty_note.text)

        # Log không tồn tại trả 404
        r_missing = admin.post("/api/audit-logs/999999/acknowledge", json={"note": "Checked"})
        self.assertEqual(r_missing.status_code, 404, r_missing.text)

        # Xác nhận hợp lệ -> tạo bản ghi mới ALERT_HANDLED, giữ nguyên bản ghi gốc
        r_ack = admin.post(
            f"/api/audit-logs/{orig_id}/acknowledge",
            json={"note": "Đã liên hệ cư dân và mở khóa"},
        )
        self.assertEqual(r_ack.status_code, 200, r_ack.text)
        ack_log = r_ack.json()["log"]
        self.assertEqual(ack_log["action"], "ALERT_HANDLED")
        self.assertEqual(ack_log["target"], f"audit:{orig_id}")
        self.assertEqual(int(ack_log["is_alert"]), 0)
        self.assertNotEqual(int(ack_log["id"]), orig_id)

        with get_connection() as conn:
            orig_after = dict(conn.execute("SELECT * FROM audit_logs WHERE id = ?", (orig_id,)).fetchone())
        self.assertEqual(orig_before, orig_after)

    def test_non_admin_roles_blocked_and_logged(self) -> None:
        guest = TestClient(self.app)
        self.assertEqual(guest.get("/api/audit-logs").status_code, 401)
        self.assertEqual(guest.post("/api/audit-logs/1/acknowledge", json={"note": "x"}).status_code, 401)

        for uname in ("thuquy", "cudan1201"):
            c = self._login(uname)
            self.assertEqual(c.get("/api/audit-logs").status_code, 403)
            self.assertEqual(c.post("/api/audit-logs/1/acknowledge", json={"note": "x"}).status_code, 403)

        admin = self._login("admin_bqt")
        r_denied = admin.get("/api/audit-logs?action=ACCESS_DENIED&is_alert=1&page=1&page_size=20")
        self.assertEqual(r_denied.status_code, 200, r_denied.text)
        results = {row["result"] for row in r_denied.json()["items"]}
        self.assertIn("ROLE:THU_QUY", results)
        self.assertIn("ROLE:CU_DAN", results)


if __name__ == "__main__":
    unittest.main()
