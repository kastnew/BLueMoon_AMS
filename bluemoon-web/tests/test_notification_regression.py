"""Hồi quy thông báo theo vai trò, hộ gia đình, thời hạn hiệu lực và thu hồi (PL-14 / TC-23)."""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from starlette.testclient import TestClient  # noqa: E402


class NotificationAudienceAndDatesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = Path(tempfile.mkdtemp(prefix="bluemoon_noti_"))
        self.db_path = self.tmpdir / "test_noti.db"
        os.environ["BLUEMOON_DB_PATH"] = str(self.db_path)
        os.environ["BLUEMOON_BACKUP_DIR"] = str(self.tmpdir / "backups")
        os.environ["BLUEMOON_SECRET_KEY"] = "test-secret-noti-regression"

        from app.db.database import init_db
        from app.main import app

        init_db(seed_data=True, db_path=self.db_path)
        self.app = app

    def tearDown(self) -> None:
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _login(self, username: str, password: str = "BlueMoon@2026") -> tuple[TestClient, dict]:
        client = TestClient(self.app)
        res = client.post("/api/auth/login", json={"username": username, "password": password})
        self.assertEqual(res.status_code, 200, res.text)
        return client, res.json()["user"]

    def _inbox_titles(self, client: TestClient, scope: str = "inbox") -> set[str]:
        res = client.get(f"/api/notifications?scope={scope}&page=1&page_size=100")
        self.assertEqual(res.status_code, 200, res.text)
        return {item["title"] for item in res.json()["items"]}

    def test_effective_date_boundaries_and_revocation(self) -> None:
        admin_client, _ = self._login("admin_bqt")
        res1_client, _ = self._login("cudan1201")
        treasurer_client, _ = self._login("thuquy")

        today = date.today()
        yesterday = (today - timedelta(days=1)).isoformat()
        tomorrow = (today + timedelta(days=1)).isoformat()
        today_iso = today.isoformat()

        cases = [
            ("PL14-FUTURE", tomorrow, (today + timedelta(days=5)).isoformat(), "PUBLISHED"),
            ("PL14-ACTIVE-BOUNDARY", today_iso, today_iso, "PUBLISHED"),
            ("PL14-EXPIRED", (today - timedelta(days=5)).isoformat(), yesterday, "PUBLISHED"),
            ("PL14-DRAFT", today_iso, tomorrow, "DRAFT"),
        ]
        created_ids: dict[str, int] = {}
        for title, eff_from, eff_to, status in cases:
            r = admin_client.post(
                "/api/notifications",
                json={
                    "title": title,
                    "content": f"Nội dung kiểm thử {title}",
                    "type": "THONG_BAO",
                    "target_group": "ALL",
                    "effective_from": eff_from,
                    "effective_to": eff_to,
                    "status": status,
                },
            )
            self.assertEqual(r.status_code, 201, r.text)
            created_ids[title] = int(r.json()["notification"]["id"])

        # Cư dân và thủ quỹ chỉ thấy thông báo đang trong hạn & PUBLISHED
        for client in (res1_client, treasurer_client):
            titles = self._inbox_titles(client)
            self.assertIn("PL14-ACTIVE-BOUNDARY", titles)
            self.assertNotIn("PL14-FUTURE", titles)
            self.assertNotIn("PL14-EXPIRED", titles)
            self.assertNotIn("PL14-DRAFT", titles)

        # OBS-21: trang chủ cư dân dùng cùng điều kiện hiệu lực với hộp thư.
        dashboard = res1_client.get("/api/reports/dashboard")
        self.assertEqual(dashboard.status_code, 200, dashboard.text)
        recent = {item["title"] for item in dashboard.json()["recent_notifications"]}
        self.assertEqual({title for title in recent if title.startswith("PL14-")}, {"PL14-ACTIVE-BOUNDARY"})

        # BQT trong scope=manage thấy cả 4 bản ghi
        manage_titles = self._inbox_titles(admin_client, scope="manage")
        for title in created_ids:
            self.assertIn(title, manage_titles)

        # Thu hồi thông báo đang hiệu lực -> biến mất khỏi inbox nhưng còn trong manage
        r_rev = admin_client.post(f"/api/notifications/{created_ids['PL14-ACTIVE-BOUNDARY']}/revoke")
        self.assertEqual(r_rev.status_code, 200, r_rev.text)
        self.assertEqual(r_rev.json()["notification"]["status"], "REVOKED")
        self.assertNotIn("PL14-ACTIVE-BOUNDARY", self._inbox_titles(res1_client))
        self.assertIn("PL14-ACTIVE-BOUNDARY", self._inbox_titles(admin_client, scope="manage"))

    def test_audience_scoping_across_two_households_and_three_roles(self) -> None:
        admin_client, _ = self._login("admin_bqt")
        treasurer_client, _ = self._login("thuquy")
        res1_client, res1_user = self._login("cudan1201")
        res2_client, res2_user = self._login("cudan1202")

        h1201_id = int(res1_user["household_id"])
        res2_id = int(res2_user["id"])

        targets = [
            ("PL14-AUD-ALL", "ALL"),
            ("PL14-AUD-TREASURER", "THU_QUY"),
            ("PL14-AUD-RESIDENT", "CU_DAN"),
            ("PL14-AUD-H1201", f"HOUSEHOLD:{h1201_id}"),
            ("PL14-AUD-U1202", f"USER:{res2_id}"),
        ]
        for title, tg in targets:
            r = admin_client.post(
                "/api/notifications",
                json={
                    "title": title,
                    "content": f"Phạm vi {tg}",
                    "type": "THONG_BAO",
                    "target_group": tg,
                    "status": "PUBLISHED",
                },
            )
            self.assertEqual(r.status_code, 201, r.text)

        admin_inbox = self._inbox_titles(admin_client, scope="inbox")
        self.assertIn("PL14-AUD-ALL", admin_inbox)
        self.assertNotIn("PL14-AUD-TREASURER", admin_inbox)
        self.assertNotIn("PL14-AUD-H1201", admin_inbox)

        treasurer_inbox = self._inbox_titles(treasurer_client)
        self.assertIn("PL14-AUD-ALL", treasurer_inbox)
        self.assertIn("PL14-AUD-TREASURER", treasurer_inbox)
        self.assertNotIn("PL14-AUD-RESIDENT", treasurer_inbox)
        self.assertNotIn("PL14-AUD-H1201", treasurer_inbox)
        self.assertNotIn("PL14-AUD-U1202", treasurer_inbox)

        res1_inbox = self._inbox_titles(res1_client)
        self.assertIn("PL14-AUD-ALL", res1_inbox)
        self.assertIn("PL14-AUD-RESIDENT", res1_inbox)
        self.assertIn("PL14-AUD-H1201", res1_inbox)
        self.assertNotIn("PL14-AUD-TREASURER", res1_inbox)
        self.assertNotIn("PL14-AUD-U1202", res1_inbox)

        res2_inbox = self._inbox_titles(res2_client)
        self.assertIn("PL14-AUD-ALL", res2_inbox)
        self.assertIn("PL14-AUD-RESIDENT", res2_inbox)
        self.assertIn("PL14-AUD-U1202", res2_inbox)
        self.assertNotIn("PL14-AUD-H1201", res2_inbox)
        self.assertNotIn("PL14-AUD-TREASURER", res2_inbox)

        # Thủ quỹ và cư dân không có quyền tạo thông báo hoặc mở scope=manage
        self.assertEqual(
            treasurer_client.post(
                "/api/notifications",
                json={"title": "Unauth", "content": "No", "target_group": "ALL"},
            ).status_code,
            403,
        )
        self.assertNotIn("PL14-AUD-H1201", self._inbox_titles(res2_client, scope="manage"))

    def test_mysql_query_omits_empty_string_date_comparison(self) -> None:
        from app.db.database import MySQLConnectionAdapter
        from app.services import notification_service

        fake_mysql = MagicMock(spec=MySQLConnectionAdapter)
        fake_ctx = MagicMock()
        fake_ctx.__enter__.return_value = fake_mysql
        fake_ctx.__exit__.return_value = False

        with (
            patch("app.services.notification_service.db_session", return_value=fake_ctx),
            patch(
                "app.services.notification_service.notification_dao.list_notifications_paginated",
                return_value=(0, []),
            ) as mock_list,
        ):
            notification_service.list_notifications(
                {"id": 3, "role": "CU_DAN", "status": "ACTIVE", "household_id": 1},
                scope="inbox",
            )
            mock_list.assert_called_once()
            where_sql = mock_list.call_args.args[1]
            self.assertIn("n.effective_from IS NULL OR n.effective_from <= ?", where_sql)
            self.assertIn("n.effective_to IS NULL OR n.effective_to >= ?", where_sql)
            self.assertNotIn("= ''", where_sql)


if __name__ == "__main__":
    unittest.main()
