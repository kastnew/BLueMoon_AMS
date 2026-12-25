"""Hồi quy lịch sử giá, lập kỳ và ghi thu (TC-11–14, TC-16–18)."""

from __future__ import annotations

import os
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, closing, contextmanager
from datetime import date, timedelta
from pathlib import Path
from threading import Barrier, Event
from unittest.mock import patch

from starlette.testclient import TestClient

from app.core.security import ConflictError
from app.db.database import MySQLConnectionAdapter, db_session, init_db
from app.main import app
from app.services import billing_service


class ScheduleDate(date):
    @classmethod
    def today(cls) -> date:
        return cls(2026, 12, 10)


class BillingTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.contexts = ExitStack()
        self.addCleanup(self.contexts.close)
        self.workdir = Path(self.contexts.enter_context(tempfile.TemporaryDirectory()))
        self.contexts.enter_context(patch.dict(os.environ, {
            "BLUEMOON_DB_BACKEND": "sqlite",
            "BLUEMOON_DB_PATH": str(self.workdir / "billing.db"),
            "BLUEMOON_BACKUP_DIR": str(self.workdir / "backups"),
            "BLUEMOON_SECRET_KEY": "test-billing-regression",
            "BLUEMOON_DISABLE_SCHEDULER": "1",
        }))

    def _login(self, username: str = "admin_bqt") -> tuple[TestClient, dict]:
        client = TestClient(app)
        self.addCleanup(client.close)
        response = client.post("/api/auth/login", json={"username": username, "password": "BlueMoon@2026"})
        self.assertEqual(response.status_code, 200, response.text)
        return client, response.json()["user"]

    def _use_mysql_test_schema(self, env_name: str) -> None:
        database = os.environ.get(env_name)
        if not database:
            self.skipTest(f"Cần đặt {env_name} trỏ đến schema MySQL thử trống.")
        self.assertTrue(database.startswith("bluemoon_test_"), "Chỉ dùng schema thử bluemoon_test_*.")
        self.contexts.enter_context(patch.dict(os.environ, {
            "BLUEMOON_DB_BACKEND": "mysql", "BLUEMOON_MYSQL_DATABASE": database,
        }))
        with db_session() as conn:
            count = conn.execute(
                "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = DATABASE()",
            ).fetchone()[0]
            self.assertEqual(count, 0, "Ca MySQL cần schema thử trống.")


class FeePriceHistoryTest(BillingTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.contexts.enter_context(patch.object(billing_service, "date", ScheduleDate))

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
        with closing(sqlite3.connect(backup_file)) as conn, conn:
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
        self._use_mysql_test_schema("BLUEMOON_TEST_BILLING_MYSQL_DATABASE")
        init_db()
        self._assert_backfill()
        self._assert_price_history_and_snapshot()
        self._assert_atomic_scheduling()


class BillingPeriodTest(BillingTestCase):
    def _assert_billable_periods(self) -> None:
        admin, _ = self._login()

        def create_fee(name, start, end=None, fee_type="BAT_BUOC_DIEN_TICH"):
            result = admin.post("/api/fee-categories", json={
                "name": name, "type": fee_type, "unit_price": "7000.00", "start_date": start, "end_date": end,
            })
            self.assertEqual(result.status_code, 201, result.text)
            return result.json()["fee_category"]["id"]

        expired = create_fee("Phí hiệu lực tháng 11", "2026-11-01", "2026-11-30")
        management = create_fee("Phí quản lý thử theo kỳ", "2026-12-01")
        future = create_fee("Phí bắt đầu giữa tháng 1", "2027-01-10", "2027-01-20")
        inactive = create_fee("Phí đã ngừng", "2026-11-01")
        voluntary = create_fee("Quỹ thử theo kỳ", "2026-11-01", fee_type="TU_NGUYEN")
        self.assertEqual(admin.delete(f"/api/fee-categories/{inactive}").status_code, 200)
        fixtures = {expired, management, future, inactive, voluntary}

        with patch.object(billing_service, "date", ScheduleDate):
            response = admin.post(f"/api/fee-categories/{management}/prices", json={
                "unit_price": "8000.00", "start_date": "2026-12-16",
            })
        self.assertEqual(response.status_code, 201, response.text)

        def month_request(endpoint, month, fee="ALL"):
            return admin.post(f"/api/billing/{endpoint}", json={"billing_month": month, "fee_category_id": fee})

        # TC-12: lọc danh mục theo kỳ, gồm khoản bắt đầu giữa tháng.
        for month, expected in (
            ("2026-11", {expired}),
            ("2026-12", {management}),
            ("2027-01", {management, future}),
        ):
            response = month_request("preview", month)
            self.assertEqual(response.status_code, 200, response.text)
            fees = {item["fee_category_id"] for item in response.json()["items"]}
            self.assertEqual(fees & fixtures, expected)

        for invalid in (expired, future, inactive, voluntary):
            response = month_request("issue", "2026-12", invalid)
            self.assertEqual(response.status_code, 400, response.text)
            self.assertEqual(response.json()["field"], "fee_category_id")
        response = admin.get("/api/invoices?billing_month=2026-12&keyword=H1201")
        self.assertEqual(response.json()["items"], [])

        def quote(month):
            response = month_request("preview", month, management)
            self.assertEqual(response.status_code, 200, response.text)
            return next(item for item in response.json()["items"] if item["household_code"] == "H1201")

        december = quote("2026-12")
        self.assertEqual((december["unit_price"], december["amount"]), ("7000.00", "598500.00"))
        self.assertEqual(month_request("issue", "2026-12", management).status_code, 201)
        self.assertEqual(month_request("issue", "2026-12", management).status_code, 409)

        resident, _ = self._login("cudan1201")
        december_invoice = resident.get("/api/invoices?billing_month=2026-12").json()["items"][0]
        payment = admin.post("/api/payments/record", json={
            "household_id": december_invoice["household_id"], "invoice_id": december_invoice["id"],
            "fee_category_id": management, "amount": "200000.00", "method": "CASH",
        })
        self.assertEqual(payment.status_code, 201, payment.text)

        january = quote("2027-01")
        self.assertEqual(
            (january["unit_price"], january["amount"], january["previous_debt"], january["total_payable"]),
            ("8000.00", "684000.00", "398500.00", "1082500.00"),
        )
        self.assertEqual(month_request("issue", "2027-01", management).status_code, 201)

        # TC-13/14: snapshot hai kỳ, nợ tham chiếu và biên lai của hộ.
        response = resident.get("/api/invoices", params={
            "from_month": "2026-12", "to_month": "2027-01", "fee_category_id": management,
        })
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(len(response.json()["items"]), 2)
        by_month = {item["billing_month"]: item for item in response.json()["items"]}
        self.assertEqual(by_month["2026-12"]["id"], december_invoice["id"])
        for month, expected in (
            ("2026-12", ("85.50", "7000.00", "598500.00", "398500.00")),
            ("2027-01", ("85.50", "8000.00", "684000.00", "684000.00")),
        ):
            item = by_month[month]
            self.assertEqual(tuple(item[key] for key in ("area", "unit_price", "amount", "remaining_amount")), expected)
        self.assertEqual(by_month["2027-01"]["previous_debt"], "398500.00")
        paid = payment.json()["payment"]
        response = resident.get(f"/api/payments/{paid['id']}/receipt")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["payment"]["receipt_code"], paid["receipt_code"])

    def test_sqlite_billable_periods(self) -> None:
        init_db()
        self._assert_billable_periods()

    def test_mysql_billable_periods(self) -> None:
        self._use_mysql_test_schema("BLUEMOON_TEST_BILLING_PERIOD_MYSQL_DATABASE")
        init_db()
        self._assert_billable_periods()


class CounterCollectionTest(BillingTestCase):
    def _collection_state(self, invoice_id: int) -> tuple:
        with db_session() as conn:
            invoice = conn.execute(
                "SELECT paid_amount, status FROM invoices WHERE id = ?", (invoice_id,),
            ).fetchone()
            payments = conn.execute("SELECT COUNT(*) FROM payments").fetchone()[0]
            audit_entries = conn.execute("SELECT COUNT(*) FROM audit_logs WHERE action = 'PAYMENT_RECORD'").fetchone()[0]
            notifications = conn.execute(
                "SELECT COUNT(*) FROM notifications WHERE type = 'XAC_NHAN_THANH_TOAN'",
            ).fetchone()[0]
        return tuple(invoice), payments, audit_entries, notifications

    def _assert_fund_period(self, admin: TestClient, treasurer: TestClient, household_id: int, invoice_id: int) -> None:
        """OBS-20: quỹ chỉ nhận tiền trong đợt vận động, tính cả ngày đầu và ngày cuối."""
        resident, _ = self._login("cudan1201")
        today = date.today()
        yesterday, tomorrow = (str(today + timedelta(days=step)) for step in (-1, 1))
        periods = {
            "Quỹ đã kết thúc hôm qua": ("2026-01-01", yesterday, False),
            "Quỹ bắt đầu ngày mai": (tomorrow, None, False),
            "Quỹ chỉ mở hôm nay": (str(today), str(today), True),
            "Quỹ không thời hạn": ("2026-01-01", None, True),
        }
        for index, (name, (start, end, is_open)) in enumerate(periods.items()):
            with self.subTest(fund=name):
                created = admin.post("/api/fee-categories", json={
                    "name": name, "type": "TU_NGUYEN", "start_date": start, "end_date": end,
                })
                self.assertEqual(created.status_code, 201, created.text)
                listed = {fee["name"]: fee for fee in resident.get("/api/fee-categories?type=TU_NGUYEN").json()["items"]}
                before = self._collection_state(invoice_id)
                donation = {"fee_category_id": listed[name]["id"], "amount": "50000"}
                cash = treasurer.post("/api/payments/record", json={
                    **donation, "household_id": household_id, "method": "CASH",
                })
                transfer = resident.post("/api/payments/transfer", json={**donation, "reference_code": f"OBS20-{index}"})
                for response in (cash, transfer):
                    self.assertEqual(response.status_code, 201 if is_open else 400, response.text)
                    if not is_open:
                        self.assertEqual(response.json()["field"], "fee_category_id")
                if not is_open:
                    self.assertEqual(self._collection_state(invoice_id), before)
                self.assertEqual(listed[name]["is_open"], is_open)

        # OBS-24: số không hữu hạn bị từ chối như dữ liệu sai, không gây lỗi máy chủ.
        for amount in ("NaN", "-NaN", "Infinity"):
            with self.subTest(amount=amount):
                response = resident.post("/api/payments/transfer", json={
                    "invoice_id": invoice_id, "amount": amount, "reference_code": "OBS24",
                })
                self.assertEqual(response.status_code, 400, response.text)
                self.assertEqual(response.json()["field"], "amount")

    def _assert_counter_collection(self) -> None:
        admin, _ = self._login()
        treasurer, _ = self._login("thuquy")
        fees = admin.get("/api/fee-categories", params={"status": "ACTIVE"}).json()["items"]
        management = next(fee for fee in fees if fee["name"] == "Phí quản lý chung cư")
        service = next(fee for fee in fees if fee["name"] == "Phí dịch vụ chung cư")
        fund = next(fee for fee in fees if fee["type"] == "TU_NGUYEN")
        other_household = admin.get("/api/households", params={"keyword": "H1202"}).json()["items"][0]
        month = "2026-12"
        response = admin.post("/api/billing/issue", json={"billing_month": month, "fee_category_id": management["id"]})
        self.assertEqual(response.status_code, 201, response.text)
        invoices = treasurer.get("/api/invoices", params={"billing_month": month, "keyword": "H1201"}).json()["items"]
        self.assertEqual(len(invoices), 1)
        invoice = invoices[0]
        self.assertEqual(invoice["amount"], "598500.00")
        invoice_id = invoice["id"]
        url = "/api/payments/record"
        payload = {
            "household_id": invoice["household_id"], "fee_category_id": management["id"],
            "invoice_id": invoice_id, "amount": "200000.00", "method": "CASH",
        }

        # TC-16: ghi thu đúng hóa đơn, nhận biên lai và đối chiếu số dư.
        response = treasurer.post(url, json=payload)
        self.assertEqual(response.status_code, 201, response.text)
        payment = response.json()["payment"]
        receipt = treasurer.get(f"/api/payments/{payment['id']}/receipt")
        self.assertEqual(receipt.status_code, 200, receipt.text)
        payment = receipt.json()["payment"]
        self.assertTrue(payment["receipt_code"])
        self.assertEqual(
            (payment["invoice_id"], payment["household_id"], payment["fee_category_id"], payment["fee_name"],
             payment["amount"], payment["status"], payment["invoice_remaining"]),
            (invoice_id, invoice["household_id"], management["id"], management["name"],
             "200000.00", "CONFIRMED", "398500.00"),
        )
        before = self._collection_state(invoice_id)
        self.assertEqual(before[0], ("200000.00", "PARTIAL"))
        report_url = "/api/reports/financial"
        report_params = {"billing_month": month}
        report = treasurer.get(report_url, params=report_params)
        self.assertEqual(report.status_code, 200, report.text)

        # TC-17: các yêu cầu sai bị từ chối trước khi chạm vào dữ liệu thu.
        invalid_cases = (
            ({"fee_category_id": service["id"]}, "fee_category_id"),
            ({"household_id": other_household["id"]}, "invoice_id"),
            ({"invoice_id": None}, "invoice_id"),
            ({"invoice_id": "sai-ma"}, "invoice_id"),
            ({"amount": "0"}, "amount"),
            ({"amount": "-1"}, "amount"),
            ({"amount": "NaN"}, "amount"),
            ({"amount": "398501"}, "amount"),
            ({"fee_category_id": fund["id"]}, "invoice_id"),
        )
        for data, field in invalid_cases:
            with self.subTest(data=data):
                response = treasurer.post(url, json={**payload, **data})
                self.assertEqual(response.status_code, 400, response.text)
                self.assertEqual(response.json()["field"], field)
                self.assertEqual(self._collection_state(invoice_id), before)
        self.assertEqual(treasurer.get(report_url, params=report_params).json(), report.json())

        # TC-18: ghi quỹ riêng, hóa đơn giữ dư nợ.
        response = treasurer.post(url, json={
            **payload, "fee_category_id": fund["id"], "invoice_id": None, "amount": "100000.00",
        })
        self.assertEqual(response.status_code, 201, response.text)
        donation = response.json()["payment"]
        self.assertEqual(
            (donation["invoice_id"], donation["fee_category_id"], donation["amount"], donation["status"]),
            (None, fund["id"], "100000.00", "CONFIRMED"),
        )
        after = self._collection_state(invoice_id)
        self.assertEqual(after[0], before[0])
        self.assertEqual(after[1:], tuple(count + 1 for count in before[1:]))
        self._assert_fund_period(admin, treasurer, invoice["household_id"], invoice_id)

        response = treasurer.post(url, json={**payload, "amount": "398500.00"})
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(self._collection_state(invoice_id)[0], ("598500.00", "PAID"))

    def test_sqlite_counter_collection(self) -> None:
        init_db()
        self._assert_counter_collection()

    def test_mysql_counter_collection(self) -> None:
        self._use_mysql_test_schema("BLUEMOON_TEST_COLLECTION_MYSQL_DATABASE")
        init_db()
        self._assert_counter_collection()

    def _overlap_collections(self, first_request, second_request, *, mysql: bool):
        first_paused = Event()
        release_first = Event()
        second_entered = Event()
        second_reading = Event()
        second_read = Event()
        publish = billing_service.publish_event_notification
        transaction = billing_service.transaction
        find_invoice = billing_service.billing_dao.find_invoice_by_id

        def hold_first(*args, **kwargs):
            if not first_paused.is_set():
                first_paused.set()
                if not release_first.wait(12):
                    raise RuntimeError("Hết thời gian chờ giao dịch thu thử thứ hai.")
            return publish(*args, **kwargs)

        @contextmanager
        def observe_transaction(*args, **kwargs):
            if first_paused.is_set():
                second_entered.set()
            with transaction(*args, **kwargs) as conn:
                yield conn

        def observe_invoice_read(*args, **kwargs):
            is_second = first_paused.is_set()
            if is_second:
                second_reading.set()
            row = find_invoice(*args, **kwargs)
            if is_second:
                second_read.set()
            return row

        with (
            patch.object(billing_service, "publish_event_notification", side_effect=hold_first),
            patch.object(billing_service, "transaction", observe_transaction),
            patch.object(billing_service.billing_dao, "find_invoice_by_id", side_effect=observe_invoice_read),
            ThreadPoolExecutor(max_workers=2) as pool,
        ):
            first = pool.submit(first_request)
            try:
                self.assertTrue(first_paused.wait(8), "Lượt thứ nhất chưa đến trước commit.")
                second = pool.submit(second_request)
                self.assertTrue(second_entered.wait(8), "Lượt thứ hai chưa vào luồng ghi.")
                if mysql:
                    self.assertTrue(second_reading.wait(8), "Lượt thứ hai chưa tới bước đọc hóa đơn.")
                self.assertFalse(second_read.wait(0.15), "Lượt thứ hai đọc được hóa đơn khi lượt đầu chưa commit.")
            finally:
                release_first.set()
            return first.result(timeout=12), second.result(timeout=12)

    def _assert_collection_atomicity(self, *, mysql: bool) -> None:
        admin, _ = self._login()
        first, _ = self._login("thuquy")
        second, _ = self._login("thuquy")
        resident, _ = self._login("cudan1201")
        fees = admin.get("/api/fee-categories").json()["items"]
        management = next(fee for fee in fees if fee["name"] == "Phí quản lý chung cư")["id"]
        url = "/api/payments/record"

        def prepare(month):
            result = admin.post("/api/billing/issue", json={"billing_month": month, "fee_category_id": management})
            self.assertEqual(result.status_code, 201, result.text)
            invoice = resident.get("/api/invoices", params={"billing_month": month}).json()["items"][0]
            payload = {
                "household_id": invoice["household_id"], "fee_category_id": management, "invoice_id": invoice["id"],
                "amount": "200000.00", "method": "CASH",
            }
            payment = first.post(url, json=payload)
            self.assertEqual(payment.status_code, 201, payment.text)
            self.assertEqual(payment.json()["payment"]["invoice_remaining"], "398500.00")
            return payload

        # TC-17: hai kết nối riêng, lượt thứ hai bắt đầu trước commit của lượt đầu.
        for month, a, b, expected, paid, remaining in (
            ("2026-12", "150000", "200000", 201, "550000.00", "48500.00"),
            ("2027-01", "300000", "300000", 400, "500000.00", "98500.00"),
            ("2027-04", "398500", "100000", 409, "598500.00", "0.00"),
        ):
            payload = prepare(month)
            before = self._collection_state(payload["invoice_id"])
            left, right = self._overlap_collections(
                lambda: first.post(url, json={**payload, "amount": a}),
                lambda: second.post(url, json={**payload, "amount": b}),
                mysql=mysql,
            )
            self.assertEqual(left.status_code, 201, left.text)
            self.assertEqual(right.status_code, expected, right.text)
            if expected != 201:
                self.assertEqual(right.json()["details"]["remaining_amount"], remaining)
            receipts = [response.json()["payment"]["receipt_code"] for response in (left, right) if response.status_code == 201]
            self.assertEqual(len(set(receipts)), len(receipts))
            state = self._collection_state(payload["invoice_id"])
            status = "PAID" if remaining == "0.00" else "PARTIAL"
            self.assertEqual(state, ((paid, status), *(v + len(receipts) for v in before[1:])))
            invoices = resident.get("/api/invoices", params={"billing_month": month}).json()["items"]
            self.assertEqual(invoices[0]["remaining_amount"], remaining)

        # Ngoại lệ sau khi ghi thông báo phải hoàn tác cả bốn thay đổi.
        payload = prepare("2027-02")
        before = self._collection_state(payload["invoice_id"])
        publish = billing_service.publish_event_notification

        def fail_after_notification(*args, **kwargs):
            publish(*args, **kwargs)
            raise RuntimeError("Mô phỏng lỗi sau khi ghi thông báo.")

        with patch.object(billing_service, "publish_event_notification", side_effect=fail_after_notification):
            response = first.post(url, json={**payload, "amount": "100000"})
        self.assertEqual(response.status_code, 500, response.text)
        self.assertEqual(self._collection_state(payload["invoice_id"]), before)

        # Đối soát và thu quầy cùng cập nhật số dư của một hóa đơn.
        payload = prepare("2027-03")
        pending = resident.post("/api/payments/transfer", json={
            "invoice_id": payload["invoice_id"], "amount": "300000", "reference_code": "PL18-MIXED-TRANSFER",
        })
        self.assertEqual(pending.status_code, 201, pending.text)
        transfer_id = pending.json()["payment"]["id"]
        left, right = self._overlap_collections(
            lambda: first.post(url, json={**payload, "amount": "300000"}),
            lambda: second.post(f"/api/payments/{transfer_id}/reconcile", json={"approve": True}),
            mysql=mysql,
        )
        self.assertEqual(left.status_code, 201, left.text)
        self.assertEqual(right.status_code, 409, right.text)
        with db_session() as conn:
            status = conn.execute("SELECT status FROM payments WHERE id = ?", (transfer_id,)).fetchone()[0]
        self.assertEqual(status, "PENDING_RECONCILIATION")
        self.assertEqual(self._collection_state(payload["invoice_id"])[0], ("500000.00", "PARTIAL"))

    def test_sqlite_collection_atomicity(self) -> None:
        init_db()
        self._assert_collection_atomicity(mysql=False)

    def test_mysql_collection_atomicity(self) -> None:
        self._use_mysql_test_schema("BLUEMOON_TEST_PAYMENT_LOCK_MYSQL_DATABASE")
        init_db()
        self._assert_collection_atomicity(mysql=True)


class TransferIdempotencyTest(BillingTestCase):
    def _overlap(self, first_request, second_request, *, mysql: bool, write: str):
        first_uncommitted = Event()
        release_first = Event()
        second_entered = Event()
        second_writing = Event()
        publish = billing_service.publish_event_notification
        transaction = billing_service.transaction
        execute = MySQLConnectionAdapter.execute

        def hold_before_commit(*args, **kwargs):
            if not first_uncommitted.is_set():
                first_uncommitted.set()
                if not release_first.wait(10):
                    raise RuntimeError("Hết thời gian chờ lượt chuyển khoản thứ hai.")
            return publish(*args, **kwargs)

        @contextmanager
        def observe_transaction(*args, **kwargs):
            if first_uncommitted.is_set():
                second_entered.set()
            with transaction(*args, **kwargs) as conn:
                yield conn

        def observe_write(conn, sql, params=()):
            if first_uncommitted.is_set() and sql.strip().startswith(write):
                second_writing.set()
            return execute(conn, sql, params)

        with (
            patch.object(billing_service, "publish_event_notification", side_effect=hold_before_commit),
            patch.object(billing_service, "transaction", observe_transaction),
            patch.object(MySQLConnectionAdapter, "execute", observe_write),
            ThreadPoolExecutor(max_workers=2) as pool,
        ):
            first = pool.submit(first_request)
            try:
                self.assertTrue(first_uncommitted.wait(5))
                second = pool.submit(second_request)
                self.assertTrue(second_entered.wait(5))
                if mysql:
                    self.assertTrue(second_writing.wait(5), "Lượt hai chưa gửi lệnh ghi tới MySQL.")
                self.assertFalse(second.done())
            finally:
                release_first.set()
            return first.result(timeout=10), second.result(timeout=10)

    def _assert_idempotency(self, *, mysql: bool) -> None:
        admin, _ = self._login()
        resident, _ = self._login("cudan1201")
        resident_other, _ = self._login("cudan1201")
        collector, _ = self._login("thuquy")
        collector_other, _ = self._login("thuquy")
        month = "2026-12"
        fees = admin.get("/api/fee-categories").json()["items"]
        management = next(fee for fee in fees if fee["name"] == "Phí quản lý chung cư")["id"]
        issued = admin.post("/api/billing/issue", json={"billing_month": month, "fee_category_id": management})
        self.assertEqual(issued.status_code, 201, issued.text)

        def invoice():
            return resident.get("/api/invoices", params={"billing_month": month}).json()["items"][0]

        invoice_id = invoice()["id"]
        transfer = "/api/payments/transfer"
        payload = {"invoice_id": invoice_id, "amount": "200000", "reference_code": "PL24-REF"}
        report = "/api/reports/financial"
        before = collector.get(report, params={"billing_month": month})
        self.assertEqual(before.status_code, 200, before.text)
        left, right = self._overlap(
            lambda: resident.post(transfer, json=payload),
            lambda: resident_other.post(transfer, json={**payload, "reference_code": "  pl24-ref  "}),
            mysql=mysql, write="INSERT INTO payments",
        )
        self.assertEqual(left.status_code, 201, left.text)
        self.assertEqual(right.status_code, 409, right.text)
        self.assertEqual(right.json()["field"], "reference_code")
        payment_id = left.json()["payment"]["id"]
        receipt = f"/api/payments/{payment_id}/receipt"
        reconcile = f"/api/payments/{payment_id}/reconcile"
        self.assertEqual(resident.get(receipt).status_code, 409)
        self.assertEqual(invoice()["paid_amount"], "0.00")
        self.assertEqual(collector.get(report, params={"billing_month": month}).json(), before.json())

        manual = collector.post("/api/payments/record", json={
            **payload, "household_id": invoice()["household_id"], "fee_category_id": management,
            "method": "BANK_TRANSFER", "reference_code": "pl24-ref",
        })
        self.assertEqual(manual.status_code, 409, manual.text)

        first, second = self._overlap(
            lambda: collector.post(reconcile, json={"approve": True}),
            lambda: collector_other.post(reconcile, json={"approve": True}),
            mysql=mysql, write="UPDATE payments SET status",
        )
        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual(second.status_code, 409, second.text)
        receipt_response = resident.get(receipt)
        self.assertEqual(receipt_response.status_code, 200, receipt_response.text)
        self.assertEqual(receipt_response.json()["payment"]["status"], "CONFIRMED")
        self.assertEqual(invoice()["paid_amount"], "200000.00")
        self.assertEqual(invoice()["remaining_amount"], "398500.00")
        self.assertEqual(resident.post(transfer, json=payload).status_code, 409)
        with db_session() as conn:
            self.assertEqual(conn.execute(
                "SELECT COUNT(*) FROM payments WHERE UPPER(TRIM(reference_code)) = 'PL24-REF'"
            ).fetchone()[0], 1)
            self.assertEqual(conn.execute(
                "SELECT COUNT(*) FROM audit_logs WHERE action = 'TRANSFER_APPROVE'"
            ).fetchone()[0], 1)
            self.assertEqual(conn.execute(
                "SELECT COUNT(*) FROM notifications WHERE type = 'XAC_NHAN_THANH_TOAN' AND related_entity_id = ?",
                (payment_id,),
            ).fetchone()[0], 1)

        another = {**payload, "reference_code": "PL24-RETRY", "amount": "50000"}
        pending = resident.post(transfer, json=another)
        self.assertEqual(pending.status_code, 201, pending.text)
        rejected_id = pending.json()["payment"]["id"]
        reconcile = f"/api/payments/{rejected_id}/reconcile"
        first, second = self._overlap(
            lambda: collector.post(reconcile, json={"approve": False, "note": "Sai mã sao kê"}),
            lambda: collector_other.post(reconcile, json={"approve": True}),
            mysql=mysql, write="UPDATE payments SET status",
        )
        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual(first.json()["payment"]["status"], "REJECTED")
        self.assertEqual(second.status_code, 409, second.text)
        self.assertEqual(invoice()["paid_amount"], "200000.00")
        self.assertEqual(resident.get(f"/api/payments/{rejected_id}/receipt").status_code, 409)
        retry = resident.post(transfer, json=another)
        self.assertEqual(retry.status_code, 201, retry.text)

        retry_id = retry.json()["payment"]["id"]
        publish = billing_service.publish_event_notification

        def fail_after_notification(*args, **kwargs):
            publish(*args, **kwargs)
            raise RuntimeError("Mô phỏng lỗi sau khi ghi thông báo đối soát.")

        with patch.object(billing_service, "publish_event_notification", side_effect=fail_after_notification):
            failed = collector.post(f"/api/payments/{retry_id}/reconcile", json={"approve": True})
        self.assertEqual(failed.status_code, 500, failed.text)
        self.assertEqual(invoice()["paid_amount"], "200000.00")
        with db_session() as conn:
            self.assertEqual(conn.execute("SELECT status FROM payments WHERE id = ?", (retry_id,)).fetchone()[0],
                             "PENDING_RECONCILIATION")
            self.assertEqual(conn.execute(
                "SELECT COUNT(*) FROM notifications WHERE type = 'XAC_NHAN_THANH_TOAN' AND related_entity_id = ?",
                (retry_id,),
            ).fetchone()[0], 0)

        # Nâng cấp DB cũ có dữ liệu và chạy lại migration.
        with db_session() as conn:
            conn.execute("DROP INDEX uq_payments_active_reference" + (" ON payments" if mysql else ""))
        init_db(seed_data=False)
        init_db(seed_data=False)
        self.assertEqual(resident.post(transfer, json=another).status_code, 409)

        with db_session() as conn:
            conn.execute("DROP INDEX uq_payments_active_reference" + (" ON payments" if mysql else ""))
            conn.execute(
                """
                INSERT INTO payments (receipt_code, household_id, invoice_id, fee_category_id,
                                      amount, method, reference_code, status)
                SELECT 'PL24-LEGACY-DUPLICATE', household_id, invoice_id, fee_category_id,
                       amount, method, LOWER(reference_code), status
                FROM payments WHERE id = ?
                """,
                (retry_id,),
            )
        with self.assertRaisesRegex(RuntimeError, "đối soát dữ liệu chuyển khoản trùng"):
            init_db(seed_data=False)
        with db_session() as conn:
            self.assertEqual(conn.execute(
                """
                SELECT COUNT(*) FROM payments
                WHERE UPPER(reference_code) = 'PL24-RETRY' AND status = 'PENDING_RECONCILIATION'
                """
            ).fetchone()[0], 2)

    def test_sqlite_transfer_idempotency(self) -> None:
        init_db()
        self._assert_idempotency(mysql=False)

    def test_mysql_transfer_idempotency(self) -> None:
        self._use_mysql_test_schema("BLUEMOON_TEST_TRANSFER_MYSQL_DATABASE")
        init_db()
        self._assert_idempotency(mysql=True)


class DebtClosingTest(BillingTestCase):
    def _assert_debt_closing(self, *, mysql: bool) -> None:
        admin, _ = self._login()
        cashier, _ = self._login("thuquy")
        resident, _ = self._login("cudan1201")
        with db_session() as conn:
            conn.execute("UPDATE households SET status = 'INACTIVE' WHERE household_code <> 'H1201'")
        fees = admin.get("/api/fee-categories").json()["items"]
        management = next(fee for fee in fees if fee["name"] == "Phí quản lý chung cư")["id"]
        month = {"billing_month": "2026-12"}
        issued = admin.post("/api/billing/issue", json={**month, "fee_category_id": management})
        self.assertEqual(issued.status_code, 201, issued.text)
        invoice = resident.get("/api/invoices", params=month).json()["items"][0]
        close_url = "/api/debt-closings/close"
        preview_url = "/api/debt-closings/preview"
        record = {
            "household_id": invoice["household_id"], "invoice_id": invoice["id"],
            "fee_category_id": management, "method": "CASH",
        }

        def start_transfer(reference_code):
            response = resident.post("/api/payments/transfer", json={
                "invoice_id": invoice["id"], "amount": "50000", "reference_code": reference_code,
            })
            self.assertEqual(response.status_code, 201, response.text)
            return response.json()["payment"]["id"]

        def collect(amount):
            response = cashier.post("/api/payments/record", json={**record, "amount": amount})
            self.assertEqual(response.status_code, 201, response.text)
            return response.json()["payment"]["id"]

        preview = admin.post(preview_url, json=month).json()
        self.assertEqual(preview["total_receivable"], "598500.00")
        self.assertEqual(preview["pending_reconciliation_count"], 0)
        transaction = billing_service.transaction
        pending = None

        @contextmanager
        def transfer_before_begin(*args, **kwargs):
            nonlocal pending
            if pending is None:
                with patch.object(billing_service, "transaction", transaction):
                    pending = start_transfer("PL31-PENDING")
            with transaction(*args, **kwargs) as conn:
                yield conn

        with patch.object(billing_service, "transaction", transfer_before_begin):
            rejected = admin.post(close_url, json=month)
        self.assertEqual(rejected.status_code, 409, rejected.text)
        self.assertIn("chờ đối soát", rejected.json()["error"])
        self.assertEqual(admin.post(close_url, json={**month, "force_close": "false"}).status_code, 400)
        self.assertFalse(admin.post(preview_url, json=month).json()["already_closed"])
        self.assertEqual(cashier.post(
            f"/api/payments/{pending}/reconcile", json={"approve": False, "note": "Đối chiếu ca thử"},
        ).status_code, 200)

        collected = False

        @contextmanager
        def collect_before_begin(*args, **kwargs):
            nonlocal collected
            if not collected:
                collected = True
                with patch.object(billing_service, "transaction", transaction):
                    collect("200000")
            with transaction(*args, **kwargs) as conn:
                yield conn

        log_action = billing_service.log_action
        close_log_attempts = []

        def fail_close_log(conn, user_id, action, target, result, **kwargs):
            if action == "DEBT_CLOSE":
                close_log_attempts.append(result)
                raise RuntimeError("Mô phỏng lỗi khi ghi nhật ký chốt.")
            return log_action(conn, user_id, action, target, result, **kwargs)

        # Lưu bản chốt, nhắc nợ và audit phải cùng commit.
        with (
            patch.object(billing_service, "transaction", collect_before_begin),
            patch.object(billing_service, "log_action", side_effect=fail_close_log),
        ):
            failed = admin.post(close_url, json=month)
        self.assertEqual(failed.status_code, 500, failed.text)
        self.assertEqual(len(close_log_attempts), 1)
        self.assertIn("REMAINING=398500.00", close_log_attempts[0])
        with db_session() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM debt_closings WHERE billing_month = ?", ("2026-12",)).fetchone()[0], 0)
            self.assertEqual(conn.execute(
                "SELECT COUNT(*) FROM notifications WHERE type = 'NHAC_NO' AND related_entity_id = ?", (invoice["id"],),
            ).fetchone()[0], 0)

        gate = Barrier(2)

        @contextmanager
        def concurrent_close(*args, **kwargs):
            gate.wait(timeout=8)
            with transaction(*args, **kwargs) as conn:
                yield conn

        with patch.object(billing_service, "transaction", concurrent_close), ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(admin.post, close_url, json=month)
            second = pool.submit(cashier.post, close_url, json=month)
            results = [first.result(timeout=15), second.result(timeout=15)]
        self.assertEqual(sorted(result.status_code for result in results), [201, 409])
        response = next(result.json() for result in results if result.status_code == 201)
        snapshot = response["closed_snapshot"]
        self.assertEqual(
            tuple(snapshot[key] for key in ("total_receivable", "total_collected", "total_remaining")),
            ("598500.00", "200000.00", "398500.00"),
        )

        late_payment = collect("100000")
        self.assertEqual(resident.get(f"/api/payments/{late_payment}/receipt").status_code, 200)
        current = admin.post(preview_url, json=month).json()
        self.assertEqual(current["closed_snapshot"], snapshot)
        self.assertEqual((current["total_collected"], current["total_remaining"]), ("300000.00", "298500.00"))

        report = admin.get("/api/reports/financial", params=month)
        self.assertEqual(report.status_code, 200, report.text)
        finance = report.json()
        self.assertEqual((finance["mandatory_collected"], finance["mandatory_remaining"]), ("300000.00", "298500.00"))
        self.assertEqual(finance["closed_snapshots"][0]["total_collected"], "200000.00")
        self.assertEqual(finance["closed_snapshots"][0]["total_remaining"], "398500.00")
        exported = admin.get("/api/reports/export", params={**month, "kind": "FINANCIAL"})
        self.assertEqual(exported.status_code, 200, exported.text)
        self.assertIn("TỔNG CỘNG PHÍ BẮT BUỘC,598500.00,300000.00,298500.00", exported.text)
        self.assertIn("Số liệu tại lúc chốt", exported.text)
        self.assertIn("598500.00,200000.00,398500.00", exported.text)

        with db_session() as conn:
            self.assertEqual(conn.execute(
                "SELECT COUNT(*) FROM audit_logs WHERE action = 'DEBT_CLOSE' AND target = 'month:2026-12'",
            ).fetchone()[0], 1)
            self.assertEqual(conn.execute(
                "SELECT COUNT(*) FROM notifications WHERE type = 'NHAC_NO' AND related_entity_id = ?", (invoice["id"],),
            ).fetchone()[0], 1)

        # OBS-19: kỳ đã chốt không nhận thêm hóa đơn, kể cả khoản phí chưa phát hành.
        def invoice_count():
            with db_session() as conn:
                return conn.execute("SELECT COUNT(*) FROM invoices WHERE billing_month = '2026-12'").fetchone()[0]

        issued_count = invoice_count()
        for route in ("preview", "issue"):
            response = admin.post(f"/api/billing/{route}", json=month)
            self.assertEqual(response.status_code, 409, response.text)
            self.assertIn("đã chốt sổ", response.json()["error"])
        # Kỳ được chốt giữa lúc tính thử và lúc ghi vẫn phải bị chặn trong giao dịch.
        original_check, calls = billing_service._ensure_period_not_closed, []

        def skip_first_check(conn, period):
            calls.append(period)
            if len(calls) > 1:
                original_check(conn, period)

        with patch.object(billing_service, "_ensure_period_not_closed", skip_first_check):
            self.assertEqual(admin.post("/api/billing/issue", json=month).status_code, 409)
        self.assertEqual(calls, ["2026-12", "2026-12"])
        self.assertEqual(invoice_count(), issued_count)

        if mysql:
            self._assert_mysql_closing_read_snapshot(admin, cashier, resident, management)

    def _assert_mysql_closing_read_snapshot(self, admin, cashier, resident, management):
        month = {"billing_month": "2027-01"}
        issued = admin.post("/api/billing/issue", json={**month, "fee_category_id": management})
        self.assertEqual(issued.status_code, 201, issued.text)
        invoice = resident.get("/api/invoices", params=month).json()["items"][0]
        count_pending = billing_service.billing_dao.count_pending_reconciliation_for_month

        def pay_between_reads(conn, period):
            transfer = resident.post("/api/payments/transfer", json={
                "invoice_id": invoice["id"], "amount": "50000", "reference_code": "PL31-AFTER-SNAPSHOT",
            })
            self.assertEqual(transfer.status_code, 201, transfer.text)
            payment = cashier.post("/api/payments/record", json={
                "household_id": invoice["household_id"], "invoice_id": invoice["id"],
                "fee_category_id": management, "amount": "100000", "method": "CASH",
            })
            self.assertEqual(payment.status_code, 201, payment.text)
            return count_pending(conn, period)

        with patch.object(billing_service.billing_dao, "count_pending_reconciliation_for_month", pay_between_reads):
            response = admin.post("/api/debt-closings/close", json=month)
        self.assertEqual(response.status_code, 201, response.text)
        result = response.json()
        self.assertEqual(result["pending_reconciliation_count"], 0)
        self.assertEqual(result["closed_snapshot"]["total_collected"], "0.00")
        current = admin.post("/api/debt-closings/preview", json=month).json()
        self.assertEqual(current["pending_reconciliation_count"], 1)
        self.assertEqual(current["total_collected"], "100000.00")

    def test_sqlite_debt_closing_snapshot(self) -> None:
        init_db()
        self._assert_debt_closing(mysql=False)

    def test_mysql_debt_closing_snapshot(self) -> None:
        self._use_mysql_test_schema("BLUEMOON_TEST_CLOSING_MYSQL_DATABASE")
        init_db()
        self._assert_debt_closing(mysql=True)
