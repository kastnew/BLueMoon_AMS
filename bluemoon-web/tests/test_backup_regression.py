"""PL-23: kiểm thử gói sao lưu MySQL và luồng SQLite hiện có."""

import base64
import hashlib
import io
import json
import os
import shutil
import tempfile
import unittest
import zipfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from threading import Event
from unittest.mock import patch

from pymysql import OperationalError
from starlette.testclient import TestClient

from app.core.config import get_mysql_config
from app.db.database import db_session, open_mysql_connection
from app.main import app
from app.services import backup_restore, mysql_backup, system_service


class BackupRegressionTest(unittest.TestCase):
    def _login(self, client, user):
        response = client.post("/api/auth/login", json={"username": user, "password": "BlueMoon@2026"})
        self.assertEqual(response.status_code, 200, response.text)

    def _setup_backend(self, backend, database=""):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        self.uploads, self.backups = root / "uploads", root / "backups"
        environment = patch.dict(os.environ, {
            "BLUEMOON_DB_BACKEND": backend, "BLUEMOON_MYSQL_DATABASE": database,
            "BLUEMOON_DB_PATH": str(root / "test.db"), "BLUEMOON_UPLOAD_DIR": str(self.uploads),
            "BLUEMOON_BACKUP_DIR": str(self.backups), "BLUEMOON_SECRET_KEY": "test-backup-regression",
            "BLUEMOON_DISABLE_SCHEDULER": "1",
        })
        environment.start()
        self.addCleanup(environment.stop)
        if backend == "mysql":
            with db_session() as conn:
                self.assertEqual(conn.execute(
                    "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = DATABASE()",
                ).fetchone()[0], 0)

    def test_sqlite_backup_and_verify(self):
        self._setup_backend("sqlite")
        with TestClient(app) as admin:
            self._login(admin, "admin_bqt")
            response = admin.post("/api/backups", json={"type": "MANUAL"})
            self.assertEqual(response.status_code, 201, response.text)
            backup = response.json()["backup"]
            self.assertTrue(backup["file_name"].endswith(".db"))
            self.assertEqual(admin.post(f"/api/backups/{backup['id']}/verify").json()["backup"]["status"], "VERIFIED")
            download = admin.get(f"/api/backups/{backup['id']}/download")
            self.assertTrue(download.content.startswith(b"SQLite format 3\0"))

    def _write_ticket_attachment(self, maker, title, content):
        response = maker.post("/api/tickets", json={
            "type": "KHAC", "title": title, "content": "Chứng từ kiểm thử PL-23", "attachment_name": "phieu.pdf",
            "attachment_data_b64": base64.b64encode(content).decode("ascii"),
        })
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()["ticket"]

    def _take_backup(self, admin):
        response = admin.post("/api/backups", json={"type": "MANUAL"})
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()["backup"]

    def _write_after_b1(self, admin, maker):
        response = admin.post("/api/apartments", json={"apartment_number": "RESTORE-B1-LATE", "floor": 1, "area": "42"})
        self.assertEqual(response.status_code, 201, response.text)
        return self._write_ticket_attachment(maker, "PL30-after-B1", b"%PDF-1.4\nAfter backup")

    def _assert_at_b1(self, admin, before, after, evidence):
        self.assertEqual(admin.get(f"/api/tickets/{before['id']}").status_code, 200)
        response = admin.get(f"/api/tickets/{before['id']}/attachment")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(hashlib.sha256(response.content).digest(), hashlib.sha256(evidence).digest())
        self.assertEqual(admin.get(f"/api/tickets/{after['id']}").status_code, 404)
        self.assertEqual(admin.get("/api/apartments", params={"keyword": "RESTORE-B1-LATE"}).json()["total"], 0)
        invoices = admin.get("/api/invoices", params={"page_size": 1})
        self.assertEqual(invoices.status_code, 200, invoices.text)
        self.assertGreater(invoices.json()["total"], 0)

    def test_sqlite_restores_pair_and_blocks_writes(self):
        self._setup_backend("sqlite")
        with TestClient(app) as admin, TestClient(app) as maker:
            self._login(admin, "admin_bqt")
            self._login(maker, "cudan1201")
            evidence = b"%PDF-1.4\nSQLite B1"
            before = self._write_ticket_attachment(maker, "PL30-before-B1", evidence)
            backup = self._take_backup(admin)
            after = self._write_after_b1(admin, maker)
            path = f"/api/backups/{backup['id']}/restore"
            database = self.backups / backup["file_name"]
            companion = mysql_backup.sqlite_attachment_package(database)
            checksum = companion.with_suffix(companion.suffix + ".sha256")
            checksum_value = checksum.read_bytes()
            checksum.write_text("0" * 64, encoding="ascii")
            failed = admin.post(path)
            self.assertEqual(failed.status_code, 400, failed.text)
            self.assertEqual(admin.get(f"/api/tickets/{after['id']}/attachment").status_code, 200)
            checksum.write_bytes(checksum_value)

            real_copy = backup_restore._sqlite_copy

            def fail_after_switch(source, destination):
                real_copy(source, destination)
                if source.name == "restore.db":
                    raise OSError("test cutover failure")

            with patch.object(backup_restore, "_sqlite_copy", side_effect=fail_after_switch):
                failed = admin.post(path)
            self.assertEqual(failed.status_code, 400, failed.text)
            self.assertEqual(admin.get(f"/api/tickets/{after['id']}/attachment").status_code, 200)

            ready, release = Event(), Event()
            restore = system_service.restore_sqlite_pair

            def pause_restore(*args):
                ready.set()
                if not release.wait(10):
                    raise RuntimeError("test restore did not resume")
                return restore(*args)

            with patch.object(system_service, "restore_sqlite_pair", side_effect=pause_restore):
                with ThreadPoolExecutor(max_workers=1) as pool:
                    pending = pool.submit(admin.post, path)
                    try:
                        self.assertTrue(ready.wait(10))
                        self.assertEqual(maker.post("/api/tickets", json={}).status_code, 503)
                        self.assertEqual(maker.post(path).status_code, 409)
                    finally:
                        release.set()
                    response = pending.result(timeout=15)
            self.assertEqual(response.status_code, 200, response.text)
            self.assertTrue((self.backups / response.json()["safety_snapshot"]).is_file())
            safety = self.uploads.with_name(response.json()["safety_attachments"])
            self.assertTrue((safety / after["attachment_path"]).is_file())
            self._assert_at_b1(admin, before, after, evidence)
            self.assertFalse((self.uploads / after["attachment_path"]).exists())

    def test_mysql_restores_into_empty_target(self):
        source = os.environ.get("BLUEMOON_TEST_RESTORE_SOURCE_MYSQL_DATABASE")
        target = os.environ.get("BLUEMOON_TEST_RESTORE_MYSQL_DATABASE")
        user = os.environ.get("BLUEMOON_TEST_RESTORE_MYSQL_USER")
        if not source or not target or not user:
            self.skipTest("Cần hai schema MySQL thử và tài khoản riêng để chạy PL-30.")
        self.assertTrue(source.startswith("bluemoon_test_") and target.startswith("bluemoon_test_") and source != target)
        self._setup_backend("mysql", source)
        password = os.environ.get("BLUEMOON_TEST_RESTORE_MYSQL_PASSWORD", "")
        target_dir = self.uploads.with_name("restored-uploads")
        target_dir.mkdir()
        settings = {"BLUEMOON_MYSQL_RESTORE_DATABASE": target, "BLUEMOON_MYSQL_RESTORE_USER": user,
                    "BLUEMOON_MYSQL_RESTORE_PASSWORD": password, "BLUEMOON_MYSQL_RESTORE_UPLOAD_DIR": str(target_dir)}
        target_config = {**get_mysql_config(), "database": target, "user": user, "password": password}

        def assert_empty():
            with closing(open_mysql_connection(target_config)) as conn:
                self.assertFalse(conn.execute("SHOW TABLES").fetchall())
            self.assertEqual(list(target_dir.iterdir()), [])

        with patch.dict(os.environ, settings), TestClient(app) as admin, TestClient(app) as maker:
            self._login(admin, "admin_bqt")
            self._login(maker, "cudan1201")
            evidence = b"%PDF-1.4\nMySQL B1"
            before = self._write_ticket_attachment(maker, "PL30-before-B1", evidence)
            backup = self._take_backup(admin)
            after = self._write_after_b1(admin, maker)
            path = f"/api/backups/{backup['id']}/restore"
            assert_empty()

            package = self.backups / backup["file_name"]
            checksum = package.with_suffix(package.suffix + ".sha256")
            checksum_value = checksum.read_bytes()
            checksum.write_text("0" * 64, encoding="ascii")
            self.assertEqual(admin.post(path).status_code, 400)
            assert_empty()
            checksum.write_bytes(checksum_value)

            (target_dir / "existing.pdf").write_bytes(b"pre-existing")
            rejected = admin.post(path)
            self.assertEqual(rejected.status_code, 400, rejected.text)
            self.assertEqual((target_dir / "existing.pdf").read_bytes(), b"pre-existing")
            (target_dir / "existing.pdf").unlink()
            load = backup_restore.load_mysql_dump

            def fail_after_import(*args):
                load(*args)
                raise mysql_backup.BackupPackageError("test interruption after load")

            with patch.object(backup_restore, "load_mysql_dump", side_effect=fail_after_import):
                self.assertEqual(admin.post(path).status_code, 400)
            assert_empty()

            restored = admin.post(path)
            self.assertEqual(restored.status_code, 200, restored.text)
            self.assertEqual(restored.json()["target_database"], target)
            self.assertEqual(admin.get(f"/api/tickets/{after['id']}/attachment").status_code, 200)

        with patch.dict(os.environ, {"BLUEMOON_MYSQL_DATABASE": target, "BLUEMOON_MYSQL_USER": user,
                                     "BLUEMOON_MYSQL_PASSWORD": password, "BLUEMOON_UPLOAD_DIR": str(target_dir)}):
            with TestClient(app) as recovered:
                self._login(recovered, "admin_bqt")
                self._assert_at_b1(recovered, before, after, evidence)
                self.assertFalse((target_dir / after["attachment_path"]).exists())

    def _verify_rejects_damage(self, admin, backup, normal_contents, member):
        path = self.backups / backup["file_name"]
        for defect in ("missing", "checksum"):
            with self.subTest(defect=defect):
                with zipfile.ZipFile(path, "w") as edited:
                    for name, content in normal_contents.items():
                        if name == member and defect == "missing":
                            continue
                        edited.writestr(name, b"changed" if name == member else content)
                # Keep the outer checksum valid so verification must inspect the manifest.
                path.with_suffix(path.suffix + ".sha256").write_text(hashlib.sha256(path.read_bytes()).hexdigest(), encoding="ascii")
                result = admin.post(f"/api/backups/{backup['id']}/verify")
                self.assertEqual(result.json()["backup"]["status"], "CORRUPTED")
                self.assertEqual(admin.get(f"/api/backups/{backup['id']}/download").status_code, 400)

    def test_mysql_package_and_failure_status(self):
        database = os.environ.get("BLUEMOON_TEST_BACKUP_MYSQL_DATABASE")
        if not database:
            self.skipTest("Cần schema MySQL thử trống BLUEMOON_TEST_BACKUP_MYSQL_DATABASE.")
        self.assertTrue(database.startswith("bluemoon_test_"))
        self._setup_backend("mysql", database)
        with TestClient(app) as admin, TestClient(app) as maker:
            self._login(admin, "admin_bqt")
            self._login(maker, "cudan1201")
            document = b"%PDF-1.4\nBEFORE B1"
            ticket = self._write_ticket_attachment(maker, "PL23-before-B1", document)
            (self.uploads / "orphan.pdf").write_bytes(b"unreferenced")
            member = "attachments/" + ticket["attachment_path"]
            dump = mysql_backup._dump_mysql

            def competing_write():
                with db_session() as conn:
                    conn.execute("SET SESSION lock_wait_timeout = 1")
                    conn.execute("UPDATE tickets SET attachment_path = NULL WHERE id = ?", (ticket["id"],))

            def dump_while_checking_lock(path):
                with ThreadPoolExecutor(max_workers=1) as executor:
                    job = executor.submit(competing_write)
                    with self.assertRaises(OperationalError) as blocked:
                        job.result(timeout=8)
                    self.assertEqual(blocked.exception.args[0], 1205)
                dump(path)

            with patch.object(mysql_backup, "_dump_mysql", side_effect=dump_while_checking_lock):
                response = admin.post("/api/backups", json={"type": "MANUAL"})
            self.assertEqual(response.status_code, 201, response.text)
            backup = response.json()["backup"]
            self.assertEqual(backup["status"], "VERIFIED")
            self._write_ticket_attachment(maker, "PL23-after-B1", b"%PDF-1.4\nAFTER B1")
            self.assertEqual(admin.post(f"/api/backups/{backup['id']}/verify").json()["backup"]["status"], "VERIFIED")
            downloaded = admin.get(f"/api/backups/{backup['id']}/download")
            self.assertEqual(downloaded.status_code, 200, downloaded.text if downloaded.status_code != 200 else "")
            with zipfile.ZipFile(io.BytesIO(downloaded.content)) as archive:
                self.assertEqual(set(archive.namelist()), {"manifest.json", "database.sql", member})
                contents = {name: archive.read(name) for name in archive.namelist()}
            manifest = json.loads(contents["manifest.json"])
            self.assertEqual(manifest["backend"], "mysql")
            self.assertEqual(contents[member], document)
            self.assertEqual(manifest["sha256"][member], hashlib.sha256(document).hexdigest())
            self.assertIn(b"PL23-before-B1", contents["database.sql"])
            self.assertIn(ticket["attachment_path"].encode("ascii"), contents["database.sql"])
            self.assertNotIn(b"PL23-after-B1", contents["database.sql"])
            self.assertEqual(admin.post(f"/api/backups/{backup['id']}/restore").status_code, 400)
            self._verify_rejects_damage(admin, backup, contents, member)

            (self.uploads / ticket["attachment_path"]).unlink()
            missing = admin.post("/api/backups", json={"type": "MANUAL"})
            self.assertEqual(missing.status_code, 500, missing.text)
            self.assertEqual(missing.json()["backup"]["status"], "FAILED")

            with patch.dict(os.environ, {"BLUEMOON_MYSQLDUMP": str(self.backups / "missing-dump.exe")}):
                failure = admin.post("/api/backups", json={"type": "MANUAL"})
            self.assertEqual(failure.status_code, 500, failure.text)
            failed = failure.json()["backup"]
            self.assertEqual(failed["status"], "FAILED")
            self.assertFalse((self.backups / failed["file_name"]).exists())
            self.assertEqual(admin.get("/api/backups").json()["items"][0]["status"], "FAILED")
            with db_session() as conn:
                self.assertEqual(conn.execute(
                    "SELECT COUNT(*) FROM audit_logs WHERE action = 'DB_BACKUP_FAIL' AND target = ?",
                    (f"backup:{failed['file_name']}",),
                ).fetchone()[0], 1)


class ScheduledBackupSingleLeaderTest(unittest.TestCase):
    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp(prefix="bluemoon_sched_"))
        self.backups = self.temp_dir / "backups"
        self.uploads = self.temp_dir / "uploads"
        self.backups.mkdir(parents=True)
        self.uploads.mkdir(parents=True)
        self.db_path = self.temp_dir / "sched.db"
        self.env = {
            "BLUEMOON_DB_BACKEND": "sqlite",
            "BLUEMOON_DB_PATH": str(self.db_path),
            "BLUEMOON_BACKUP_DIR": str(self.backups),
            "BLUEMOON_UPLOAD_DIR": str(self.uploads),
            "BLUEMOON_SECRET_KEY": "test-secret-pl35",
        }
        self.patcher = patch.dict(os.environ, self.env)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)
        self.addCleanup(shutil.rmtree, self.temp_dir, True)
        from app.db.database import init_db
        init_db(seed_data=True, db_path=self.db_path)

    def test_single_leader_prevents_duplicate_scheduled_backups_and_tracks_rpo(self):
        from app.services import system_service

        # Khi file lock đang tồn tại (tiến trình khác đang sao lưu), lượt gọi thứ 2 bỏ qua
        lock_file = self.backups / ".scheduled_backup.lock"
        lock_file.write_text("99999 2026-12-21T00:00:00+00:00", encoding="utf-8")
        self.assertIsNone(system_service.run_scheduled_backup_if_due(24))
        lock_file.unlink()

        # Hai luồng gọi đồng thời khi chưa có backup -> chỉ tạo đúng 1 gói AUTO
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: system_service.run_scheduled_backup_if_due(24), range(2)))
        created = [r for r in results if r is not None]
        self.assertEqual(len(created), 1)
        self.assertEqual(created[0]["status"], "VERIFIED")
        self.assertFalse(lock_file.exists())

        rpo = system_service.get_backup_rpo_status(24)
        self.assertTrue(rpo["rpo_ok"])
        self.assertIsNotNone(rpo["age_hours"])
        self.assertLessEqual(rpo["age_hours"], 24)

    def test_scheduled_backup_failure_logs_utc_and_records_alert(self):
        from app.db.database import db_session
        from app.services import system_service

        with (
            patch.object(system_service, "create_backup", side_effect=RuntimeError("disk full")),
            self.assertLogs("bluemoon.backup", level="ERROR") as logs,
        ):
            res = system_service.run_scheduled_backup_if_due(24)

        self.assertIsNone(res)
        self.assertTrue(any("disk full" in line and "T" in line for line in logs.output))
        with db_session() as conn:
            row = conn.execute(
                "SELECT action, target, result, is_alert FROM audit_logs WHERE action = 'DB_BACKUP_FAIL' ORDER BY id DESC LIMIT 1"
            ).fetchone()
        self.assertIsNotNone(row)
        self.assertEqual(row["target"], "backup:AUTO")
        self.assertEqual(int(row["is_alert"]), 1)
        self.assertIn("disk full", row["result"])

    def test_scheduler_retries_after_cannot_write_file_lock(self):
        from app.services import system_service

        lock_file = self.backups / ".scheduled_backup.lock"
        backup_dir_as_file = self.temp_dir / "blocked"
        backup_dir_as_file.touch()
        with (
            patch.dict(os.environ, {"BLUEMOON_BACKUP_DIR": str(backup_dir_as_file)}),
            self.assertLogs("bluemoon.backup", level="ERROR"),
        ):
            self.assertIsNone(system_service.run_scheduled_backup_if_due())
        with (
            patch.object(system_service.os, "write", side_effect=OSError("disk full")),
            self.assertLogs("bluemoon.backup", level="ERROR"),
        ):
            self.assertIsNone(system_service.run_scheduled_backup_if_due())
        self.assertFalse(lock_file.exists())
        result = system_service.run_scheduled_backup_if_due()
        self.assertEqual(result["status"], "VERIFIED")
        self.assertFalse(lock_file.exists())
