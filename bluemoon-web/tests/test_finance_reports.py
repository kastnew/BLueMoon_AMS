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

from app.db.database import transaction
from app.main import app


class FinanceReportTestCase(unittest.TestCase):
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
