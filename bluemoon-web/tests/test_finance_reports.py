"""Kiểm thử hồi quy bộ lọc quỹ tự nguyện của báo cáo tài chính."""

from __future__ import annotations

import csv
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from starlette.testclient import TestClient

from app.core.formatting import format_date_vn, format_month_vn
from app.db.database import transaction
from app.main import app


class FinanceReportTestCase(unittest.TestCase):
    def test_multi_period_demo_matches_independent_totals(self) -> None:
        """Đối chiếu bộ demo 15 hộ qua hai kỳ, số chốt và thu bù."""
        with tempfile.TemporaryDirectory(prefix="bluemoon_reports_") as temporary_dir:
            data_dir = Path(temporary_dir)
            settings = {
                "BLUEMOON_DB_BACKEND": "sqlite",
                "BLUEMOON_DB_PATH": str(data_dir / "test.db"),
                "BLUEMOON_UPLOAD_DIR": str(data_dir / "uploads"),
                "BLUEMOON_BACKUP_DIR": str(data_dir / "backups"),
                "BLUEMOON_DISABLE_SCHEDULER": "1",
                "BLUEMOON_SECRET_KEY": "test-secret-for-reports",
            }
            with patch.dict(os.environ, settings), TestClient(app) as client:
                login = client.post("/api/auth/login", json={
                    "username": "admin_bqt", "password": "BlueMoon@2026",
                })
                self.assertEqual(login.status_code, 200, login.text)
                created = client.post("/api/fee-categories", json={
                    "name": "Phí đối chiếu số liệu", "type": "BAT_BUOC_DIEN_TICH",
                    "unit_price": "7000.00", "start_date": "2026-12-01",
                })
                self.assertEqual(created.status_code, 201, created.text)
                fee = created.json()["fee_category"]["id"]
                invoices = {}
                for month in ("2026-12", "2027-01"):
                    issued = client.post("/api/billing/issue", json={
                        "billing_month": month, "fee_category_id": fee,
                    })
                    self.assertEqual(issued.status_code, 201, issued.text)
                    self.assertEqual(issued.json()["issued_count"], 15)
                    response = client.get("/api/invoices", params={
                        "billing_month": month, "page_size": 200,
                    })
                    self.assertEqual(response.status_code, 200, response.text)
                    invoices[month] = next(item for item in response.json()["items"]
                                           if item["household_code"] == "H1201")
                    self.assertEqual(invoices[month]["amount"], "598500.00")

                invoice = invoices["2026-12"]

                def collect(amount):
                    response = client.post("/api/payments/record", json={
                        "invoice_id": invoice["id"], "household_id": invoice["household_id"],
                        "fee_category_id": fee, "amount": amount, "method": "CASH",
                    })
                    self.assertEqual(response.status_code, 201, response.text)
                    payment = response.json()["payment"]
                    receipt = client.get(f"/api/payments/{payment['id']}/receipt")
                    self.assertEqual(receipt.status_code, 200, receipt.text)
                    self.assertEqual(receipt.json()["payment"]["amount"], amount)

                def report(params, expected):
                    response = client.get("/api/reports/financial", params=params)
                    self.assertEqual(response.status_code, 200, response.text)
                    result = response.json()
                    self.assertEqual(tuple(result[key] for key in (
                        "mandatory_receivable", "mandatory_collected", "mandatory_remaining",
                    )), expected)
                    exported = client.get("/api/reports/export", params={"kind": "FINANCIAL", **params})
                    self.assertEqual(exported.status_code, 200, exported.text)
                    self.assertTrue(exported.content.startswith(b"\xef\xbb\xbf"))
                    self._assert_csv_sections(result, exported.content)
                    return result

                # Tổng diện tích 15 căn của seed là 1.394,50 m².
                # Mỗi kỳ 1.394,50 × 7.000 = 9.761.500 đ, hai kỳ 19.523.000 đ.
                month = {"billing_month": "2026-12"}
                collect("200000.00")
                before = report(month, ("9761500.00", "200000.00", "9561500.00"))
                debt = next(item for item in before["debtors"] if item["household_code"] == "H1201")
                self.assertEqual(debt["remaining_amount"], "398500.00")
                closed = client.post("/api/debt-closings/close", json=month)
                self.assertEqual(closed.status_code, 201, closed.text)
                snapshot = report(month, ("9761500.00", "200000.00", "9561500.00"))["closed_snapshots"]
                collect("100000.00")
                after = report(month, ("9761500.00", "300000.00", "9461500.00"))
                self.assertEqual(after["closed_snapshots"], snapshot)
                self.assertEqual(tuple(snapshot[0][key] for key in (
                    "total_receivable", "total_collected", "total_remaining",
                )), ("9761500.00", "200000.00", "9561500.00"))
                debt = next(item for item in after["debtors"] if item["household_code"] == "H1201")
                self.assertEqual((debt["amount"], debt["paid_amount"], debt["remaining_amount"]),
                                 ("598500.00", "300000.00", "298500.00"))
                january = report({"billing_month": "2027-01"}, ("9761500.00", "0.00", "9761500.00"))
                self.assertEqual(january["closed_snapshots"], [])
                combined = report({"from_month": "2026-12", "to_month": "2027-01"},
                                  ("19523000.00", "300000.00", "19223000.00"))
                self.assertEqual(combined["closed_snapshots"], snapshot)
                self.assertEqual(len(combined["debtors"]), 30)
                report({"billing_month": "2026-11"}, ("18128500.00", "11490000.00", "6638500.00"))

    def test_tc20_voluntary_contributions_follow_the_selected_months(self) -> None:
        with tempfile.TemporaryDirectory(prefix="bluemoon_finance_") as temporary_dir:
            data_dir = Path(temporary_dir)
            settings = {
                "BLUEMOON_DB_BACKEND": "sqlite",
                "BLUEMOON_DB_PATH": str(data_dir / "test.db"),
                "BLUEMOON_BACKUP_DIR": str(data_dir / "backups"),
                "BLUEMOON_DISABLE_SCHEDULER": "1",
                "BLUEMOON_SECRET_KEY": "test-secret-key-for-finance-reports",
            }
            with patch.dict(os.environ, settings), TestClient(app) as client:
                login = client.post(
                    "/api/auth/login", json={"username": "thuquy", "password": "BlueMoon@2026"}
                )
                self.assertEqual(login.status_code, 200, login.text)

                # Dữ liệu mẫu đã có 800.000 đ tháng 10 và 2.450.000 đ tháng 11.
                # Thêm giao dịch ở đúng biên tháng 12 và một khoản chờ trong tháng 11.
                with transaction() as conn:
                    sample = conn.execute(
                        """
                        SELECT p.household_id, p.fee_category_id
                        FROM payments p JOIN fee_categories fc ON fc.id = p.fee_category_id
                        WHERE fc.type = 'TU_NGUYEN'
                        ORDER BY p.id
                        LIMIT 1
                        """
                    ).fetchone()
                    household_id, fee_id = sample
                    conn.executemany(
                        """
                        INSERT INTO payments
                            (receipt_code, household_id, fee_category_id, amount, method, paid_at, status)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        [
                            (
                                "TC20-DEC", household_id, fee_id, "120000.00", "CASH",
                                "2026-12-01 00:00:00", "CONFIRMED",
                            ),
                            (
                                "TC20-PENDING", household_id, fee_id, "75000.00", "BANK_TRANSFER",
                                "2026-11-25 10:30:00", "PENDING_RECONCILIATION",
                            ),
                        ],
                    )

                cases = (
                    ("november", {"billing_month": "2026-11"}, "2450000.00"),
                    ("same_month_range", {"from_month": "2026-11", "to_month": "2026-11"}, "2450000.00"),
                    ("two_month_range", {"from_month": "2026-10", "to_month": "2026-11"}, "3250000.00"),
                    ("december_boundary", {"billing_month": "2026-12"}, "120000.00"),
                )
                reports = {}
                for name, params, expected in cases:
                    with self.subTest(case=name):
                        response = client.get("/api/reports/financial", params=params)
                        self.assertEqual(response.status_code, 200, response.text)
                        report = reports[name] = response.json()

                        exported = client.get("/api/reports/export", params={"kind": "FINANCIAL", **params})
                        self.assertEqual(exported.status_code, 200, exported.text)
                        self.assertTrue(exported.content.startswith(b"\xef\xbb\xbf"))
                        rows = csv.reader(io.StringIO(exported.content.decode("utf-8-sig")))
                        rows_by_label = {row[0]: row[1:] for row in rows if row}
                        self.assertEqual(report["voluntary_total"], expected)
                        self._assert_csv_sections(report, exported.content)
                        self.assertEqual(rows_by_label["TỔNG THU QUỸ TỰ NGUYỆN"][0], expected)
                        for fund in report["voluntary_summary"]:
                            self.assertEqual(
                                rows_by_label[fund["fund_name"]][:2],
                                [fund["collected"], str(fund["donor_count"])],
                            )

                single, same_range = reports["november"], reports["same_month_range"]
                for field in (
                    "voluntary_summary", "mandatory_receivable", "mandatory_collected",
                    "mandatory_remaining", "category_summary", "debtors",
                ):
                    self.assertEqual(single[field], same_range[field], field)

                self._assert_current_and_closed_reports(client)
                self._assert_charity_export(client)

    def _assert_csv_sections(self, report, content):
        rows = [row for row in csv.reader(io.StringIO(content.decode("utf-8-sig"))) if row]
        mandatory = next(i for i, row in enumerate(rows) if row[0].startswith("I. "))
        voluntary = next(i for i, row in enumerate(rows) if row[0].startswith("II. "))
        debtors = next(i for i, row in enumerate(rows) if row[0].startswith("III. "))
        self.assertEqual(rows[mandatory][1:], [f"Kỳ: {report['period_label']}", report["current_balance_label"]])
        self.assertEqual(rows[debtors][1:], [report["current_balance_label"]])
        categories = [
            [category[key] for key in ("fee_name", "receivable", "collected", "remaining")]
            + [str(category["paid_count"]), str(category["unpaid_count"])]
            for category in report["category_summary"]
        ]
        mandatory_total = mandatory + 2 + len(categories)
        self.assertEqual(rows[mandatory + 2:mandatory_total], categories)
        self.assertEqual(rows[mandatory_total][1:4], [
            report[key] for key in ("mandatory_receivable", "mandatory_collected", "mandatory_remaining")
        ])
        snapshots = report["closed_snapshots"]
        if snapshots:
            self.assertEqual(rows[mandatory_total + 1], [report["closing_snapshot_label"]])
            self.assertEqual(rows[mandatory_total + 3:voluntary], [
                [format_month_vn(snapshot["billing_month"]), snapshot["total_receivable"], snapshot["total_collected"],
                 snapshot["total_remaining"], snapshot["closed_at"]]
                for snapshot in snapshots
            ])
        else:
            self.assertEqual(mandatory_total + 1, voluntary)
        self.assertEqual(rows[voluntary][1], report["expense_note"])
        self.assertEqual(rows[voluntary + 2:debtors - 1], [
            [fund["fund_name"], fund["collected"], str(fund["donor_count"]), "Chưa có nguồn chi xác minh"]
            for fund in report["voluntary_summary"]
        ])
        self.assertEqual(rows[debtors - 1], ["TỔNG THU QUỸ TỰ NGUYỆN", report["voluntary_total"], "", ""])
        if report["debtors"]:
            self.assertEqual(rows[debtors + 2:], [
                [format_month_vn(item["billing_month"]), item["household_code"], item["apartment_number"],
                 item["head_name"], item["fee_name"], item["amount"], item["paid_amount"],
                 item["remaining_amount"], format_date_vn(item["due_date"])]
                for item in report["debtors"]
            ])
        else:
            self.assertEqual(len(rows[debtors + 2:]), 1)
            self.assertEqual(rows[debtors + 2][7], "0.00")

    def _assert_current_and_closed_reports(self, client):
        with transaction() as conn:
            conn.execute("UPDATE households SET status = 'INACTIVE' WHERE household_code <> 'H1201'")
        fees = client.get("/api/fee-categories").json()["items"]
        management = next(fee for fee in fees if fee["name"] == "Phí quản lý chung cư")["id"]
        month = {"billing_month": "2026-12"}
        issued = client.post("/api/billing/issue", json={**month, "fee_category_id": management})
        self.assertEqual(issued.status_code, 201, issued.text)
        self.assertEqual(issued.json()["issued_count"], 1)
        invoice = client.get("/api/invoices", params=month).json()["items"][0]

        def collect(amount):
            response = client.post("/api/payments/record", json={
                "invoice_id": invoice["id"], "household_id": invoice["household_id"],
                "fee_category_id": management, "amount": amount, "method": "CASH",
            })
            self.assertEqual(response.status_code, 201, response.text)

        def report_and_export(params):
            response = client.get("/api/reports/financial", params=params)
            exported = client.get("/api/reports/export", params={"kind": "FINANCIAL", **params})
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(exported.status_code, 200, exported.text)
            self._assert_csv_sections(response.json(), exported.content)
            return response.json()

        collect("200000")
        before = report_and_export(month)
        self.assertEqual(before["closed_snapshots"], [])
        close = client.post("/api/debt-closings/close", json=month)
        self.assertEqual(close.status_code, 201, close.text)
        at_close = report_and_export(month)
        collect("100000")
        after = report_and_export(month)
        self.assertEqual(after["closed_snapshots"], at_close["closed_snapshots"])
        self.assertEqual(len(after["closed_snapshots"]), 1)
        snapshot = after["closed_snapshots"][0]
        self.assertEqual(
            (snapshot["total_receivable"], snapshot["total_collected"], snapshot["total_remaining"]),
            ("598500.00", "200000.00", "398500.00"),
        )
        self.assertEqual((after["mandatory_collected"], after["mandatory_remaining"]), ("300000.00", "298500.00"))
        self.assertEqual(after["debtors"][0]["remaining_amount"], "298500.00")
        self.assertEqual(after["voluntary_total"], before["voluntary_total"])
        same_range = report_and_export({"from_month": "2026-12", "to_month": "2026-12"})
        self.assertEqual(same_range["closed_snapshots"], after["closed_snapshots"])
        multi_month = report_and_export({"from_month": "2026-11", "to_month": "2026-12"})
        self.assertEqual(multi_month["closed_snapshots"][-1], snapshot)
        self.assertEqual(multi_month["voluntary_total"], "2570000.00")
        reverse_range = {"from_month": "2026-12", "to_month": "2026-11"}
        self.assertEqual(client.get("/api/reports/financial", params=reverse_range).status_code, 400)
        self.assertEqual(client.get("/api/reports/export", params={"kind": "FINANCIAL", **reverse_range}).status_code, 400)

    def _assert_charity_export(self, treasurer):
        params = {"report_type": "QUY_TU_THIEN"}
        self.assertEqual(treasurer.get("/api/reports/admin", params=params).status_code, 403)
        with TestClient(app) as admin:
            login = admin.post("/api/auth/login", json={"username": "admin_bqt", "password": "BlueMoon@2026"})
            self.assertEqual(login.status_code, 200, login.text)
            response = admin.get("/api/reports/admin", params=params)
            self.assertEqual(response.status_code, 200, response.text)
            report = response.json()
            self.assertEqual(report["collected_total"], "3370000.00")
            self.assertIsNone(report["verified_expense"])
            self.assertNotIn("TC20-PENDING", {row["receipt_code"] for row in report["items"]})
            exported = admin.get("/api/reports/export", params={"kind": "ADMIN", **params})
            self.assertEqual(exported.status_code, 200, exported.text)
            rows = list(csv.reader(io.StringIO(exported.content.decode("utf-8-sig"))))
            self.assertEqual(rows[-2:], [
                ["TỔNG THU ĐÃ XÁC NHẬN (VND)", "3370000.00"], ["Nguồn chi", report["expense_note"]],
            ])
