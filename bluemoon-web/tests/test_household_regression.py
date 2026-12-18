"""PL-09: kiểm tra BR-02 và giữ lịch sử trên SQLite và MySQL."""

from __future__ import annotations

import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

from starlette.testclient import TestClient

from app.db.database import db_session
from app.main import app


class HouseholdIntegrityTest(unittest.TestCase):
    def _login(self, client: TestClient, username: str = "admin_bqt") -> None:
        response = client.post("/api/auth/login", json={"username": username, "password": "BlueMoon@2026"})
        self.assertEqual(response.status_code, 200, response.text)

    def _get_household(self, client: TestClient, code: str) -> dict:
        response = client.get("/api/households", params={"keyword": code})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["total"], 1)
        hh_id = response.json()["items"][0]["id"]
        response = client.get(f"/api/households/{hh_id}")
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["household"]

    def _add_apartment(self, client: TestClient, number: str) -> int:
        response = client.post("/api/apartments", json={"apartment_number": number, "floor": 1, "area": "35.25"})
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()["apartment"]["id"]

    def _add_household(self, client: TestClient, apartment: int, code: str, status: str = "ACTIVE") -> int:
        response = client.post("/api/households", json={
            "apartment_id": apartment, "household_code": code, "status": status,
        })
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()["household"]["id"]

    def _race_for_apartment(self, client: TestClient) -> None:
        apt_id = self._add_apartment(client, "PL09-RACE")
        old_hh = self._add_household(client, apt_id, "PL09-OLD", "INACTIVE")
        start = Barrier(2, timeout=10)

        def create_or_reactivate(reactivate: bool) -> int:
            with TestClient(app) as separate_client:
                self._login(separate_client)
                start.wait()
                if reactivate:
                    response = separate_client.put(f"/api/households/{old_hh}", json={"status": "ACTIVE"})
                else:
                    response = separate_client.post("/api/households", json={
                        "apartment_id": apt_id, "household_code": "PL09-NEW",
                    })
                if response.status_code == 409:
                    self.assertEqual(response.json()["field"], "apartment_id", response.text)
                return response.status_code

        with ThreadPoolExecutor(max_workers=2) as executor:
            first = executor.submit(create_or_reactivate, False)
            second = executor.submit(create_or_reactivate, True)
            statuses = (first.result(timeout=25), second.result(timeout=25))
        self.assertIn(statuses, ((201, 409), (409, 200)))
        with db_session() as conn:
            rows = conn.execute(
                "SELECT id FROM households WHERE apartment_id = ? AND status = 'ACTIVE'", (apt_id,),
            ).fetchall()
            self.assertEqual(len(rows), 1)
            self.assertNotEqual(rows[0]["id"], None)
            self.assertEqual(conn.execute("SELECT status FROM apartments WHERE id = ?", (apt_id,)).fetchone()[0], "OCCUPIED")

    def _check_import(self, client: TestClient) -> None:
        self._add_apartment(client, "PL09-IMPORT")
        data = {
            "data_type": "HOUSEHOLD",
            "csv_text": "household_code,apartment_number,phone,status\n"
                        "PL09-IM1,PL09-IMPORT,,ACTIVE\n"
                        "PL09-IM2,PL09-IMPORT,,ACTIVE\n"
                        "PL09-IM3,PL09-IMPORT,,MOVED_OUT\n",
        }
        for route in ("preview", "confirm"):
            response = client.post(f"/api/import/{route}", json=data)
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()["valid_count"], 2)
            self.assertEqual([error["line"] for error in response.json()["errors"]], [3])
        self.assertEqual(self._get_household(client, "PL09-IM1")["status"], "ACTIVE")
        self.assertEqual(self._get_household(client, "PL09-IM3")["status"], "MOVED_OUT")

    def _check_apartment_and_history(self, client: TestClient) -> None:
        household = self._get_household(client, "H1201")
        other = self._get_household(client, "H1202")
        hh_id, apt_id = household["id"], household["apartment_id"]
        invoice_query = {"household_id": hh_id, "billing_month": "2026-11"}
        before = client.get("/api/invoices", params=invoice_query).json()["items"]
        self.assertTrue(before)

        response = client.post("/api/apartments", json={"apartment_number": "1201", "floor": 12, "area": "95"})
        self.assertEqual(response.status_code, 409, response.text)
        self.assertEqual(response.json()["field"], "apartment_number")
        for payload, field in (({"area": "0"}, "area"), ({"area": "-1"}, "area"),
                               ({"area": "NaN"}, "area"), ({"floor": 12.5}, "floor")):
            response = client.put(f"/api/apartments/{apt_id}", json=payload)
            self.assertEqual(response.status_code, 400, response.text)
            self.assertEqual(response.json()["field"], field)

        response = client.put(f"/api/apartments/{apt_id}", json={"area": "91.25"})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["apartment"]["area"], "91.25")
        self.assertEqual(client.put(f"/api/apartments/{apt_id}", json={"status": "INACTIVE"}).status_code, 409)
        self.assertEqual(client.delete(f"/api/apartments/{apt_id}").status_code, 409)

        response = client.put(f"/api/households/{hh_id}", json={"head_resident_id": other["head_resident_id"]})
        self.assertEqual(response.status_code, 400, response.text)
        self.assertEqual(response.json()["field"], "head_resident_id")
        response = client.put(f"/api/residents/{household['head_resident_id']}", json={"household_id": other["id"]})
        self.assertEqual(response.status_code, 409, response.text)
        self.assertEqual(self._get_household(client, "H1201")["head_resident_id"], household["head_resident_id"])

        after = client.get("/api/invoices", params=invoice_query).json()["items"]
        self.assertEqual(after, before)
        response = client.delete(f"/api/households/{hh_id}")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["action"], "INACTIVE")
        replacement = self._add_household(client, apt_id, "PL09-REPLACEMENT")
        response = client.put(f"/api/households/{hh_id}", json={"status": "ACTIVE"})
        self.assertEqual(response.status_code, 409, response.text)
        self.assertEqual(client.delete(f"/api/households/{hh_id}").json()["action"], "INACTIVE")
        self.assertEqual(self._get_household(client, "PL09-REPLACEMENT")["apartment_status"], "OCCUPIED")
        self.assertEqual(client.delete(f"/api/households/{replacement}").json()["action"], "DELETED")
        self.assertEqual(client.delete(f"/api/apartments/{apt_id}").json()["action"], "INACTIVE")
        response = client.put(f"/api/households/{hh_id}", json={"status": "ACTIVE"})
        self.assertEqual(response.status_code, 409, response.text)
        self.assertEqual(self._get_household(client, "H1201")["apartment_status"], "INACTIVE")
        self.assertEqual(client.get("/api/invoices", params=invoice_query).json()["items"], before)

    def _run_rules(self, backend: str, database: str = "") -> None:
        with tempfile.TemporaryDirectory() as workdir, patch.dict(os.environ, {
            "BLUEMOON_DB_BACKEND": backend,
            "BLUEMOON_MYSQL_DATABASE": database,
            "BLUEMOON_DB_PATH": str(Path(workdir) / "household-test.db"),
            "BLUEMOON_BACKUP_DIR": str(Path(workdir) / "backups"),
            "BLUEMOON_SECRET_KEY": "test-household-integrity",
            "BLUEMOON_DISABLE_SCHEDULER": "1",
        }):
            if backend == "mysql":
                with db_session() as conn:
                    existing = conn.execute(
                        "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = DATABASE()",
                    ).fetchone()[0]
                    self.assertEqual(existing, 0, "MySQL test cần schema trống.")
            with TestClient(app) as client:
                self._login(client)
                self._check_apartment_and_history(client)
                self._check_import(client)
                self._race_for_apartment(client)

    def test_household_integrity_sqlite(self) -> None:
        self._run_rules("sqlite")

    def test_household_integrity_mysql(self) -> None:
        database = os.environ.get("BLUEMOON_TEST_HOUSEHOLD_MYSQL_DATABASE")
        if not database:
            self.skipTest("Cần đặt BLUEMOON_TEST_HOUSEHOLD_MYSQL_DATABASE trỏ đến schema thử trống.")
        self.assertTrue(database.startswith("bluemoon_test_"), "Chỉ dùng schema thử bluemoon_test_*.")
        self._run_rules("mysql", database)
