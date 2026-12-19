"""Kiểm thử cấu hình bảo mật TLS MySQL & HTTPS cho hồ sơ staging/production (PL-21)."""

from __future__ import annotations

import os
import ssl
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))


class StagingTlsProfileTest(unittest.TestCase):
    def test_staging_forces_mysql_ssl_verification(self) -> None:
        from app.core.config import get_mysql_config
        from app.db.database import build_mysql_ssl_context

        with patch.dict(
            os.environ,
            {
                "BLUEMOON_APP_PROFILE": "staging",
                "BLUEMOON_MYSQL_SSL": "1",
                "BLUEMOON_MYSQL_SSL_VERIFY": "0",
                "BLUEMOON_MYSQL_SSL_CA": "",
            },
            clear=False,
        ):
            cfg = get_mysql_config()
            self.assertTrue(cfg["ssl_verify"])
            with self.assertRaises(RuntimeError):
                build_mysql_ssl_context(cfg)

    def test_staging_rejects_disabled_mysql_ssl(self) -> None:
        from app.core.config import get_mysql_config
        from app.db.database import build_mysql_ssl_context

        with patch.dict(
            os.environ,
            {
                "BLUEMOON_APP_PROFILE": "staging",
                "BLUEMOON_MYSQL_SSL": "0",
            },
            clear=False,
        ):
            cfg = get_mysql_config()
            with self.assertRaises(RuntimeError):
                build_mysql_ssl_context(cfg)

    def test_staging_rejects_missing_ca_file(self) -> None:
        from app.core.config import get_mysql_config
        from app.db.database import build_mysql_ssl_context

        with patch.dict(
            os.environ,
            {
                "BLUEMOON_APP_PROFILE": "staging",
                "BLUEMOON_MYSQL_SSL": "1",
                "BLUEMOON_MYSQL_SSL_CA": str(BASE_DIR / "deploy" / "certs" / "missing-ca.pem"),
            },
            clear=False,
        ):
            cfg = get_mysql_config()
            with self.assertRaises(FileNotFoundError):
                build_mysql_ssl_context(cfg)

    def test_dev_allows_unverified_or_disabled_ssl_for_local_fallback(self) -> None:
        from app.core.config import get_mysql_config
        from app.db.database import build_mysql_ssl_context

        with patch.dict(
            os.environ,
            {
                "BLUEMOON_APP_PROFILE": "dev",
                "BLUEMOON_MYSQL_SSL": "0",
            },
            clear=False,
        ):
            self.assertIsNone(build_mysql_ssl_context(get_mysql_config()))

        with patch.dict(
            os.environ,
            {
                "BLUEMOON_APP_PROFILE": "dev",
                "BLUEMOON_MYSQL_SSL": "1",
                "BLUEMOON_MYSQL_SSL_VERIFY": "0",
                "BLUEMOON_MYSQL_SSL_CA": "",
            },
            clear=False,
        ):
            ctx = build_mysql_ssl_context(get_mysql_config())
            self.assertIsNotNone(ctx)
            self.assertEqual(ctx.verify_mode, ssl.CERT_NONE)


if __name__ == "__main__":
    unittest.main()
