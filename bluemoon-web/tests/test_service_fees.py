"""V2: phí gửi xe và thu hộ điện, nước, internet dùng chung hóa đơn, thu tiền, chốt sổ với V1."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from starlette.testclient import TestClient

from app.db.database import db_session
from app.main import app

MONTH, NEXT_MONTH = "2027-01", "2027-02"


class ServiceFeeTest(unittest.TestCase):
    def _login(self, username):
        client = TestClient(app)
        self.addCleanup(client.close)
        response = client.post("/api/auth/login", json={"username": username, "password": "BlueMoon@2026"})
        self.assertEqual(response.status_code, 200, response.text)
        return client

    def _issue(self, client, service, values, month=MONTH, status=201):
        response = client.post("/api/service-fees/issue", json={
            "service": service, "billing_month": month,
            "items": [{"household_id": household, "value": value} for household, value in values.items()],
        })
        self.assertEqual(response.status_code, status, response.text)
        return response.json()

    def _sheet(self, client, service, month=MONTH):
        response = client.get(f"/api/service-fees?service={service}&billing_month={month}")
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        return body, {row["household_code"]: row for row in body["items"]}

    def _rows(self, sql, params=()):
        with db_session() as conn:
            return [dict(row) for row in conn.execute(sql, params).fetchall()]

    def _check_service_fees(self):
        admin, cashier, resident = (self._login(name) for name in ("admin_bqt", "thuquy", "cudan1201"))
        v1_months = [f"2026-{month:02d}" for month in range(6, 13)]
        v1_reports = {m: cashier.get(f"/api/reports/financial?billing_month={m}").json() for m in v1_months}
        v1_fees = self._rows("SELECT * FROM fee_categories ORDER BY id")

        sheet, rows = self._sheet(cashier, "XE_MAY")
        self.assertEqual((sheet["unit_price"], len(rows)), ("70000.00", 15))
        self.assertEqual(self._rows("SELECT * FROM fee_categories ORDER BY id"), v1_fees)
        home, other, third = (rows[code]["household_id"] for code in ("H1201", "H1202", "H0501"))

        # Dữ liệu sai hoặc sai quyền không để lại hóa đơn hay danh mục.
        for service, value in (
            ("XE_MAY", "1.5"), ("XE_MAY", "-1"), ("XE_MAY", "21"), ("XE_MAY", "NaN"), ("XE_MAY", "abc"),
            ("XE_MAY", ""), ("XE_MAY", 0), ("DIEN", "-1"), ("DIEN", "100000001"), ("KHAC", 1), (None, 1), (["XE_MAY"], 1),
        ):
            with self.subTest(service=service, value=value):
                self._issue(admin, service, {home: value}, status=400)
        self._issue(admin, "XE_MAY", {home: 1, 999999: 1}, status=400)
        self._issue(resident, "XE_MAY", {home: 1}, status=403)
        self.assertEqual(resident.get(f"/api/service-fees?service=XE_MAY&billing_month={MONTH}").status_code, 403)
        for items in (None, "x", [1], [{}], [{"household_id": "x", "value": 1}]):
            response = admin.post("/api/service-fees/issue", json={"service": "DIEN", "billing_month": MONTH, "items": items})
            self.assertEqual(response.status_code, 400, response.text)
        self.assertEqual(self._rows("SELECT * FROM fee_categories ORDER BY id"), v1_fees)
        self.assertEqual(self._rows("SELECT id FROM invoices WHERE billing_month = ?", (MONTH,)), [])

        # Số lượng × đơn giá với gửi xe, giữ nguyên số tiền với thu hộ. Hộ để trống hoặc nhập 0 bị bỏ qua.
        self.assertEqual(self._issue(cashier, "XE_MAY", {home: 2, other: 1, third: ""})["total_current"], "210000.00")
        self.assertEqual(self._issue(admin, "O_TO", {home: "1", other: 0})["issued_count"], 1)
        self._issue(cashier, "DIEN", {home: "845300", other: "512000.50"})
        self._issue(cashier, "NUOC", {home: "96000"})
        self._issue(cashier, "INTERNET", {home: "220000"})
        self._issue(cashier, "XE_MAY", {home: 5}, status=409)
        mixed = self._issue(cashier, "XE_MAY", {home: 5, third: 1})
        self.assertEqual((mixed["issued_count"], mixed["skipped_existing"]), (1, 1))

        invoices = resident.get(f"/api/invoices?billing_month={MONTH}").json()
        mine = {inv["fee_name"]: inv for inv in invoices["items"]}
        self.assertEqual({name: (inv["fee_type"], inv["amount"], inv["due_date"]) for name, inv in mine.items()}, {
            "Phí gửi xe máy": ("GUI_XE", "140000.00", "2027-01-25"),
            "Phí gửi ô tô": ("GUI_XE", "1200000.00", "2027-01-25"),
            "Thu hộ tiền điện": ("THU_HO", "845300.00", "2027-01-25"),
            "Thu hộ tiền nước": ("THU_HO", "96000.00", "2027-01-25"),
            "Thu hộ internet": ("THU_HO", "220000.00", "2027-01-25"),
        })
        inbox = resident.get("/api/notifications?page=1&page_size=100").json()["items"]
        parking = next(n for n in inbox if n["title"] == "Thông báo phí kỳ 01/2027 - Phí gửi xe máy")
        self.assertIn("140.000 đ (2 xe × 70.000 đ/xe)", parking["content"])

        # Thu tại quầy và chuyển khoản đi qua đúng luồng V1.
        bike, car = mine["Phí gửi xe máy"], mine["Phí gửi ô tô"]
        payment = {"household_id": home, "fee_category_id": bike["fee_category_id"], "amount": "140000", "method": "CASH"}
        self.assertEqual(cashier.post("/api/payments/record", json=payment).status_code, 400)
        payment["invoice_id"] = bike["id"]
        self.assertEqual(cashier.post("/api/payments/record", json={**payment, "amount": "140001"}).status_code, 400)
        self.assertEqual(cashier.post("/api/payments/record", json=payment).status_code, 201)
        self.assertEqual(cashier.post("/api/payments/record", json=payment).status_code, 409)
        transfer = {"amount": "1200000", "reference_code": "V2-OTO"}
        self.assertEqual(resident.post("/api/payments/transfer", json={
            **transfer, "fee_category_id": car["fee_category_id"],
        }).status_code, 400)
        response = resident.post("/api/payments/transfer", json={**transfer, "invoice_id": car["id"]})
        self.assertEqual(response.status_code, 201, response.text)
        pending = self._rows("SELECT id FROM payments WHERE reference_code = 'V2-OTO'")[0]["id"]
        self.assertEqual(cashier.post(f"/api/payments/{pending}/reconcile", json={"approve": True}).status_code, 200)

        # Tổng của kỳ, chốt sổ và kỳ sau.
        report = cashier.get(f"/api/reports/financial?billing_month={MONTH}").json()
        self.assertEqual(
            (report["mandatory_receivable"], report["mandatory_collected"], report["voluntary_total"]),
            ("3153300.50", "1340000.00", "0.00"),
        )
        closed = cashier.post("/api/debt-closings/close", json={"billing_month": MONTH})
        self.assertEqual(closed.status_code, 201, closed.text)
        self.assertEqual(closed.json()["closed_snapshot"]["total_receivable"], report["mandatory_receivable"])
        self._issue(cashier, "NUOC", {other: "50000"}, status=409)
        self.assertTrue(self._sheet(cashier, "NUOC")[0]["is_closed_period"])
        _, upcoming = self._sheet(cashier, "XE_MAY", NEXT_MONTH)
        self.assertEqual({code: (row["suggested_quantity"], row["previous_debt"]) for code, row in upcoming.items() if row["suggested_quantity"]}, {
            "H1201": (2, "0.00"), "H1202": (1, "70000.00"), "H0501": (1, "70000.00"),
        })
        _, power = self._sheet(cashier, "DIEN", NEXT_MONTH)
        self.assertEqual((power["H1201"]["suggested_quantity"], power["H1201"]["previous_debt"]), (None, "845300.00"))

        # V1 giữ nguyên: báo cáo cũ, danh mục cũ, lập kỳ theo diện tích và danh sách quỹ.
        for month, before in v1_reports.items():
            self.assertEqual(cashier.get(f"/api/reports/financial?billing_month={month}").json(), before, month)
        self.assertEqual(self._rows("SELECT * FROM fee_categories WHERE type NOT IN ('GUI_XE', 'THU_HO') ORDER BY id"), v1_fees)
        self.assertEqual(len(self._rows("SELECT id FROM fee_categories WHERE type IN ('GUI_XE', 'THU_HO')")), 5)
        preview = admin.post("/api/billing/preview", json={"billing_month": NEXT_MONTH, "fee_category_id": "ALL"})
        self.assertEqual({item["fee_name"] for item in preview.json()["items"]}, {"Phí quản lý chung cư", "Phí dịch vụ chung cư"})
        funds = resident.get("/api/fee-categories?type=TU_NGUYEN").json()["items"]
        self.assertEqual(len(funds), 3)

    def _run_backend(self, backend, database=""):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {
            "BLUEMOON_DB_BACKEND": backend, "BLUEMOON_MYSQL_DATABASE": database,
            "BLUEMOON_DB_PATH": str(Path(tmp) / "services.db"), "BLUEMOON_BACKUP_DIR": str(Path(tmp) / "backups"),
            "BLUEMOON_SECRET_KEY": "test-service-fees", "BLUEMOON_DISABLE_SCHEDULER": "1",
        }):
            if backend == "mysql":
                self.assertEqual(self._rows(
                    "SELECT table_name FROM information_schema.tables WHERE table_schema = DATABASE()",
                ), [])
            with TestClient(app):
                self._check_service_fees()

    def test_service_fees_sqlite(self):
        self._run_backend("sqlite")

    def test_service_fees_mysql(self):
        database = os.environ.get("BLUEMOON_TEST_SERVICE_MYSQL_DATABASE")
        if not database:
            self.skipTest("Cần schema MySQL thử trống BLUEMOON_TEST_SERVICE_MYSQL_DATABASE.")
        self.assertTrue(database.startswith("bluemoon_test_"))
        self._run_backend("mysql", database)


if __name__ == "__main__":
    unittest.main()
