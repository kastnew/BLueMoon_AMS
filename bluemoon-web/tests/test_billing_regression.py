"""Hồi quy PL-10 và TC-11 cho lịch sử đơn giá khoản thu."""

from __future__ import annotations

import os
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from datetime import date
from pathlib import Path
from unittest.mock import patch

from starlette.testclient import TestClient

from app.core.security import ConflictError
from app.db.database import db_session, init_db
from app.main import app
from app.services import billing_service


class ScheduleDate(date):
    @classmethod
    def today(cls) -> date:
        return cls(2026, 12, 10)


class FeePriceHistoryTest(unittest.TestCase):
    def setUp(self) -> None:
        self.contexts = ExitStack()
        self.addCleanup(self.contexts.close)
        self.workdir = Path(self.contexts.enter_context(tempfile.TemporaryDirectory()))
        self.contexts.enter_context(patch.dict(os.environ, {
            "BLUEMOON_DB_BACKEND": "sqlite",
            "BLUEMOON_DB_PATH": str(self.workdir / "billing.db"),
            "BLUEMOON_BACKUP_DIR": str(self.workdir / "backups"),
            "BLUEMOON_SECRET_KEY": "test-fee-price-history",
            "BLUEMOON_DISABLE_SCHEDULER": "1",
        }))
        self.contexts.enter_context(patch.object(billing_service, "date", ScheduleDate))

    def _login(self, username: str = "admin_bqt") -> tuple[TestClient, dict]:
        client = TestClient(app)
        self.addCleanup(client.close)
        response = client.post("/api/auth/login", json={"username": username, "password": "BlueMoon@2026"})
        self.assertEqual(response.status_code, 200, response.text)
        return client, response.json()["user"]

    def _management_fee(self, client: TestClient) -> dict:
        response = client.get("/api/fee-categories")
        self.assertEqual(response.status_code, 200, response.text)
        return next(item for item in response.json()["items"] if item["name"] == "Phí quản lý chung cư")

    def _assert_price_history_and_snapshot(self) -> None:
        client, _ = self._login()
        fee = self._management_fee(client)
        fee_id = fee["id"]
        fee_url = f"/api/fee-categories/{fee_id}"
        history_url = f"{fee_url}/prices"
        response = client.get(history_url)
        self.assertEqual(response.json()["items"], [{
            "fee_category_id": fee_id, "unit_price": "7000.00", "start_date": "2026-01-01", "end_date": None,
        }])

        response = client.post("/api/billing/issue", json={"billing_month": "2026-12", "fee_category_id": fee_id})
        self.assertEqual(response.status_code, 201, response.text)
        invoices_url = "/api/invoices?billing_month=2026-12&keyword=H1201"
        before = client.get(invoices_url).json()["items"]
        self.assertEqual(len(before), 1)
        self.assertEqual(
            (before[0]["area"], before[0]["unit_price"], before[0]["amount"]),
            ("85.50", "7000.00", "598500.00"),
        )

        response = client.put(fee_url, json={"unit_price": "8000"})
        self.assertEqual(response.status_code, 409, response.text)
        response = client.post(history_url, json={"unit_price": "8000", "start_date": "2026-12-09"})
        self.assertEqual(response.status_code, 400, response.text)

        # Từ 01/12 sẽ đổi giá kỳ đã phát hành dù ngày áp dụng vẫn ở tương lai.
        with patch.object(billing_service, "date") as test_date:
            test_date.today.return_value = date(2026, 11, 30)
            response = client.post(history_url, json={"unit_price": "8000", "start_date": "2026-12-01"})
        self.assertEqual(response.status_code, 409, response.text)

        # 16/12 là mốc giá, hóa đơn tháng 12 vẫn dùng giá đã chốt ở đầu tháng.
        response = client.post(history_url, json={"unit_price": "8000", "start_date": "2026-12-16"})
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(response.json()["price"], {
            "fee_category_id": fee_id, "unit_price": "8000.00", "start_date": "2026-12-16", "end_date": None,
        })
        response = client.post(history_url, json={"unit_price": "8100", "start_date": "2026-12-16"})
        self.assertEqual(response.status_code, 409, response.text)
        response = client.post(history_url, json={"unit_price": "8100", "start_date": "2026-12-15"})
        self.assertEqual(response.status_code, 409, response.text)
        response = client.put(fee_url, json={"end_date": "2027-02-28"})
        self.assertEqual(response.status_code, 200, response.text)

        # Khởi tạo lại giữ hai mức giá và các ngày hiệu lực.
        init_db()
        response = client.get(history_url)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["items"], [
            {"fee_category_id": fee_id, "unit_price": "7000.00", "start_date": "2026-01-01", "end_date": "2026-12-15"},
            {"fee_category_id": fee_id, "unit_price": "8000.00", "start_date": "2026-12-16", "end_date": "2027-02-28"},
        ])
        self.assertEqual(client.get(invoices_url).json()["items"], before)
        response = client.post(history_url, json={"unit_price": "8500", "start_date": "2027-03-01"})
        self.assertEqual(response.status_code, 400, response.text)

    def test_sqlite_price_history_and_invoice_snapshot(self) -> None:
        init_db()
        self._assert_price_history_and_snapshot()

    def test_create_categories_and_reject_invalid_price_history_requests(self) -> None:
        init_db()
        client, _ = self._login()
        url = "/api/fee-categories"
        fee = {
            "name": "Phí kiểm thử", "type": "BAT_BUOC_DIEN_TICH", "unit_price": "7000", "start_date": "2027-01-01",
        }
        for invalid in ({"unit_price": "-1"}, {"unit_price": "NaN"}, {"end_date": "2026-12-31"}):
            with self.subTest(invalid=invalid):
                response = client.post(url, json={**fee, **invalid})
                self.assertEqual(response.status_code, 400, response.text)

        response = client.post(url, json=fee)
        self.assertEqual(response.status_code, 201, response.text)
        fee_id = response.json()["fee_category"]["id"]
        history_url = f"{url}/{fee_id}/prices"
        response = client.put(f"{url}/{fee_id}", json={"unit_price": "7100", "start_date": "2027-01-02"})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(client.get(history_url).json()["items"], [{
            "fee_category_id": fee_id, "unit_price": "7100.00", "start_date": "2027-01-02", "end_date": None,
        }])
        response = client.post(history_url, json={"unit_price": "-1", "start_date": "2027-02-01"})
        self.assertEqual(response.status_code, 400, response.text)
        treasurer, _ = self._login("thuquy")
        self.assertEqual(treasurer.get(history_url).status_code, 200)
        response = treasurer.post(history_url, json={"unit_price": "8000", "start_date": "2027-02-01"})
        self.assertEqual(response.status_code, 403, response.text)

        response = client.post(url, json={**fee, "name": "Quỹ kiểm thử", "type": "TU_NGUYEN"})
        self.assertEqual(response.status_code, 201, response.text)
        fund = response.json()["fee_category"]
        self.assertEqual(fund["unit_price"], "0.00")
        fund_history_url = f"{url}/{fund['id']}/prices"
        self.assertEqual(client.get(fund_history_url).json()["items"], [])
        response = client.post(fund_history_url, json={"unit_price": "8000", "start_date": "2027-02-01"})
        self.assertEqual(response.status_code, 400, response.text)

    def _assert_backfill(self) -> None:
        with db_session() as conn:
            original = dict(conn.execute("SELECT * FROM invoices ORDER BY id LIMIT 1").fetchone())
            conn.execute("DROP TABLE fee_category_prices")
        for _ in range(2):
            init_db(seed_data=False)
        with db_session() as conn:
            self.assertEqual(dict(conn.execute("SELECT * FROM invoices ORDER BY id LIMIT 1").fetchone()), original)
            rows = conn.execute("SELECT unit_price, start_date, end_date FROM fee_category_prices ORDER BY unit_price").fetchall()
            self.assertEqual([tuple(row) for row in rows], [
                ("6000.00", "2026-01-01", None), ("7000.00", "2026-01-01", None),
            ])

    def test_sqlite_backfill_is_idempotent(self) -> None:
        init_db()
        self._assert_backfill()

    def test_restore_sqlite_backup_created_before_price_history(self) -> None:
        init_db()
        backup_file = self.workdir / "backups" / "bluemoon_init_20261101.db"
        with sqlite3.connect(backup_file) as conn:
            conn.execute("DROP TABLE fee_category_prices")
        with db_session() as conn:
            backup_id = conn.execute("SELECT id FROM backups WHERE file_name = ?", (backup_file.name,)).fetchone()[0]
        client, _ = self._login()
        response = client.post(f"/api/backups/{backup_id}/restore")
        self.assertEqual(response.status_code, 200, response.text)
        url = f"/api/fee-categories/{self._management_fee(client)['id']}/prices"
        response = client.get(url)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["items"][0]["unit_price"], "7000.00")

    def _assert_atomic_scheduling(self) -> None:
        client, admin = self._login()
        fee_id = self._management_fee(client)["id"]
        url = f"/api/fee-categories/{fee_id}/prices"
        payload = {"unit_price": "8000", "start_date": "2027-01-01"}
        before = client.get(url).json()["items"]
        with patch.object(billing_service.billing_dao, "insert_fee_price", side_effect=RuntimeError("Lỗi ghi giá")):
            with self.assertRaisesRegex(RuntimeError, "Lỗi ghi giá"):
                billing_service.schedule_fee_price(admin, fee_id, payload)
        self.assertEqual(client.get(url).json()["items"], before)

        # Hai yêu cầu cùng ngày hiệu lực tạo đúng một mốc giá.
        with ThreadPoolExecutor(max_workers=2) as pool:
            requests = [pool.submit(billing_service.schedule_fee_price, admin, fee_id, payload) for _ in range(2)]
        self.assertEqual(sum(request.exception() is None for request in requests), 1)
        self.assertEqual(sum(isinstance(request.exception(), ConflictError) for request in requests), 1)
        prices = client.get(url).json()["items"]
        self.assertEqual(len(prices), len(before) + 1)
        self.assertEqual((prices[-2]["end_date"], prices[-1]["start_date"]), ("2026-12-31", "2027-01-01"))

    def test_sqlite_scheduling_is_atomic(self) -> None:
        init_db()
        self._assert_atomic_scheduling()

    def test_mysql_backfill_and_price_history(self) -> None:
        database = os.environ.get("BLUEMOON_TEST_BILLING_MYSQL_DATABASE")
        if not database:
            self.skipTest("Cần schema MySQL thử trống cho PL-10.")
        self.assertTrue(database.startswith("bluemoon_test_"), "Chỉ dùng schema thử bluemoon_test_*.")
        self.contexts.enter_context(patch.dict(os.environ, {
            "BLUEMOON_DB_BACKEND": "mysql", "BLUEMOON_MYSQL_DATABASE": database,
        }))
        with db_session() as conn:
            count = conn.execute(
                "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = DATABASE()",
            ).fetchone()[0]
            self.assertEqual(count, 0, "MySQL PL-10 cần schema thử trống.")
        init_db()
        self._assert_backfill()
        self._assert_price_history_and_snapshot()
        self._assert_atomic_scheduling()
