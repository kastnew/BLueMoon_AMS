"""Kiểm thử tích hợp đầu-cuối trên MySQL 8 thật (PL-29 / TC-27)."""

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


class MySqlEndToEndIntegrationTest(unittest.TestCase):
    def setUp(self) -> None:
        self.database = os.environ.get("BLUEMOON_TEST_INTEGRATION_MYSQL_DATABASE", "").strip()
        if not self.database:
            self.skipTest("Cần đặt BLUEMOON_TEST_INTEGRATION_MYSQL_DATABASE trỏ đến schema MySQL thử trống.")
        self.assertTrue(
            self.database.startswith("bluemoon_test_"),
            "Chỉ dùng schema thử bắt đầu bằng bluemoon_test_.",
        )
        self.tmpdir = Path(tempfile.mkdtemp(prefix="bluemoon_mysql_e2e_"))
        self.prev_env = {
            k: os.environ.get(k)
            for k in (
                "BLUEMOON_DB_BACKEND",
                "BLUEMOON_MYSQL_DATABASE",
                "BLUEMOON_BACKUP_DIR",
                "BLUEMOON_UPLOAD_DIR",
                "BLUEMOON_SECRET_KEY",
            )
        }
        self.addCleanup(self._restore_env)
        self.addCleanup(shutil.rmtree, self.tmpdir, True)
        os.environ["BLUEMOON_DB_BACKEND"] = "mysql"
        os.environ["BLUEMOON_MYSQL_DATABASE"] = self.database
        os.environ["BLUEMOON_BACKUP_DIR"] = str(self.tmpdir / "backups")
        os.environ["BLUEMOON_UPLOAD_DIR"] = str(self.tmpdir / "uploads")
        os.environ["BLUEMOON_SECRET_KEY"] = "test-secret-mysql-integration"

        from app.db.database import db_session, init_db
        from app.main import app

        with db_session() as conn:
            conn.execute(f"DROP DATABASE IF EXISTS `{self.database}`")
            conn.execute(
                f"CREATE DATABASE `{self.database}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
            conn.execute(f"USE `{self.database}`")

        init_db(seed_data=True)
        self.app = app

    def _restore_env(self) -> None:
        for k, v in self.prev_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def tearDown(self) -> None:
        pass

    def test_mysql_end_to_end_auth_invoices_notifications_and_audit(self) -> None:
        client = TestClient(self.app)
        self.assertEqual(client.get("/api/health").status_code, 200)

        r_login = client.post(
            "/api/auth/login",
            json={"username": "admin_bqt", "password": "BlueMoon@2026"},
        )
        self.assertEqual(r_login.status_code, 200, r_login.text)

        r_inv = client.get("/api/invoices?page=1&page_size=5")
        self.assertEqual(r_inv.status_code, 200, r_inv.text)
        self.assertIsInstance(r_inv.json().get("items"), list)

        r_noti = client.post(
            "/api/notifications",
            json={
                "title": "PL29-MYSQL-SMOKE",
                "content": "Kiểm thử ghi thông báo trên MySQL 8",
                "type": "THONG_BAO",
                "target_group": "ALL",
                "status": "PUBLISHED",
            },
        )
        self.assertEqual(r_noti.status_code, 201, r_noti.text)

        r_audit = client.get("/api/audit-logs?page=1&page_size=10")
        self.assertEqual(r_audit.status_code, 200, r_audit.text)
        self.assertGreater(r_audit.json()["total"], 0)

        saved_cookie = client.cookies.get("bluemoon_session")
        self.assertEqual(client.post("/api/auth/logout").status_code, 200)
        replay = TestClient(self.app)
        replay.cookies.set("bluemoon_session", saved_cookie)
        self.assertEqual(replay.get("/api/auth/me").status_code, 401)


if __name__ == "__main__":
    unittest.main()
