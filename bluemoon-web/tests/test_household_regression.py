"""Hồi quy căn hộ, cư trú, nhập dữ liệu và báo cáo hành chính (PL-09/15/16/36)."""

from __future__ import annotations

import base64
import csv
import io
import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
from threading import Barrier
from unittest.mock import patch
from zipfile import ZipFile

from starlette.testclient import TestClient

from app.core.xlsx_util import NS_MAIN, rows_to_xlsx_bytes, xlsx_bytes_to_csv_text
from app.dao import base_dao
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

    def _check_residence_history(self, client: TestClient) -> None:
        household = self._get_household(client, "H1202")
        resident = {"full_name": "Nhân khẩu kiểm thử PL15", "date_of_birth": "1994-08-25",
                    "household_id": household["id"], "id_number": "001094887766", "relationship": "Thành viên"}
        response = client.post("/api/residents", json=resident)
        self.assertEqual(response.status_code, 201, response.text)
        resident_id = response.json()["resident"]["id"]
        duplicate = client.post("/api/residents", json={**resident, "full_name": "CCCD trùng"})
        self.assertEqual(duplicate.status_code, 409, duplicate.text)
        duplicate_update = client.put(f"/api/residents/{household['head_resident_id']}", json={"id_number": resident["id_number"]})
        self.assertEqual(duplicate_update.status_code, 409, duplicate_update.text)

        today = date.today()

        def day(offset: int) -> str:
            return (today + timedelta(days=offset)).isoformat()

        def create(kind: str, start: int, end: int, **options):
            return client.post("/api/residence-records", json={
                "resident_id": resident_id, "type": kind, "from_date": day(start), "to_date": day(end), **options,
            })

        response = create("TAM_VANG", -3, 5, reason="Hồ sơ gốc")
        self.assertEqual(response.status_code, 201, response.text)
        record_id = response.json()["record"]["id"]
        route = f"/api/residence-records/{record_id}"
        self.assertEqual(create("TAM_TRU", 5, 8, allow_overlap=True).status_code, 409)
        self.assertEqual(create("TAM_TRU", 20, 25).status_code, 201)
        for action, end in (("EXTEND", 3), ("END_EARLY", 6)):
            self.assertEqual(client.put(route, json={"action": action, "to_date": day(end)}).status_code, 400)
        self.assertEqual(client.put(route, json={"action": "EXTEND", "to_date": day(20)}).status_code, 409)

        note = "Công tác " * 23
        extended = client.put(route, json={"action": "EXTEND", "to_date": day(10), "reason": note})
        self.assertEqual(extended.status_code, 200, extended.text)
        self.assertEqual(extended.json()["record"]["status"], "EXTENDED")
        ended = client.put(route, json={"action": "END_EARLY", "to_date": day(-1), "reason": "Về sớm"})
        self.assertEqual(ended.status_code, 200, ended.text)
        self.assertEqual(ended.json()["record"]["to_date"], day(-1))
        self.assertIn("Hồ sơ gốc", ended.json()["record"]["reason"])
        self.assertEqual(create("TAM_TRU", -2, 1).status_code, 409, "Khoảng đã cư trú vẫn phải được giữ")
        self.assertEqual(create("TAM_TRU", 0, 4).status_code, 201)
        expired = client.get("/api/residence-records", params={"validity": "EXPIRED"}).json()["items"]
        self.assertTrue(any(item["id"] == record_id and item["validity_state"] == "ENDED_EARLY" for item in expired))

        with db_session() as conn:
            changes = conn.execute("SELECT action, result FROM audit_logs WHERE target = ? ORDER BY id",
                                   (f"record:{record_id}",)).fetchall()
        self.assertEqual([(row["action"], row["result"]) for row in changes], [
            ("RESIDENCE_EXTEND", f"{day(5)} → {day(10)}: {note.strip()}"),
            ("RESIDENCE_END_EARLY", f"{day(10)} → {day(-1)}: Về sớm"),
        ])

        ready = Barrier(2, timeout=10)

        def create_at_same_time(kind: str) -> int:
            with TestClient(app) as peer:
                self._login(peer)
                ready.wait()
                return peer.post("/api/residence-records", json={
                    "resident_id": resident_id, "type": kind, "from_date": day(45), "to_date": day(50),
                }).status_code

        with ThreadPoolExecutor(max_workers=2) as executor:
            jobs = [executor.submit(create_at_same_time, kind) for kind in ("TAM_TRU", "TAM_VANG")]
            self.assertEqual(sorted(job.result(timeout=25) for job in jobs), [201, 409])

    def _check_import_formats_and_rollback(self, client: TestClient) -> None:
        headers = ["apartment_number", "floor", "area", "status"]

        def import_data(rows: list[list[str]], xlsx: bool = False) -> dict:
            data = {"data_type": "APARTMENT", "file_name": "pl16.xlsx" if xlsx else "pl16.csv"}
            if xlsx:
                data["xlsx_base64"] = base64.b64encode(rows_to_xlsx_bytes([headers, *rows])).decode("ascii")
            else:
                buf = io.StringIO(newline="")
                csv.writer(buf).writerows([headers, *rows])
                data["csv_text"] = buf.getvalue()
            return data

        def counts() -> tuple[int, int]:
            with db_session() as conn:
                return (conn.execute("SELECT COUNT(*) FROM import_histories").fetchone()[0],
                        conn.execute("SELECT COUNT(*) FROM audit_logs WHERE action = 'DATA_IMPORT'").fetchone()[0])

        initial = counts()
        sample = [["PL16-EQUIV", "2", "45.50", "VACANT"], [], ["PL16-BAD", "31", "40.50", "VACANT"]]
        previews = [client.post("/api/import/preview", json=import_data(sample, fmt)) for fmt in (False, True)]
        for preview in previews:
            self.assertEqual(preview.status_code, 200, preview.text)
        self.assertEqual(previews[0].json(), previews[1].json())
        self.assertEqual([row["line"] for row in previews[0].json()["errors"]], [4])
        self.assertEqual(counts(), initial)

        self._add_apartment(client, "PL16-EQUIV")
        stale = client.post("/api/import/confirm", json=import_data(sample, True))
        self.assertEqual(stale.status_code, 400, stale.text)
        self.assertEqual([row["line"] for row in stale.json()["details"]["errors"]], [2, 4])
        self.assertEqual(counts(), initial)

        for xlsx, code in ((False, "PL16-CSV"), (True, "PL16-XLSX")):
            payload = import_data([[code, "2", "45.50", "VACANT"], sample[-1]], xlsx)
            response = client.post("/api/import/confirm", json=payload)
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()["valid_count"], 1)
            self.assertEqual(response.json()["error_count"], 1)
            history = client.get("/api/import/histories").json()["items"][0]
            self.assertEqual((history["file_name"], history["valid_rows"], history["error_rows"]), (payload["file_name"], 1, 1))
        completed = (initial[0] + 2, initial[1] + 2)
        self.assertEqual(counts(), completed)

        execute_insert = base_dao.execute_insert

        def cause_write_conflict(conn, sql, params=()):
            if params and params[0] == "PL16-FAIL-LATE":
                params = ("PL16-FIRST", *params[1:])
            return execute_insert(conn, sql, params)

        batch = [["PL16-FIRST", "2", "45.50", "VACANT"], ["PL16-FAIL-LATE", "2", "45.50", "VACANT"]]
        with patch.object(base_dao, "execute_insert", side_effect=cause_write_conflict):
            response = client.post("/api/import/confirm", json=import_data(batch, True))
        self.assertEqual(response.status_code, 409, response.text)
        with db_session() as conn:
            rows = conn.execute("SELECT COUNT(*) FROM apartments WHERE apartment_number LIKE ?", ("PL16-F%",)).fetchone()
            self.assertEqual(rows[0], 0)
        self.assertEqual(counts(), completed)

    def test_excel_dates_keep_the_same_csv_values(self) -> None:
        source = rows_to_xlsx_bytes([["date_of_birth"], ["placeholder"]])
        for serial, date_1904 in ((40729, False), (39267, True)):
            with self.subTest(date_1904=date_1904):
                result = io.BytesIO()
                with ZipFile(io.BytesIO(source)) as before, ZipFile(result, "w") as after:
                    for name in before.namelist():
                        data = before.read(name)
                        if name == "xl/workbook.xml" and date_1904:
                            data = data.replace(b"<sheets>", b'<workbookPr date1904="1"/><sheets>')
                        if name == "xl/worksheets/sheet1.xml":
                            data = data.replace(
                                b'<c r="A2" t="inlineStr"><is><t>placeholder</t></is></c>',
                                f'<c r="A2" s="1"><v>{serial}</v></c>'.encode("utf-8"),
                            )
                        after.writestr(name, data)
                    after.writestr("xl/styles.xml", f'<styleSheet xmlns="{NS_MAIN}">'
                                   '<cellXfs count="2"><xf numFmtId="0"/><xf numFmtId="14"/></cellXfs>'
                                   '</styleSheet>')
                parsed = list(csv.reader(io.StringIO(xlsx_bytes_to_csv_text(result.getvalue()))))
                self.assertEqual(parsed, [["date_of_birth"], ["2011-07-05"]])

    def _check_admin_reports(self, client: TestClient) -> None:
        """TC-22: đối chiếu cùng bộ lọc trên API và tệp CSV tải về."""
        household = self._add_household(client, self._add_apartment(client, "PL36"), "H-PL36")
        with db_session() as conn:
            conn.executemany(
                "INSERT INTO residents (household_id, full_name, date_of_birth, status, gender) "
                "VALUES (?, ?, ?, ?, 'Nữ')",
                [
                    (household, "An, Bình", "2008-06-15", "THUONG_TRU"),
                    (household, "Chi", "2008-06-16", "TAM_TRU"),
                    (household, "Dung", None, "THUONG_TRU"),
                    (household, "Hà", "2007-06-15", "THUONG_TRU"),
                    (household, "Lan", "2008-06-15", "CHUYEN_DI"),
                    (household, "Mai", "2010-06-15", "THUONG_TRU"),
                ],
            )
            resident = conn.execute("SELECT id FROM residents WHERE household_id = ? AND full_name = ?",
                                    (household, "An, Bình")).fetchone()[0]
            conn.executemany(
                "INSERT INTO residence_records (resident_id, type, from_date, to_date) VALUES (?, ?, ?, ?)",
                [
                    (resident, "TAM_TRU", "2026-05-01", "2026-06-01"),
                    (resident, "TAM_VANG", "2026-06-30", "2026-07-10"),
                ],
            )

        def report(kind: str, **filters) -> list[dict]:
            params = {"report_type": kind, "reference_date": "2026-06-15", **filters}
            response = client.get("/api/reports/admin", params=params)
            self.assertEqual(response.status_code, 200, response.text)
            data = response.json()
            self.assertEqual(data["reference_date"], params["reference_date"])
            self.assertEqual(data["count"], len(data["items"]))
            export = client.get("/api/reports/export", params={"kind": "ADMIN", **params})
            self.assertEqual(export.status_code, 200, export.text)
            self.assertIn(f"bao_cao_{kind.lower()}_{data['reference_date']}.csv", export.headers["content-disposition"])
            self.assertTrue(export.content.startswith(b"\xef\xbb\xbf"))
            header, *rows = csv.reader(io.StringIO(export.content.decode("utf-8-sig")))
            self.assertEqual(header, ["Mã NK", "Họ và tên", "Căn hộ", "Mã hộ", "Ngày sinh",
                                      "Giới tính", "Trạng thái", "Ghi chú"])
            fields = ("resident_id", "full_name", "apartment_number", "household_code",
                      "date_of_birth", "gender", "status", "note")
            for item in data["items"]:
                self.assertFalse({"id_number", "id_number_hash", "phone", "address"} & item.keys())
            expected = [["" if item[key] is None else str(item[key]) for key in fields] for item in data["items"]]
            self.assertEqual(rows, expected)
            return [item for item in data["items"] if item["household_code"] == "H-PL36"]

        voters = {item["full_name"]: item for item in report("CU_TRI")}
        self.assertEqual({name: item["age"] for name, item in voters.items()}, {"An, Bình": 18, "Dung": None, "Hà": 19})
        self.assertFalse(voters["An, Bình"]["needs_verification"])
        self.assertTrue(voters["Dung"]["needs_verification"])
        self.assertEqual(voters["Dung"]["date_of_birth"], "")
        self.assertIn("CẦN XÁC MINH", voters["Dung"]["note"])
        tomorrow = report("CU_TRI", reference_date="2026-06-16")
        self.assertIn(("Chi", 18), [(item["full_name"], item["age"]) for item in tomorrow])

        event = report("SU_KIEN_TIEM_PHONG", min_age=17, max_age=18)
        self.assertEqual({item["full_name"]: item["age"] for item in event}, {"An, Bình": 18, "Chi": 17, "Dung": None})
        self.assertIn("CẦN XÁC MINH", next(item["note"] for item in event if item["age"] is None))
        june = report("TAM_TRU_TAM_VANG", from_date="2026-06-01", to_date="2026-06-30")
        self.assertCountEqual([(item["status"], item["note"]) for item in june], [
            ("TAM_TRU", "Từ 01/05/2026 đến 01/06/2026"),
            ("TAM_VANG", "Từ 30/06/2026 đến 10/07/2026"),
        ])
        self.assertEqual(report("TAM_TRU_TAM_VANG", from_date="2026-06-02", to_date="2026-06-29"), [])
        one_day = report("TAM_TRU_TAM_VANG", from_date="2026-07-01", to_date="2026-07-01")
        self.assertEqual([item["status"] for item in one_day], ["TAM_VANG"])

        for route in ("/api/reports/admin", "/api/reports/export"):
            for invalid in (
                {"report_type": "CU_TRI", "reference_date": "2026-02-29"},
                {"report_type": "SU_KIEN_TIEM_PHONG", "min_age": 18, "max_age": 17},
                {"report_type": "TAM_TRU_TAM_VANG", "from_date": "2026-06-02", "to_date": "2026-06-01"},
            ):
                self.assertEqual(client.get(route, params={"kind": "ADMIN", **invalid}).status_code, 400)

        self._login(client, "thuquy")
        for kind in ("CU_TRI", "SU_KIEN_TIEM_PHONG", "TAM_TRU_TAM_VANG"):
            params = {"kind": "ADMIN", "report_type": kind}
            for route in ("/api/reports/admin", "/api/reports/export"):
                self.assertEqual(client.get(route, params=params).status_code, 403)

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
                self._check_residence_history(client)
                self._check_import_formats_and_rollback(client)
                self._check_admin_reports(client)

    def test_household_integrity_sqlite(self) -> None:
        self._run_rules("sqlite")

    def test_household_integrity_mysql(self) -> None:
        database = os.environ.get("BLUEMOON_TEST_HOUSEHOLD_MYSQL_DATABASE")
        if not database:
            self.skipTest("Cần đặt BLUEMOON_TEST_HOUSEHOLD_MYSQL_DATABASE trỏ đến schema thử trống.")
        self.assertTrue(database.startswith("bluemoon_test_"), "Chỉ dùng schema thử bluemoon_test_*.")
        self._run_rules("mysql", database)
