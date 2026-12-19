"""Kiểm thử nghiệm thu độc lập cho số tiền, hiệu lực lập kỳ, ghi thu đồng thời và báo cáo quỹ (PL-20).

Đối chiếu:
- Lỗi nền & đặc tả: BM-01–03, TC-11–12, TC-16–17, TC-20
- Fixture đầu vào / đầu ra: DI-02, DI-05, DI-06, DI-07, DI-12, DI-13; DO-02, DO-03, DO-04, DO-05, DO-09, DO-11

Nguyên tắc thực thi:
- Mỗi test case và mỗi biến thể chạy trên thư mục tạm + CSDL SQLite riêng biệt (tự dọn sau khi xong).
- Luôn in log theo từng mã TC ([TC-XX] PASS | ...) kèm số liệu đối chiếu, không chỉ kiểm tra mã HTTP.
"""

from __future__ import annotations

import csv
import io
import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, contextmanager
from datetime import date
from pathlib import Path
from threading import Event
from typing import Any, Callable
from unittest.mock import patch

from starlette.testclient import TestClient

from app.db.database import db_session, transaction
from app.main import app
from app.services import billing_service

# ---------------------------------------------------------------------------
# Hằng số dùng chung cho bộ kiểm thử nghiệm thu tài chính
# ---------------------------------------------------------------------------
DEFAULT_TEST_PASSWORD = "BlueMoon@2026"
FIXED_SCHEDULE_DATE = date(2026, 12, 10)
MANAGEMENT_FEE_NAME = "Phí quản lý chung cư"
SERVICE_FEE_NAME = "Phí dịch vụ chung cư"


class FixedScheduleDate(date):
    """Giả lập ngày hệ thống cố định để kiểm tra quy tắc lên lịch đơn giá (DI-12)."""

    @classmethod
    def today(cls) -> date:
        return cls(
            FIXED_SCHEDULE_DATE.year,
            FIXED_SCHEDULE_DATE.month,
            FIXED_SCHEDULE_DATE.day,
        )


class FinanceAcceptanceTestCase(unittest.TestCase):
    """Bộ kiểm thử nghiệm thu độc lập cho phân hệ tài chính và báo cáo quỹ."""

    # -----------------------------------------------------------------------
    # Helpers: báo cáo kết quả, cô lập môi trường & truy vấn DB/API
    # -----------------------------------------------------------------------

    def _report_tc(self, tc_code: str, summary: str) -> None:
        """In dòng tổng kết theo từng mã TC để phục vụ đối chiếu nghiệm thu."""
        print(f"[{tc_code}] PASS | {summary}", flush=True)

    @contextmanager
    def _isolated_environment(self, prefix: str):
        """Tạo thư mục tạm + SQLite DB cô lập + biến môi trường riêng cho từng test/biến thể."""
        with ExitStack() as stack:
            workdir = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix=prefix)))
            env_overrides = {
                "BLUEMOON_DB_BACKEND": "sqlite",
                "BLUEMOON_DB_PATH": str(workdir / "acceptance.db"),
                "BLUEMOON_BACKUP_DIR": str(workdir / "backups"),
                "BLUEMOON_DISABLE_SCHEDULER": "1",
                "BLUEMOON_SECRET_KEY": f"pl20-acceptance-{prefix}",
            }
            stack.enter_context(patch.dict(os.environ, env_overrides))
            yield stack

    def _login_client(self, stack: ExitStack, username: str) -> TestClient:
        """Khởi tạo TestClient đã đăng nhập sẵn bằng tài khoản seed."""
        client = stack.enter_context(TestClient(app))
        response = client.post(
            "/api/auth/login",
            json={"username": username, "password": DEFAULT_TEST_PASSWORD},
        )
        self.assertEqual(response.status_code, 200, response.text)
        return client

    def _find_fee_by_name(self, client: TestClient, name: str) -> dict[str, Any]:
        """Tìm danh mục phí theo tên chính xác từ API."""
        response = client.get("/api/fee-categories")
        self.assertEqual(response.status_code, 200, response.text)
        return next(item for item in response.json()["items"] if item["name"] == name)

    def _collection_snapshot(self, invoice_id: int) -> dict[str, Any]:
        """Chụp trạng thái hóa đơn, số biên lai, audit log và thông báo để kiểm chứng bất biến."""
        with db_session() as conn:
            invoice = conn.execute(
                "SELECT amount, paid_amount, status FROM invoices WHERE id = ?",
                (invoice_id,),
            ).fetchone()
            payments = conn.execute(
                """
                SELECT COUNT(*),
                       COALESCE(SUM(CASE WHEN status = 'CONFIRMED' THEN 1 ELSE 0 END), 0)
                FROM payments
                WHERE invoice_id = ?
                """,
                (invoice_id,),
            ).fetchone()
            total_payments = conn.execute("SELECT COUNT(*) FROM payments").fetchone()[0]
            audits = conn.execute(
                "SELECT COUNT(*) FROM audit_logs WHERE action = 'PAYMENT_RECORD'",
            ).fetchone()[0]
            notifications = conn.execute(
                "SELECT COUNT(*) FROM notifications WHERE type = 'XAC_NHAN_THANH_TOAN'",
            ).fetchone()[0]

        return {
            "invoice": tuple(invoice),
            "invoice_payment_count": int(payments[0]),
            "invoice_confirmed_count": int(payments[1]),
            "total_payments": int(total_payments),
            "payment_audit_count": int(audits),
            "payment_notification_count": int(notifications),
        }

    def _run_overlapping_requests(
        self,
        first_call: Callable[[], Any],
        second_call: Callable[[], Any],
    ) -> tuple[Any, Any, dict[str, bool]]:
        """Chạy 2 yêu cầu ghi thu chồng lấn và xác minh yêu cầu 2 bị chặn đến khi yêu cầu 1 commit.

        Cơ chế đồng bộ:
        1. Yêu cầu 1 dừng ngay trước bước publish thông báo (sau khi đã vào transaction ghi).
        2. Yêu cầu 2 được gửi vào transaction ghi và phải chờ khóa, chưa đọc hóa đơn sớm.
        3. Thả khóa cho yêu cầu 1 hoàn tất commit, sau đó thu kết quả cả 2.
        """
        first_paused = Event()
        release_first = Event()
        second_entered = Event()
        second_read_invoice = Event()

        orig_publish = billing_service.publish_event_notification
        orig_transaction = billing_service.transaction
        orig_find_invoice = billing_service.billing_dao.find_invoice_by_id

        def hold_before_commit(*args: Any, **kwargs: Any):
            if not first_paused.is_set():
                first_paused.set()
                if not release_first.wait(12):
                    raise RuntimeError("Hết thời gian chờ yêu cầu thứ hai tiếp cận điểm khóa.")
            return orig_publish(*args, **kwargs)

        @contextmanager
        def track_second_tx(*args: Any, **kwargs: Any):
            if first_paused.is_set():
                second_entered.set()
            with orig_transaction(*args, **kwargs) as conn:
                yield conn

        def track_invoice_read(*args: Any, **kwargs: Any):
            is_second = first_paused.is_set()
            row = orig_find_invoice(*args, **kwargs)
            if is_second:
                second_read_invoice.set()
            return row

        with (
            patch.object(billing_service, "publish_event_notification", side_effect=hold_before_commit),
            patch.object(billing_service, "transaction", track_second_tx),
            patch.object(billing_service.billing_dao, "find_invoice_by_id", side_effect=track_invoice_read),
            ThreadPoolExecutor(max_workers=2) as pool,
        ):
            first_future = pool.submit(first_call)
            try:
                self.assertTrue(first_paused.wait(8), "Yêu cầu thứ nhất chưa tới điểm trước commit.")
                second_future = pool.submit(second_call)
                self.assertTrue(second_entered.wait(8), "Yêu cầu thứ hai chưa vào giao dịch ghi.")
                blocked_until_commit = not second_read_invoice.wait(0.15)
                self.assertTrue(
                    blocked_until_commit,
                    "Yêu cầu thứ hai đọc hóa đơn trước khi yêu cầu đầu commit.",
                )
            finally:
                # Luôn giải phóng Event để tránh treo thread pool nếu assert thất bại.
                release_first.set()

            first_res = first_future.result(timeout=12)
            second_res = second_future.result(timeout=12)

        overlap_flags = {
            "first_paused_before_commit": first_paused.is_set(),
            "second_entered_during_first": second_entered.is_set(),
            "second_blocked_until_commit": blocked_until_commit,
        }
        return first_res, second_res, overlap_flags

    # -----------------------------------------------------------------------
    # Các ca kiểm thử nghiệm thu (TC-11, TC-12, TC-16, TC-17, TC-20)
    # -----------------------------------------------------------------------

    def test_tc11_fee_catalog_validation_and_price_history(self) -> None:
        """TC-11: Validate danh mục phí, chặn sửa hồi tố và bảo toàn hóa đơn khi lên lịch giá mới."""
        with self._isolated_environment("tc11_") as stack:
            stack.enter_context(patch.object(billing_service, "date", FixedScheduleDate))
            admin = self._login_client(stack, "admin_bqt")

            # 1. Từ chối payload danh mục không hợp lệ và không làm tăng số lượng bản ghi.
            before_count = len(admin.get("/api/fee-categories").json()["items"])
            invalid_payloads = (
                {"name": "Phí âm", "type": "BAT_BUOC_DIEN_TICH", "unit_price": "-100", "start_date": "2027-01-01"},
                {"name": "Phí NaN", "type": "BAT_BUOC_DIEN_TICH", "unit_price": "NaN", "start_date": "2027-01-01"},
                {
                    "name": "Phí sai ngày",
                    "type": "BAT_BUOC_DIEN_TICH",
                    "unit_price": "5000",
                    "start_date": "2027-02-01",
                    "end_date": "2027-01-31",
                },
            )
            for payload in invalid_payloads:
                bad_res = admin.post("/api/fee-categories", json=payload)
                self.assertEqual(bad_res.status_code, 400, bad_res.text)
            self.assertEqual(len(admin.get("/api/fee-categories").json()["items"]), before_count)

            # 2. Tạo phí bắt buộc hợp lệ và quỹ tự nguyện (đơn giá 0.00).
            valid_fee = admin.post(
                "/api/fee-categories",
                json={
                    "name": "Phí bảo trì thử TC-11",
                    "type": "BAT_BUOC_DIEN_TICH",
                    "unit_price": "3500.00",
                    "start_date": "2027-01-01",
                    "end_date": "2027-12-31",
                },
            )
            self.assertEqual(valid_fee.status_code, 201, valid_fee.text)
            self.assertEqual(valid_fee.json()["fee_category"]["unit_price"], "3500.00")

            valid_fund = admin.post(
                "/api/fee-categories",
                json={
                    "name": "Quỹ thử TC-11",
                    "type": "TU_NGUYEN",
                    "unit_price": "0",
                    "start_date": "2027-01-01",
                },
            )
            self.assertEqual(valid_fund.status_code, 201, valid_fund.text)
            self.assertEqual(valid_fund.json()["fee_category"]["unit_price"], "0.00")

            # 3. DI-12: Phát hành 12/2026 (7.000 đ/m²), chặn sửa hồi tố, lên lịch 8.000 đ/m² từ 16/12.
            mgt_id = self._find_fee_by_name(admin, MANAGEMENT_FEE_NAME)["id"]
            issue_dec = admin.post("/api/billing/issue", json={"billing_month": "2026-12", "fee_category_id": mgt_id})
            self.assertEqual(issue_dec.status_code, 201, issue_dec.text)

            inv_url = "/api/invoices?billing_month=2026-12&keyword=H1201"
            dec_invoice_before = next(
                it for it in admin.get(inv_url).json()["items"] if it["fee_category_id"] == mgt_id
            )
            self.assertEqual(
                (dec_invoice_before["area"], dec_invoice_before["unit_price"], dec_invoice_before["amount"]),
                ("85.50", "7000.00", "598500.00"),
            )

            retro_put = admin.put(f"/api/fee-categories/{mgt_id}", json={"unit_price": "8000.00"})
            self.assertEqual(retro_put.status_code, 409, retro_put.text)

            with patch.object(billing_service, "date") as mock_date:
                mock_date.today.return_value = date(2026, 11, 30)
                retro_schedule = admin.post(
                    f"/api/fee-categories/{mgt_id}/prices",
                    json={"unit_price": "8000.00", "start_date": "2026-12-01"},
                )
            self.assertEqual(retro_schedule.status_code, 409, retro_schedule.text)

            sched = admin.post(
                f"/api/fee-categories/{mgt_id}/prices",
                json={"unit_price": "8000.00", "start_date": "2026-12-16"},
            )
            self.assertEqual(sched.status_code, 201, sched.text)

            # 4. Xác nhận lịch sử giá gồm 2 mốc và hóa đơn 12/2026 không bị đổi theo mốc mới.
            prices = admin.get(f"/api/fee-categories/{mgt_id}/prices").json()["items"]
            self.assertEqual(
                prices,
                [
                    {
                        "fee_category_id": mgt_id,
                        "unit_price": "7000.00",
                        "start_date": "2026-01-01",
                        "end_date": "2026-12-15",
                    },
                    {
                        "fee_category_id": mgt_id,
                        "unit_price": "8000.00",
                        "start_date": "2026-12-16",
                        "end_date": None,
                    },
                ],
            )
            dec_invoice_after = next(
                it for it in admin.get(inv_url).json()["items"] if it["fee_category_id"] == mgt_id
            )
            self.assertEqual(dec_invoice_after, dec_invoice_before)

            self._report_tc(
                "TC-11",
                "Danh mục hợp lệ/lỗi chuẩn; 2 mốc giá [7000.00 (..2026-12-15), 8000.00 (2026-12-16..)]; "
                f"H1201 2026-12 giữ nguyên {dec_invoice_after['area']}m2 x {dec_invoice_after['unit_price']} = {dec_invoice_after['amount']}",
            )

    def test_tc12_effective_period_filtering_and_mid_month_price_change(self) -> None:
        """TC-12 (BM-02, DO-09): Lọc hiệu lực theo kỳ, lịch 2 mức giá và nợ chuyển kỳ sau điều chỉnh."""
        # Biến thể 1 (DI-05, BM-02): Xem trước & phát hành ALL chỉ lấy đúng khoản hiệu lực theo kỳ.
        with self._isolated_environment("tc12_di05_") as stack:
            admin = self._login_client(stack, "admin_bqt")
            for seeded in admin.get("/api/fee-categories", params={"type": "BAT_BUOC_DIEN_TICH"}).json()["items"]:
                del_res = admin.delete(f"/api/fee-categories/{seeded['id']}")
                self.assertEqual(del_res.status_code, 200, del_res.text)

            def add_fee(name: str, price: str, start: str, end: str | None) -> int:
                res = admin.post(
                    "/api/fee-categories",
                    json={
                        "name": name,
                        "type": "BAT_BUOC_DIEN_TICH",
                        "unit_price": price,
                        "start_date": start,
                        "end_date": end,
                    },
                )
                self.assertEqual(res.status_code, 201, res.text)
                return int(res.json()["fee_category"]["id"])

            fee_a = add_fee("Khoản A (T11)", "5000.00", "2026-11-01", "2026-11-30")
            fee_mgt = add_fee("Phí quản lý (T12)", "7000.00", "2026-12-01", "2026-12-31")
            fee_b = add_fee("Khoản B (T01)", "9000.00", "2027-01-01", None)

            expected_by_month = (
                ("2026-11", fee_a, "427500.00"),
                ("2026-12", fee_mgt, "598500.00"),
                ("2027-01", fee_b, "769500.00"),
            )
            for month, expected_fee, expected_h1201_amount in expected_by_month:
                prev = admin.post("/api/billing/preview", json={"billing_month": month, "fee_category_id": "ALL"})
                self.assertEqual(prev.status_code, 200, prev.text)
                items = prev.json()["items"]
                self.assertEqual({it["fee_category_id"] for it in items}, {expected_fee})
                h1201_row = next(it for it in items if it["household_code"] == "H1201")
                self.assertEqual(h1201_row["amount"], expected_h1201_amount)

            # Chặn phát hành chéo kỳ (chỉ định Khoản A hoặc B cho kỳ 2026-12) và không sinh hóa đơn rác.
            for wrong_fee in (fee_a, fee_b):
                bad_issue = admin.post("/api/billing/issue", json={"billing_month": "2026-12", "fee_category_id": wrong_fee})
                self.assertEqual(bad_issue.status_code, 400, bad_issue.text)
                self.assertEqual(bad_issue.json()["field"], "fee_category_id")
            self.assertEqual(admin.get("/api/invoices?billing_month=2026-12").json()["items"], [])

            issue_dec = admin.post("/api/billing/issue", json={"billing_month": "2026-12", "fee_category_id": "ALL"})
            self.assertEqual(issue_dec.status_code, 201, issue_dec.text)
            dec_h1201 = admin.get("/api/invoices?billing_month=2026-12&keyword=H1201").json()["items"]
            self.assertEqual(len(dec_h1201), 1)
            self.assertEqual((dec_h1201[0]["fee_category_id"], dec_h1201[0]["amount"]), (fee_mgt, "598500.00"))

        # Biến thể 2 (05A §2.1): Kỳ chưa lập đã lên lịch 2 mức giá -> 12/2026 dùng 7.000, 01/2027 dùng 8.000.
        with self._isolated_environment("tc12_unbilled_two_prices_") as stack:
            stack.enter_context(patch.object(billing_service, "date", FixedScheduleDate))
            admin = self._login_client(stack, "admin_bqt")
            for seeded in admin.get("/api/fee-categories", params={"type": "BAT_BUOC_DIEN_TICH"}).json()["items"]:
                self.assertEqual(admin.delete(f"/api/fee-categories/{seeded['id']}").status_code, 200)

            fee_res = admin.post(
                "/api/fee-categories",
                json={
                    "name": "Phí quản lý hai mức",
                    "type": "BAT_BUOC_DIEN_TICH",
                    "unit_price": "7000.00",
                    "start_date": "2026-12-01",
                },
            )
            self.assertEqual(fee_res.status_code, 201, fee_res.text)
            fee_id = fee_res.json()["fee_category"]["id"]
            self.assertEqual(
                admin.post(
                    f"/api/fee-categories/{fee_id}/prices",
                    json={"unit_price": "8000.00", "start_date": "2026-12-16"},
                ).status_code,
                201,
            )

            self.assertEqual(admin.post("/api/billing/issue", json={"billing_month": "2026-12", "fee_category_id": fee_id}).status_code, 201)
            self.assertEqual(admin.post("/api/billing/issue", json={"billing_month": "2027-01", "fee_category_id": fee_id}).status_code, 201)
            dec_row = admin.get("/api/invoices?billing_month=2026-12&keyword=H1201").json()["items"][0]
            jan_row = admin.get("/api/invoices?billing_month=2027-01&keyword=H1201").json()["items"][0]
            self.assertEqual((dec_row["unit_price"], dec_row["amount"]), ("7000.00", "598500.00"))
            self.assertEqual((jan_row["unit_price"], jan_row["amount"]), ("8000.00", "684000.00"))

        # Biến thể 3 (DI-12, DO-09): Đã lập 12/2026 & thu 200k -> lên lịch 8.000 -> chặn phát hành lại 12/2026, lập 01/2027 kèm nợ cũ.
        with self._isolated_environment("tc12_di12_do09_") as stack:
            stack.enter_context(patch.object(billing_service, "date", FixedScheduleDate))
            admin = self._login_client(stack, "admin_bqt")
            treasurer = self._login_client(stack, "thuquy")
            resident = self._login_client(stack, "cudan1201")
            mgt_id = self._find_fee_by_name(admin, MANAGEMENT_FEE_NAME)["id"]

            # Tất toán nợ seed tháng 11/2026 của H1201 để nợ chuyển sang 01/2027 chỉ đến từ kỳ 12/2026.
            nov_inv = next(
                it for it in resident.get("/api/invoices?billing_month=2026-11").json()["items"] if it["fee_category_id"] == mgt_id
            )
            if nov_inv["remaining_amount"] != "0.00":
                self.assertEqual(
                    treasurer.post(
                        "/api/payments/record",
                        json={
                            "household_id": nov_inv["household_id"],
                            "invoice_id": nov_inv["id"],
                            "fee_category_id": mgt_id,
                            "amount": nov_inv["remaining_amount"],
                            "method": "CASH",
                        },
                    ).status_code,
                    201,
                )

            self.assertEqual(admin.post("/api/billing/issue", json={"billing_month": "2026-12", "fee_category_id": mgt_id}).status_code, 201)
            dec_inv = resident.get("/api/invoices?billing_month=2026-12").json()["items"][0]
            pay_res = treasurer.post(
                "/api/payments/record",
                json={
                    "household_id": dec_inv["household_id"],
                    "invoice_id": dec_inv["id"],
                    "fee_category_id": mgt_id,
                    "amount": "200000.00",
                    "method": "CASH",
                },
            )
            self.assertEqual(pay_res.status_code, 201, pay_res.text)

            self.assertEqual(
                admin.post(
                    f"/api/fee-categories/{mgt_id}/prices",
                    json={"unit_price": "8000.00", "start_date": "2026-12-16"},
                ).status_code,
                201,
            )
            prev_dec_again = admin.post("/api/billing/preview", json={"billing_month": "2026-12", "fee_category_id": mgt_id})
            self.assertEqual(prev_dec_again.status_code, 200, prev_dec_again.text)
            self.assertEqual(prev_dec_again.json()["items"], [])
            self.assertEqual(
                admin.post("/api/billing/issue", json={"billing_month": "2026-12", "fee_category_id": mgt_id}).status_code,
                409,
            )

            prev_jan = admin.post("/api/billing/preview", json={"billing_month": "2027-01", "fee_category_id": mgt_id})
            self.assertEqual(prev_jan.status_code, 200, prev_jan.text)
            jan_quote = next(it for it in prev_jan.json()["items"] if it["household_code"] == "H1201")
            self.assertEqual(
                (jan_quote["unit_price"], jan_quote["amount"], jan_quote["previous_debt"], jan_quote["total_payable"]),
                ("8000.00", "684000.00", "398500.00", "1082500.00"),
            )
            self.assertEqual(admin.post("/api/billing/issue", json={"billing_month": "2027-01", "fee_category_id": mgt_id}).status_code, 201)

            both = resident.get("/api/invoices", params={"from_month": "2026-12", "to_month": "2027-01", "fee_category_id": mgt_id}).json()["items"]
            by_month = {it["billing_month"]: it for it in both}
            self.assertEqual(
                (by_month["2026-12"]["unit_price"], by_month["2026-12"]["amount"], by_month["2026-12"]["remaining_amount"]),
                ("7000.00", "598500.00", "398500.00"),
            )
            self.assertEqual(
                (by_month["2027-01"]["unit_price"], by_month["2027-01"]["amount"], by_month["2027-01"]["previous_debt"]),
                ("8000.00", "684000.00", "398500.00"),
            )

            self._report_tc(
                "TC-12",
                "BM-02 đã khóa (DI-05 lọc đúng T11=A/T12=598500.00/T01=B, chặn phát hành chéo kỳ); "
                "DO-02=598500.00 (7000.00) & DO-09=684000.00 (8000.00, nợ cũ 398500.00)",
            )

    def test_tc16_counter_cash_collection_and_receipt(self) -> None:
        """TC-16 (DO-03): Thu tiền mặt tại quầy từng phần -> PARTIAL, thu nốt -> PAID và đối chiếu biên lai."""
        with self._isolated_environment("tc16_") as stack:
            admin = self._login_client(stack, "admin_bqt")
            treasurer = self._login_client(stack, "thuquy")
            mgt = self._find_fee_by_name(admin, MANAGEMENT_FEE_NAME)

            self.assertEqual(admin.post("/api/billing/issue", json={"billing_month": "2026-12", "fee_category_id": mgt["id"]}).status_code, 201)
            inv = treasurer.get("/api/invoices", params={"billing_month": "2026-12", "keyword": "H1201"}).json()["items"][0]
            self.assertEqual((inv["amount"], inv["paid_amount"], inv["status"]), ("598500.00", "0.00", "UNPAID"))

            # Thu lần 1: 200.000 đ -> biên lai BL-* & trạng thái PARTIAL.
            part_res = treasurer.post(
                "/api/payments/record",
                json={
                    "household_id": inv["household_id"],
                    "invoice_id": inv["id"],
                    "fee_category_id": mgt["id"],
                    "amount": "200000.00",
                    "method": "CASH",
                },
            )
            self.assertEqual(part_res.status_code, 201, part_res.text)
            payment_id = part_res.json()["payment"]["id"]

            receipt = treasurer.get(f"/api/payments/{payment_id}/receipt")
            self.assertEqual(receipt.status_code, 200, receipt.text)
            rec = receipt.json()["payment"]
            self.assertTrue(rec["receipt_code"].startswith("BL-"))
            self.assertEqual(
                (
                    rec["household_code"],
                    rec["fee_category_id"],
                    rec["fee_name"],
                    rec["amount"],
                    rec["method"],
                    rec["status"],
                    rec["invoice_remaining"],
                ),
                ("H1201", mgt["id"], mgt["name"], "200000.00", "CASH", "CONFIRMED", "398500.00"),
            )

            inv_partial = treasurer.get("/api/invoices", params={"billing_month": "2026-12", "keyword": "H1201"}).json()["items"][0]
            self.assertEqual((inv_partial["paid_amount"], inv_partial["remaining_amount"], inv_partial["status"]), ("200000.00", "398500.00", "PARTIAL"))

            # Thu lần 2: 398.500 đ -> tất toán PAID.
            full_res = treasurer.post(
                "/api/payments/record",
                json={
                    "household_id": inv["household_id"],
                    "invoice_id": inv["id"],
                    "fee_category_id": mgt["id"],
                    "amount": "398500.00",
                    "method": "CASH",
                },
            )
            self.assertEqual(full_res.status_code, 201, full_res.text)
            inv_paid = treasurer.get("/api/invoices", params={"billing_month": "2026-12", "keyword": "H1201"}).json()["items"][0]
            self.assertEqual((inv_paid["paid_amount"], inv_paid["remaining_amount"], inv_paid["status"]), ("598500.00", "0.00", "PAID"))

            self._report_tc(
                "TC-16",
                f"Biên lai {rec['receipt_code']} khớp H1201/{mgt['name']} 200000.00 -> PARTIAL (còn 398500.00, DO-03); "
                "thu nốt 398500.00 -> PAID (598500.00 / còn 0.00)",
            )

    def test_tc17_invalid_inputs_bm03_and_concurrent_collection(self) -> None:
        """TC-17 (BM-03, DI-13, DO-11): Chặn dữ liệu sai không đổi snapshot & kiểm thử tranh chấp ghi thu."""
        # Phần A: 6 ca đầu vào sai (gồm BM-03 lệch loại phí) không được làm đổi DB hay báo cáo.
        with self._isolated_environment("tc17_invalid_bm03_") as stack:
            admin = self._login_client(stack, "admin_bqt")
            treasurer = self._login_client(stack, "thuquy")
            fees = admin.get("/api/fee-categories", params={"status": "ACTIVE"}).json()["items"]
            mgt = next(f for f in fees if f["name"] == MANAGEMENT_FEE_NAME)
            svc = next(f for f in fees if f["name"] == SERVICE_FEE_NAME)
            other_hh = admin.get("/api/households", params={"keyword": "H1202"}).json()["items"][0]

            self.assertEqual(admin.post("/api/billing/issue", json={"billing_month": "2026-12", "fee_category_id": mgt["id"]}).status_code, 201)
            inv = treasurer.get("/api/invoices", params={"billing_month": "2026-12", "keyword": "H1201"}).json()["items"][0]
            base_payload = {
                "household_id": inv["household_id"],
                "invoice_id": inv["id"],
                "fee_category_id": mgt["id"],
                "amount": "200000.00",
                "method": "CASH",
            }
            self.assertEqual(treasurer.post("/api/payments/record", json=base_payload).status_code, 201)

            snapshot_before = self._collection_snapshot(inv["id"])
            self.assertEqual(snapshot_before["invoice"], ("598500.00", "200000.00", "PARTIAL"))
            report_before = treasurer.get("/api/reports/financial", params={"billing_month": "2026-12"}).json()

            invalid_cases = (
                ("overpay", {"amount": "398501.00"}, "amount"),
                ("zero", {"amount": "0"}, "amount"),
                ("negative", {"amount": "-1000"}, "amount"),
                ("bm03_fee_mismatch", {"fee_category_id": svc["id"]}, "fee_category_id"),
                ("other_household", {"household_id": other_hh["id"]}, "invoice_id"),
                ("missing_invoice", {"invoice_id": None}, "invoice_id"),
            )
            for label, override, expected_field in invalid_cases:
                with self.subTest(invalid=label):
                    res = treasurer.post("/api/payments/record", json={**base_payload, **override})
                    self.assertEqual(res.status_code, 400, res.text)
                    self.assertEqual(res.json()["field"], expected_field)
                    self.assertEqual(self._collection_snapshot(inv["id"]), snapshot_before)
            self.assertEqual(treasurer.get("/api/reports/financial", params={"billing_month": "2026-12"}).json(), report_before)

        # Phần B (DI-13, DO-11): Mỗi biến thể thu đồng thời chạy trên 1 DB SQLite cô lập hoàn toàn mới.
        variants = (
            ("variant_1_within_debt", "150000.00", "200000.00", 201, "550000.00", "48500.00", 2),
            ("variant_2_exceed_debt", "300000.00", "300000.00", 400, "500000.00", "98500.00", 1),
        )
        variant_reports: list[str] = []
        for variant_name, amt_a, amt_b, expected_second_code, expected_paid, expected_rem, expected_new_receipts in variants:
            with self._isolated_environment(f"tc17_{variant_name}_") as stack:
                admin = self._login_client(stack, "admin_bqt")
                tq1 = self._login_client(stack, "thuquy")
                tq2 = self._login_client(stack, "thuquy")
                mgt = self._find_fee_by_name(admin, MANAGEMENT_FEE_NAME)

                self.assertEqual(admin.post("/api/billing/issue", json={"billing_month": "2026-12", "fee_category_id": mgt["id"]}).status_code, 201)
                inv = tq1.get("/api/invoices", params={"billing_month": "2026-12", "keyword": "H1201"}).json()["items"][0]
                seed_pay = tq1.post(
                    "/api/payments/record",
                    json={
                        "household_id": inv["household_id"],
                        "invoice_id": inv["id"],
                        "fee_category_id": mgt["id"],
                        "amount": "200000.00",
                        "method": "CASH",
                    },
                )
                self.assertEqual(seed_pay.status_code, 201, seed_pay.text)
                before = self._collection_snapshot(inv["id"])
                self.assertEqual(before["invoice"], ("598500.00", "200000.00", "PARTIAL"))

                payload_a = {
                    "household_id": inv["household_id"],
                    "invoice_id": inv["id"],
                    "fee_category_id": mgt["id"],
                    "amount": amt_a,
                    "method": "CASH",
                }
                payload_b = {**payload_a, "amount": amt_b}

                res_a, res_b, overlap = self._run_overlapping_requests(
                    lambda: tq1.post("/api/payments/record", json=payload_a),
                    lambda: tq2.post("/api/payments/record", json=payload_b),
                )
                self.assertTrue(all(overlap.values()), overlap)
                self.assertEqual(res_a.status_code, 201, res_a.text)
                self.assertEqual(res_b.status_code, expected_second_code, res_b.text)
                if expected_second_code != 201:
                    self.assertEqual(res_b.json()["details"]["remaining_amount"], expected_rem)

                confirmed_responses = [r for r in (res_a, res_b) if r.status_code == 201]
                receipt_codes = [r.json()["payment"]["receipt_code"] for r in confirmed_responses]
                self.assertEqual(len(receipt_codes), expected_new_receipts)
                self.assertEqual(len(set(receipt_codes)), expected_new_receipts)
                for r in confirmed_responses:
                    rec_check = tq1.get(f"/api/payments/{r.json()['payment']['id']}/receipt")
                    self.assertEqual(rec_check.status_code, 200, rec_check.text)

                after = self._collection_snapshot(inv["id"])
                self.assertEqual(after["invoice"], ("598500.00", expected_paid, "PARTIAL"))
                self.assertEqual(after["invoice_confirmed_count"], before["invoice_confirmed_count"] + expected_new_receipts)
                self.assertEqual(after["total_payments"], before["total_payments"] + expected_new_receipts)
                self.assertEqual(after["payment_audit_count"], before["payment_audit_count"] + expected_new_receipts)
                self.assertEqual(after["payment_notification_count"], before["payment_notification_count"] + expected_new_receipts)

                inv_after = tq1.get("/api/invoices", params={"billing_month": "2026-12", "keyword": "H1201"}).json()["items"][0]
                self.assertEqual((inv_after["paid_amount"], inv_after["remaining_amount"], inv_after["status"]), (expected_paid, expected_rem, "PARTIAL"))
                variant_reports.append(
                    f"{variant_name}: receipts={len(receipt_codes)}, paid={expected_paid}, rem={expected_rem}"
                )

        self._report_tc(
            "TC-17",
            "6 ca dữ liệu sai + BM-03 (lệch loại phí) giữ nguyên snapshot/báo cáo; " + "; ".join(variant_reports),
        )

    def test_tc20_voluntary_fund_report_and_csv_bm01(self) -> None:
        """TC-20 (BM-01, DI-07, DO-04, DO-05): Đối chiếu báo cáo quỹ & CSV UTF-8 BOM theo tháng/khoảng."""
        with self._isolated_environment("tc20_") as stack:
            treasurer = self._login_client(stack, "thuquy")

            # Seed có sẵn 6 khoản tháng 11 (= 2.450.000) và 2 khoản tháng 10 (= 800.000).
            # Thêm 2 bản ghi biên để khóa lỗi lọc ranh giới tháng và trạng thái chờ đối soát.
            with transaction() as conn:
                sample = conn.execute(
                    """
                    SELECT p.household_id, p.fee_category_id
                    FROM payments p
                    JOIN fee_categories fc ON fc.id = p.fee_category_id
                    WHERE fc.type = 'TU_NGUYEN'
                    ORDER BY p.id
                    LIMIT 1
                    """
                ).fetchone()
                hh_id, fund_id = sample["household_id"], sample["fee_category_id"]
                conn.executemany(
                    """
                    INSERT INTO payments
                        (receipt_code, household_id, fee_category_id, amount, method, paid_at, status)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        ("PL20-DEC-BOUNDARY", hh_id, fund_id, "120000.00", "CASH", "2026-12-01 00:00:00", "CONFIRMED"),
                        ("PL20-NOV-PENDING", hh_id, fund_id, "75000.00", "BANK_TRANSFER", "2026-11-25 10:30:00", "PENDING_RECONCILIATION"),
                    ],
                )

            checks = (
                ("single_nov", {"billing_month": "2026-11"}, "11/2026", "2450000.00"),
                ("range_nov", {"from_month": "2026-11", "to_month": "2026-11"}, "11/2026 – 11/2026", "2450000.00"),
                ("range_oct_nov", {"from_month": "2026-10", "to_month": "2026-11"}, "10/2026 – 11/2026", "3250000.00"),
                ("single_dec", {"billing_month": "2026-12"}, "12/2026", "120000.00"),
            )
            reports: dict[str, dict[str, Any]] = {}
            for key, params, expected_label, expected_total in checks:
                rep_res = treasurer.get("/api/reports/financial", params=params)
                self.assertEqual(rep_res.status_code, 200, rep_res.text)
                rep = reports[key] = rep_res.json()
                self.assertEqual(rep["period_label"], expected_label)
                self.assertEqual(rep["voluntary_total"], expected_total)

                csv_res = treasurer.get("/api/reports/export", params={"kind": "FINANCIAL", **params})
                self.assertEqual(csv_res.status_code, 200, csv_res.text)
                self.assertTrue(csv_res.content.startswith(b"\xef\xbb\xbf"), "CSV thiếu UTF-8 BOM (DO-05).")
                csv_rows = list(csv.reader(io.StringIO(csv_res.content.decode("utf-8-sig"))))
                self.assertEqual(csv_rows[0][1], f"Kỳ: {expected_label}")
                by_label = {row[0]: row[1:] for row in csv_rows if row}
                self.assertEqual(
                    by_label["TỔNG CỘNG PHÍ BẮT BUỘC"][:3],
                    [rep["mandatory_receivable"], rep["mandatory_collected"], rep["mandatory_remaining"]],
                )
                self.assertEqual(by_label["TỔNG THU QUỸ TỰ NGUYỆN"][0], expected_total)
                for fund in rep["voluntary_summary"]:
                    self.assertEqual(by_label[fund["fund_name"]][:2], [fund["collected"], str(fund["donor_count"])])

            single_nov, range_nov = reports["single_nov"], reports["range_nov"]
            self.assertEqual(single_nov["voluntary_total"], "2450000.00")
            self.assertEqual(range_nov["voluntary_total"], "2450000.00")
            for key in (
                "voluntary_summary",
                "mandatory_receivable",
                "mandatory_collected",
                "mandatory_remaining",
                "category_summary",
                "debtors",
            ):
                self.assertEqual(single_nov[key], range_nov[key], key)

            self._report_tc(
                "TC-20",
                f"BM-01 đã sửa: 2026-11 API/CSV={single_nov['voluntary_total']} == "
                f"2026-11..2026-11 API/CSV={range_nov['voluntary_total']} (DO-04/DO-05), "
                f"loại trừ 800000.00 T10, 120000.00 lúc 01/12 00:00 và 75000.00 chờ đối soát",
            )