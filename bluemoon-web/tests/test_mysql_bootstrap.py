"""PL-02/03: kiểm tra khởi tạo và hợp đồng API trên SQLite và MySQL 8.x."""

from __future__ import annotations

import asyncio
import json
import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from starlette.testclient import TestClient

from app.api.helpers import handle_errors
from app.core.config import get_mysql_config
from app.db.database import db_session, init_db, transaction
from app.main import app


class DatabaseCompatibilityTest(unittest.TestCase):
    def setUp(self) -> None:
        self.contexts = ExitStack()
        self.addCleanup(self.contexts.close)
        workdir = self.contexts.enter_context(tempfile.TemporaryDirectory())
        self.backup_dir = Path(workdir) / "backups"
        self.contexts.enter_context(patch.dict(os.environ, {
            "BLUEMOON_DB_PATH": str(Path(workdir) / "bluemoon.db"),
            "BLUEMOON_BACKUP_DIR": str(self.backup_dir),
            "BLUEMOON_SECRET_KEY": "test-db-compatibility",
            "BLUEMOON_DISABLE_SCHEDULER": "1",
        }))

    def _counts(self) -> tuple[int, ...]:
        with db_session() as conn:
            return (
                conn.execute("SELECT COUNT(*) FROM users").fetchone()[0],
                conn.execute("SELECT COUNT(*) FROM apartments").fetchone()[0],
                conn.execute("SELECT COUNT(*) FROM invoices").fetchone()[0],
                conn.execute("SELECT COUNT(*) FROM backups").fetchone()[0],
            )

    def _assert_api_contract(self) -> None:
        with TestClient(app) as client:
            login = client.post("/api/auth/login", json={"username": "admin_bqt", "password": "BlueMoon@2026"})
            self.assertEqual(login.status_code, 200, login.text)

            response = client.get("/api/households", params={"keyword": "H1201", "page_size": 1})
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()["total"], 1)
            household = response.json()["items"][0]
            self.assertEqual(household["area"], "85.50")
            response = client.get(f"/api/households/{household['id']}")
            self.assertEqual(response.status_code, 200, response.text)
            members = response.json()["household"]["members"]
            self.assertRegex(members[0]["date_of_birth"], r"^\d{4}-\d{2}-\d{2}$")

            response = client.get("/api/invoices", params={"keyword": "H1201", "status": "OUTSTANDING"})
            self.assertEqual(response.status_code, 200, response.text)
            self.assertGreater(response.json()["total"], 0)
            invoice = response.json()["items"][0]
            self.assertRegex(invoice["amount"], r"^\d+\.\d{2}$")
            self.assertRegex(invoice["due_date"], r"^\d{4}-\d{2}-\d{2}$")

            response = client.get("/api/reports/dashboard")
            self.assertEqual(response.status_code, 200, response.text)
            dashboard = response.json()
            self.assertEqual(dashboard["kpis"]["apartments_total"], 18)
            self.assertEqual(dashboard["kpis"]["households_active"], 15)
            self.assertRegex(dashboard["recent_payments"][0]["paid_at"], r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")

        @handle_errors
        async def insert_duplicate_apartment(_request):
            with transaction() as conn:
                conn.execute(
                    "INSERT INTO apartments (apartment_number, floor, area) VALUES (?, ?, ?)",
                    ("PL02-TEMP", 1, "35.50"),
                )
                conn.execute(
                    "INSERT INTO apartments (apartment_number, floor, area) VALUES (?, ?, ?)",
                    ("0501", 5, "68.50"),
                )

        response = asyncio.run(insert_duplicate_apartment(None))
        self.assertEqual(response.status_code, 409)
        self.assertEqual(json.loads(response.body)["code"], "CONFLICT")
        self.assertEqual(self._counts()[1], 18)

    def test_sqlite_bootstrap_and_api_contract(self) -> None:
        self.contexts.enter_context(patch.dict(os.environ, {"BLUEMOON_DB_BACKEND": "sqlite"}))
        init_db()
        counts = self._counts()
        self.assertEqual(counts[:2], (5, 18))
        self.assertGreater(counts[2], 0)
        self.assertEqual(counts[3], 1)
        init_db()
        self.assertEqual(self._counts(), counts)
        self._assert_api_contract()

    def test_mysql_bootstrap_and_api_contract(self) -> None:
        database = os.environ.get("BLUEMOON_TEST_MYSQL_DATABASE")
        if not database:
            self.skipTest("Cần đặt BLUEMOON_TEST_MYSQL_DATABASE trỏ đến schema thử trống.")
        self.assertTrue(database.startswith("bluemoon_test_"), "Chỉ dùng schema thử bluemoon_test_*.")
        self.contexts.enter_context(patch.dict(os.environ, {
            "BLUEMOON_DB_BACKEND": "mysql",
            "BLUEMOON_MYSQL_DATABASE": database,
        }))
        with db_session() as conn:
            version = conn.execute("SELECT VERSION()").fetchone()[0]
            self.assertRegex(version, r"^8\.")
            if get_mysql_config()["ssl_enabled"]:
                self.assertTrue(conn.execute("SHOW SESSION STATUS LIKE 'Ssl_cipher'").fetchone()[1])
            existing = conn.execute(
                "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = DATABASE()"
            ).fetchone()[0]
            self.assertEqual(existing, 0, "MySQL test cần schema trống.")

        def abort_seed(conn):
            conn.execute("INSERT INTO apartments (apartment_number, floor, area) VALUES ('FAIL', 1, 35.50)")
            raise RuntimeError("seed interrupted")

        with patch("app.db.seed.seed_database", side_effect=abort_seed):
            with self.assertRaisesRegex(RuntimeError, "seed interrupted"):
                init_db()
        self.assertEqual(self._counts(), (0, 0, 0, 0))

        with ThreadPoolExecutor(max_workers=2) as executor:
            first = executor.submit(init_db)
            second = executor.submit(init_db)
            first.result()
            second.result()

        counts = self._counts()
        self.assertEqual(counts[:2], (5, 18))
        self.assertGreater(counts[2], 0)
        self.assertEqual(counts[3], 0)
        init_db()
        self.assertEqual(self._counts(), counts)
        self.assertFalse(list(self.backup_dir.glob("*.db")))
        self._assert_api_contract()
