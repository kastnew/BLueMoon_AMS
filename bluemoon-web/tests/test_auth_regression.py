"""Hồi quy vòng đời tài khoản, thu hồi phiên và bảo vệ BQT cuối (PL-08)."""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from starlette.testclient import TestClient  # noqa: E402


class AuthLifecycleRegressionTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = Path(tempfile.mkdtemp(prefix="bluemoon_auth_"))
        self.db_path = self.tmpdir / "test_auth.db"
        os.environ["BLUEMOON_DB_PATH"] = str(self.db_path)
        os.environ["BLUEMOON_BACKUP_DIR"] = str(self.tmpdir / "backups")
        os.environ["BLUEMOON_SECRET_KEY"] = "test-secret-auth-regression"

        from app.db.database import init_db
        from app.main import app

        init_db(seed_data=True, db_path=self.db_path)
        self.app = app

    def tearDown(self) -> None:
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_pending_and_lockout_after_five_failures(self) -> None:
        client = TestClient(self.app)

        # Tài khoản PENDING bị chặn đăng nhập
        r_pending = client.post(
            "/api/auth/login",
            json={"username": "cudan1205", "password": "BlueMoon@2026"},
        )
        self.assertIn(r_pending.status_code, (401, 403), r_pending.text)

        # Khóa sau 5 lần nhập sai mật khẩu
        for _ in range(5):
            r_fail = client.post(
                "/api/auth/login",
                json={"username": "cudan1201", "password": "WrongPassword!1"},
            )
            self.assertEqual(r_fail.status_code, 401, r_fail.text)

        # Dù nhập đúng mật khẩu sau khi bị khóa vẫn bị chặn
        r_locked = client.post(
            "/api/auth/login",
            json={"username": "cudan1201", "password": "BlueMoon@2026"},
        )
        self.assertIn(r_locked.status_code, (401, 403), r_locked.text)

    def test_wrong_current_password_preserves_data_and_session(self) -> None:
        client = TestClient(self.app)
        r_login = client.post(
            "/api/auth/login",
            json={"username": "cudan1202", "password": "BlueMoon@2026"},
        )
        self.assertEqual(r_login.status_code, 200, r_login.text)

        r_bad = client.post(
            "/api/auth/change-password",
            json={
                "current_password": "NotCurrent@123",
                "new_password": "NewStrong@2026",
                "confirm_password": "NewStrong@2026",
            },
        )
        self.assertEqual(r_bad.status_code, 400, r_bad.text)

        # Phiên hiện tại và mật khẩu cũ vẫn hoạt động bình thường
        self.assertEqual(client.get("/api/auth/me").status_code, 200)
        client2 = TestClient(self.app)
        self.assertEqual(
            client2.post(
                "/api/auth/login",
                json={"username": "cudan1202", "password": "BlueMoon@2026"},
            ).status_code,
            200,
        )

    def test_logout_and_password_change_revoke_old_sessions(self) -> None:
        client_a = TestClient(self.app)
        client_b = TestClient(self.app)

        self.assertEqual(
            client_a.post(
                "/api/auth/login",
                json={"username": "thuquy", "password": "BlueMoon@2026"},
            ).status_code,
            200,
        )
        self.assertEqual(
            client_b.post(
                "/api/auth/login",
                json={"username": "thuquy", "password": "BlueMoon@2026"},
            ).status_code,
            200,
        )

        # Lưu cookie của client_a trước khi logout để kiểm tra bị thu hồi
        saved_cookie = client_a.cookies.get("bluemoon_session")
        self.assertIsNotNone(saved_cookie)
        self.assertEqual(client_a.post("/api/auth/logout").status_code, 200)

        client_replay = TestClient(self.app)
        client_replay.cookies.set("bluemoon_session", saved_cookie)
        self.assertEqual(client_replay.get("/api/auth/me").status_code, 401)

        # client_b đổi mật khẩu -> vô hiệu hóa các phiên cũ khác khi có token_version mới
        client_c = TestClient(self.app)
        self.assertEqual(
            client_c.post(
                "/api/auth/login",
                json={"username": "thuquy", "password": "BlueMoon@2026"},
            ).status_code,
            200,
        )
        r_chg = client_b.post(
            "/api/auth/change-password",
            json={
                "current_password": "BlueMoon@2026",
                "new_password": "ThuQuyNew@2026",
                "confirm_password": "ThuQuyNew@2026",
            },
        )
        self.assertEqual(r_chg.status_code, 200, r_chg.text)
        self.assertEqual(client_b.get("/api/auth/me").status_code, 200)
        self.assertEqual(client_c.get("/api/auth/me").status_code, 401)

    def test_revoke_session_jti_portable_sql_for_sqlite_and_mysql(self) -> None:
        from app.dao import auth_dao
        from app.db.database import MySQLConnectionAdapter, get_connection

        # Idempotent trên SQLite (gọi lặp cùng jti không lỗi)
        with get_connection() as conn:
            auth_dao.revoke_session_jti(conn, "jti-dup-test", "2026-12-17T10:00:00+00:00")
            auth_dao.revoke_session_jti(conn, "jti-dup-test", "2026-12-17T10:00:01+00:00")
            conn.commit()
            self.assertTrue(auth_dao.is_session_jti_revoked(conn, "jti-dup-test"))

        # Nhánh MySQLConnectionAdapter phải dùng INSERT IGNORE thay cho INSERT OR IGNORE
        mysql_conn = MagicMock(spec=MySQLConnectionAdapter)
        with patch("app.dao.auth_dao.execute_write") as mock_write:
            auth_dao.revoke_session_jti(mysql_conn, "jti-mysql-1", "2026-12-17T10:00:00+00:00")
            mock_write.assert_called_once()
            sql_arg = mock_write.call_args.args[1]
            self.assertIn("INSERT IGNORE INTO revoked_sessions", sql_arg)
            self.assertNotIn("INSERT OR IGNORE", sql_arg)

    def test_protect_last_active_admin_bqt(self) -> None:
        client = TestClient(self.app)
        r_login = client.post(
            "/api/auth/login",
            json={"username": "admin_bqt", "password": "BlueMoon@2026"},
        )
        self.assertEqual(r_login.status_code, 200, r_login.text)
        admin_id = r_login.json()["user"]["id"]

        r_del = client.delete(f"/api/accounts/{admin_id}")
        self.assertIn(r_del.status_code, (400, 409), r_del.text)

        r_downgrade = client.put(
            f"/api/accounts/{admin_id}",
            json={"role": "THU_QUY", "status": "ACTIVE"},
        )
        self.assertIn(r_downgrade.status_code, (400, 409), r_downgrade.text)

        r_lock = client.put(
            f"/api/accounts/{admin_id}",
            json={"role": "ADMIN_BQT", "status": "LOCKED"},
        )
        self.assertIn(r_lock.status_code, (400, 409), r_lock.text)

    def test_registration_decisions_apply_only_to_pending_accounts(self) -> None:
        """OBS-23: duyệt và từ chối đăng ký không đổi được tài khoản đã qua bước chờ duyệt."""
        from app.db.database import db_session, transaction

        admin = TestClient(self.app)
        login = admin.post("/api/auth/login", json={"username": "admin_bqt", "password": "BlueMoon@2026"})
        admin_id = login.json()["user"]["id"]
        with transaction() as conn:
            conn.execute("UPDATE users SET status = 'DISABLED' WHERE username = 'cudan1202'")

        def snapshot():
            with db_session() as conn:
                rows = conn.execute("SELECT id, username, role, status, household_id, token_version FROM users").fetchall()
            return {row["username"]: dict(row) for row in rows}

        before = snapshot()
        household_id = before["cudan1201"]["household_id"]
        for user_id in (before["cudan1202"]["id"], before["thuquy"]["id"], admin_id):
            for route, body in (("approve", {"role": "CU_DAN", "household_id": household_id}), ("reject", {"reason": "Thử"})):
                with self.subTest(user_id=user_id, route=route):
                    response = admin.post(f"/api/accounts/{user_id}/{route}", json=body)
                    self.assertEqual(response.status_code, 409, response.text)
        self.assertEqual(snapshot(), before)

        pending = before["cudan1205"]
        self.assertEqual(pending["status"], "PENDING")
        self.assertEqual(admin.post(f"/api/accounts/{pending['id']}/approve", json={}).status_code, 200)
        self.assertEqual(snapshot()["cudan1205"]["status"], "ACTIVE")
        self.assertEqual(admin.post(f"/api/accounts/{pending['id']}/approve", json={}).status_code, 409)

    def test_each_lockout_notifies_admin(self) -> None:
        """OBS-18: lần khóa sau vẫn tạo cảnh báo mới cho BQT."""
        from app.db.database import db_session, transaction

        client = TestClient(self.app)
        for expected in (1, 2):
            with patch("app.services.auth_service.datetime") as clock:
                clock.now.return_value = datetime(2026, 12, 25, 10, 30, expected)
                for _ in range(5):
                    client.post("/api/auth/login", json={"username": "cudan1201", "password": "WrongPassword!1"})
            with db_session() as conn:
                contents = [row["content"] for row in conn.execute(
                    "SELECT content FROM notifications WHERE type = 'CANH_BAO' ORDER BY id",
                ).fetchall()]
            self.assertEqual(len(contents), expected, contents)
            self.assertIn(f"10:30:0{expected} ngày 25/12/2026", contents[-1])
            with transaction() as conn:
                conn.execute("UPDATE users SET status = 'ACTIVE', failed_login_attempts = 0 WHERE username = 'cudan1201'")


if __name__ == "__main__":
    unittest.main()
