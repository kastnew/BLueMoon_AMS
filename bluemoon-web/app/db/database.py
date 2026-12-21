"""Quản lý kết nối CSDL (SQLite mặc định & MySQL Server qua TLS), giao dịch nguyên tử (Transaction) và khởi tạo lược đồ."""

from __future__ import annotations

import sqlite3
import ssl
from contextlib import contextmanager
from datetime import date, datetime
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from typing import Any, Iterator

import pymysql

from app.core.config import (
    SCHEMA_MYSQL_PATH,
    SCHEMA_PATH,
    get_app_profile,
    get_db_backend,
    get_db_path,
    get_mysql_config,
)


def _sqlite_value(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat(sep=" ")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return format(value, "f")
    return value


class _MySQLRow:
    """Hỗ trợ chỉ số, tên cột và dict(row) như sqlite3.Row."""

    def __init__(self, columns: tuple[str, ...], values: tuple[Any, ...]) -> None:
        self._columns = columns
        self._values = tuple(_sqlite_value(value) for value in values)

    def __getitem__(self, key: int | slice | str) -> Any:
        if isinstance(key, str):
            for index, name in enumerate(self._columns):
                if name == key or name.lower() == key.lower():
                    return self._values[index]
            raise IndexError("No item with that key")
        return self._values[key]

    def __iter__(self) -> Iterator[Any]:
        return iter(self._values)

    def __len__(self) -> int:
        return len(self._values)

    def keys(self) -> tuple[str, ...]:
        return self._columns


class _MySQLCursorWrapper:
    """Adapter giúp cursor PyMySQL tương thích giao diện sqlite3.Cursor."""

    def __init__(self, cursor: Any) -> None:
        self._cur = cursor
        self._columns = tuple(column[0] for column in cursor.description or ())

    @property
    def lastrowid(self) -> int:
        return int(self._cur.lastrowid or 0)

    @property
    def rowcount(self) -> int:
        return int(self._cur.rowcount)

    def fetchone(self) -> _MySQLRow | None:
        row = self._cur.fetchone()
        return _MySQLRow(self._columns, row) if row is not None else None

    def fetchall(self) -> list[_MySQLRow]:
        return [_MySQLRow(self._columns, row) for row in self._cur.fetchall()]


class MySQLConnectionAdapter:
    """Adapter kết nối MySQL (PyMySQL + TLS) tương thích phương thức execute() của sqlite3."""

    def __init__(self, raw_conn: Any) -> None:
        self._conn = raw_conn
        self.in_transaction = False

    def execute(self, sql: str, params: Any = ()) -> _MySQLCursorWrapper:
        converted = sql.replace("?", "%s")
        cur = self._conn.cursor()
        cur.execute(converted, tuple(params) if params is not None else ())
        return _MySQLCursorWrapper(cur)

    def executemany(self, sql: str, params: Any) -> _MySQLCursorWrapper:
        cur = self._conn.cursor()
        cur.executemany(sql.replace("?", "%s"), params)
        return _MySQLCursorWrapper(cur)

    def begin(self) -> None:
        self._conn.begin()
        self.in_transaction = True

    def commit(self) -> None:
        self._conn.commit()
        self.in_transaction = False

    def rollback(self) -> None:
        self._conn.rollback()
        self.in_transaction = False

    def close(self) -> None:
        self._conn.close()


def build_mysql_ssl_context(cfg: dict[str, object]) -> ssl.SSLContext | None:
    """Tạo SSLContext cho kết nối MySQL; hồ sơ staging/production bắt buộc xác minh CA/hostname."""
    profile = get_app_profile()
    if not cfg.get("ssl_enabled"):
        if profile in ("staging", "production"):
            raise RuntimeError(
                "Hồ sơ staging/production bắt buộc bật TLS cho kết nối MySQL (BLUEMOON_MYSQL_SSL=1)."
            )
        return None

    ssl_ca = cfg.get("ssl_ca")
    if ssl_ca:
        ca_path = Path(str(ssl_ca))
        if not ca_path.is_file():
            raise FileNotFoundError(f"Không tìm thấy tệp chứng thư CA MySQL: {ca_path}")

    if cfg.get("ssl_verify", True):
        if profile in ("staging", "production") and not ssl_ca:
            raise RuntimeError(
                "Hồ sơ staging/production bắt buộc cung cấp BLUEMOON_MYSQL_SSL_CA để xác minh máy chủ MySQL."
            )
        ssl_ctx = ssl.create_default_context(cafile=str(ssl_ca) if ssl_ca else None)
        ssl_ctx.verify_mode = ssl.CERT_REQUIRED
        ssl_ctx.check_hostname = bool(cfg.get("ssl_check_hostname", True))
        ssl_ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        return ssl_ctx

    ssl_ctx = ssl.create_default_context()
    ssl_ctx.check_hostname = False
    ssl_ctx.verify_mode = ssl.CERT_NONE
    return ssl_ctx


def open_mysql_connection(cfg: dict[str, object] | None = None) -> MySQLConnectionAdapter:
    cfg = cfg if cfg is not None else get_mysql_config()
    kwargs: dict[str, Any] = {
        "host": cfg["host"],
        "port": cfg["port"],
        "user": cfg["user"],
        "password": cfg["password"],
        "database": cfg["database"],
        "charset": "utf8mb4",
        "autocommit": True,
        "connect_timeout": 10,
    }
    ssl_ctx = build_mysql_ssl_context(cfg)
    if ssl_ctx is not None:
        kwargs["ssl"] = ssl_ctx

    return MySQLConnectionAdapter(pymysql.connect(**kwargs))


def get_connection(db_path: Path | None = None) -> Any:
    if db_path is None and get_db_backend() == "mysql":
        return open_mysql_connection()
    target = db_path or get_db_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), timeout=15.0, isolation_level=None, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA busy_timeout = 5000;")
    return conn


@contextmanager
def db_session(db_path: Path | None = None) -> Iterator[Any]:
    """Context manager mở và đóng kết nối đọc/ghi an toàn."""
    conn = get_connection(db_path)
    try:
        yield conn
    finally:
        conn.close()


@contextmanager
def transaction(
    conn: Any = None, *, read_only: bool = False, consistent_snapshot: bool = False,
) -> Iterator[Any]:
    """Rollback khi có lỗi và dùng cùng ảnh chụp cho các lượt đọc khi được yêu cầu."""
    own_conn = conn is None
    active = conn if conn is not None else get_connection()
    is_mysql = isinstance(active, MySQLConnectionAdapter)
    in_nested = active.in_transaction
    try:
        if not in_nested:
            if is_mysql:
                if read_only or consistent_snapshot:
                    active.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
                active.begin()
            else:
                active.execute("BEGIN;" if read_only else "BEGIN IMMEDIATE;")
        yield active
        if not in_nested:
            if is_mysql:
                active.commit()
            else:
                active.execute("COMMIT;")
    except Exception:
        if not in_nested and active.in_transaction:
            if is_mysql:
                active.rollback()
            else:
                active.execute("ROLLBACK;")
        raise
    finally:
        if own_conn:
            active.close()


def _apply_sqlite_migrations(conn: sqlite3.Connection) -> None:
    """Tự động bổ sung các cột mới cho tệp SQLite cũ mà không làm mất dữ liệu."""
    migrations = [
        ("residents", "id_number_hash", "TEXT NULL"),
        ("users", "token_version", "INTEGER NOT NULL DEFAULT 1"),
        ("residence_records", "address", "TEXT NULL"),
        ("residence_records", "status", "TEXT NOT NULL DEFAULT 'ACTIVE'"),
        ("tickets", "attachment_name", "TEXT NULL"),
        ("tickets", "attachment_path", "TEXT NULL"),
        ("invoices", "unit_price", "TEXT NOT NULL DEFAULT '0.00'"),
        ("notifications", "effective_from", "TEXT NULL"),
        ("notifications", "effective_to", "TEXT NULL"),
    ]
    for table, col, ddl in migrations:
        existing_cols = {row[1] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
        if col not in existing_cols:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")
    conn.execute(
        "CREATE TABLE IF NOT EXISTS revoked_sessions (jti TEXT PRIMARY KEY, revoked_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')))"
    )
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_res_id_hash_uq ON residents(id_number_hash)")


def backfill_fee_category_prices(conn: Any) -> None:
    """Tạo mốc giá ban đầu cho khoản phí bắt buộc chưa có lịch sử."""
    conn.execute(
        """
        INSERT INTO fee_category_prices (fee_category_id, unit_price, start_date, end_date)
        SELECT fc.id, fc.unit_price, fc.start_date, fc.end_date
        FROM fee_categories fc
        WHERE fc.type = 'BAT_BUOC_DIEN_TICH'
          AND NOT EXISTS (
              SELECT 1 FROM fee_category_prices p WHERE p.fee_category_id = fc.id
          )
        """
    )


def _apply_mysql_payment_reference_index(conn: MySQLConnectionAdapter) -> None:
    index = conn.execute(
        """
        SELECT 1 FROM information_schema.statistics
        WHERE table_schema = DATABASE() AND table_name = 'payments'
          AND index_name = 'uq_payments_active_reference'
        """
    ).fetchone()
    if index is not None:
        return
    try:
        conn.execute(
            """
            ALTER TABLE payments ADD UNIQUE INDEX uq_payments_active_reference ((
                CASE WHEN status IN ('PENDING_RECONCILIATION', 'CONFIRMED')
                          AND TRIM(reference_code) <> ''
                     THEN UPPER(TRIM(reference_code))
                END
            ))
            """
        )
    except pymysql.IntegrityError as exc:
        if exc.args[0] != 1062:
            raise
        raise RuntimeError("Cần đối soát dữ liệu chuyển khoản trùng trước khi nâng cấp CSDL.") from None


def init_db(seed_data: bool = True, db_path: Path | None = None) -> None:
    if db_path is None and get_db_backend() == "mysql":
        schema_sql = SCHEMA_MYSQL_PATH.read_text(encoding="utf-8")
        database = str(get_mysql_config()["database"])
        lock_name = "bluemoon:init:" + sha256(database.encode()).hexdigest()[:48]
        with db_session() as conn:
            if conn.execute("SELECT GET_LOCK(?, 60)", (lock_name,)).fetchone()[0] != 1:
                raise RuntimeError("Không lấy được khóa khởi tạo MySQL.")
            # MySQL giải phóng khóa khi db_session đóng kết nối.
            for statement in schema_sql.split(";"):
                if statement.strip():
                    conn.execute(statement)
            _apply_mysql_payment_reference_index(conn)
            with transaction(conn):
                backfill_fee_category_prices(conn)
                if seed_data:
                    count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
                    if count == 0:
                        from app.db.seed import seed_database

                        seed_database(conn)
        return

    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with db_session(db_path) as conn:
        try:
            conn.executescript(schema_sql)
        except sqlite3.IntegrityError as exc:
            if "uq_payments_active_reference" not in str(exc):
                raise
            raise RuntimeError("Cần đối soát dữ liệu chuyển khoản trùng trước khi nâng cấp CSDL.") from None
        _apply_sqlite_migrations(conn)
        # Bật WAL mode cho hiệu năng đọc/ghi đồng thời (NFR-01)
        conn.execute("PRAGMA journal_mode = WAL;")
        with transaction(conn):
            backfill_fee_category_prices(conn)
        if seed_data:
            count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            if count == 0:
                from app.db.seed import seed_database

                seed_database(conn)
