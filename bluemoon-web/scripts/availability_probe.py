"""Demo/Staging availability probe theo đặc tả TC-28 (NFR-06).

Kiểm tra định kỳ hai endpoint:
1. GET /api/health
2. GET /api/invoices (có đăng nhập và duy trì phiên qua cookie)

Mỗi mẫu đạt khi cả hai yêu cầu đều trả HTTP 200 với dữ liệu hợp lệ trong thời hạn
tối đa 10 giây/yêu cầu và được ghi log theo mốc thời gian UTC (JSON Lines).
"""

from __future__ import annotations

import argparse
import http.cookiejar
import json
import os
import ssl
import sys
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


DEFAULT_LOG_FILE = str(Path(__file__).resolve().parent.parent / "data" / "availability_probe.jsonl")


@dataclass
class ProbeSample:
    """Một mẫu đo khả dụng tại thời điểm UTC."""

    timestamp_utc: str
    base_url: str
    ok: bool
    health_status: int | None
    health_ms: float | None
    invoices_status: int | None
    invoices_ms: float | None
    invoices_count: int | None
    error: str | None = None


def _build_ssl_context(ca_bundle: str | None) -> ssl.SSLContext | None:
    if ca_bundle:
        return ssl.create_default_context(cafile=ca_bundle)
    return None


def _build_opener(ca_bundle: str | None) -> tuple[urllib.request.OpenerDirector, http.cookiejar.CookieJar]:
    jar = http.cookiejar.CookieJar()
    handlers: list[urllib.request.BaseHandler] = [urllib.request.HTTPCookieProcessor(jar)]
    ssl_ctx = _build_ssl_context(ca_bundle)
    if ssl_ctx is not None:
        handlers.append(urllib.request.HTTPSHandler(context=ssl_ctx))
    return urllib.request.build_opener(*handlers), jar


def _request_json(
    opener: urllib.request.OpenerDirector,
    method: str,
    url: str,
    timeout: float,
    payload: dict[str, Any] | None = None,
) -> tuple[int, dict[str, Any], float]:
    body: bytes | None = None
    headers = {"Accept": "application/json"}
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"

    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    start = time.perf_counter()
    try:
        with opener.open(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
            data = json.loads(raw) if raw else {}
            if not isinstance(data, dict):
                raise ValueError("Phản hồi JSON không phải đối tượng dict")
            return resp.status, data, elapsed_ms
    except urllib.error.HTTPError as exc:
        elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            data = json.loads(raw) if raw else {}
        except ValueError:
            data = {"raw": raw}
        if not isinstance(data, dict):
            data = {"raw": raw}
        return exc.code, data, elapsed_ms


def _login(
    opener: urllib.request.OpenerDirector,
    base_url: str,
    username: str,
    password: str,
    timeout: float,
) -> None:
    status, data, _ = _request_json(
        opener,
        "POST",
        f"{base_url}/api/auth/login",
        timeout=timeout,
        payload={"username": username, "password": password},
    )
    if status != 200 or "user" not in data:
        detail = data.get("error") or data.get("detail") or f"HTTP {status}"
        raise RuntimeError(f"Đăng nhập probe thất bại: {detail}")


def run_single_probe(
    opener: urllib.request.OpenerDirector,
    base_url: str,
    username: str,
    password: str,
    timeout: float,
    has_session: bool,
) -> tuple[ProbeSample, bool]:
    """Thực hiện một chu kỳ đo health + invoices và trả về (mẫu, trạng_thái_phiên)."""
    now_utc = datetime.now(timezone.utc).isoformat()
    health_status: int | None = None
    health_ms: float | None = None
    invoices_status: int | None = None
    invoices_ms: float | None = None
    invoices_count: int | None = None

    try:
        health_status, health_data, health_ms = _request_json(
            opener, "GET", f"{base_url}/api/health", timeout=timeout
        )
        if health_status != 200 or health_data.get("status") != "ok":
            raise RuntimeError(f"/api/health trả HTTP {health_status}: {health_data}")

        if not has_session:
            _login(opener, base_url, username, password, timeout)
            has_session = True

        invoices_status, inv_data, invoices_ms = _request_json(
            opener, "GET", f"{base_url}/api/invoices?page=1&page_size=5", timeout=timeout
        )
        if invoices_status == 401:
            _login(opener, base_url, username, password, timeout)
            has_session = True
            invoices_status, inv_data, invoices_ms = _request_json(
                opener, "GET", f"{base_url}/api/invoices?page=1&page_size=5", timeout=timeout
            )

        items = inv_data.get("items")
        if invoices_status != 200 or not isinstance(items, list):
            raise RuntimeError(f"/api/invoices trả HTTP {invoices_status}: {inv_data}")

        invoices_count = len(items)
        sample = ProbeSample(
            timestamp_utc=now_utc,
            base_url=base_url,
            ok=True,
            health_status=health_status,
            health_ms=health_ms,
            invoices_status=invoices_status,
            invoices_ms=invoices_ms,
            invoices_count=invoices_count,
        )
        return sample, has_session
    except Exception as exc:
        sample = ProbeSample(
            timestamp_utc=now_utc,
            base_url=base_url,
            ok=False,
            health_status=health_status,
            health_ms=health_ms,
            invoices_status=invoices_status,
            invoices_ms=invoices_ms,
            invoices_count=invoices_count,
            error=str(exc),
        )
        return sample, has_session


def _append_sample(log_path: Path, sample: ProbeSample) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(asdict(sample), ensure_ascii=False) + "\n")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="BlueMoon AMS availability probe (TC-28 / NFR-06)"
    )
    parser.add_argument(
        "--base-url",
        default=os.environ.get("PROBE_BASE_URL", "http://127.0.0.1:8000"),
        help="URL máy chủ Web (mặc định: http://127.0.0.1:8000)",
    )
    parser.add_argument(
        "--username",
        default=os.environ.get("PROBE_USERNAME", "admin_bqt"),
        help="Tài khoản dùng để kiểm tra /api/invoices",
    )
    parser.add_argument(
        "--password",
        default=os.environ.get("PROBE_PASSWORD", "BlueMoon@2026"),
        help="Mật khẩu tài khoản kiểm tra",
    )
    parser.add_argument(
        "--ca-bundle",
        default=os.environ.get("PROBE_CA_BUNDLE") or None,
        help="Đường dẫn tệp CA certificate (.pem/.crt) khi dùng HTTPS nội bộ (vd: mkcert)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=float(os.environ.get("PROBE_TIMEOUT_SEC", "10.0")),
        help="Thời hạn tối đa mỗi yêu cầu tính bằng giây (mặc định: 10.0)",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=float(os.environ.get("PROBE_INTERVAL_SEC", "60.0")),
        help="Chu kỳ lấy mẫu tính bằng giây (mặc định: 60.0)",
    )
    parser.add_argument(
        "--count",
        type=int,
        default=int(os.environ.get("PROBE_COUNT", "0")),
        help="Số mẫu cần chạy (0 = chạy liên tục)",
    )
    parser.add_argument(
        "--log-file",
        default=os.environ.get("PROBE_LOG_FILE", DEFAULT_LOG_FILE),
        help="Đường dẫn file log JSONL (mặc định: bluemoon-web/data/availability_probe.jsonl)",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Thoát với mã lỗi 1 nếu có bất kỳ mẫu nào thất bại",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    base_url = args.base_url.rstrip("/")
    log_path = Path(args.log_file)
    opener, _ = _build_opener(args.ca_bundle)
    has_session = False

    total = 0
    passed = 0

    try:
        while True:
            cycle_start = time.monotonic()
            sample, has_session = run_single_probe(
                opener=opener,
                base_url=base_url,
                username=args.username,
                password=args.password,
                timeout=args.timeout,
                has_session=has_session,
            )
            _append_sample(log_path, sample)
            total += 1
            if sample.ok:
                passed += 1
                print(
                    f"[{sample.timestamp_utc}] PASS "
                    f"health={sample.health_ms}ms invoices={sample.invoices_ms}ms "
                    f"(items={sample.invoices_count})"
                )
            else:
                print(
                    f"[{sample.timestamp_utc}] FAIL error={sample.error}",
                    file=sys.stderr,
                )

            if args.count > 0 and total >= args.count:
                break

            sleep_for = max(0.0, args.interval - (time.monotonic() - cycle_start))
            if sleep_for > 0:
                time.sleep(sleep_for)
    except KeyboardInterrupt:
        print("\nĐã dừng probe theo yêu cầu người dùng.")

    pct = (passed / total * 100.0) if total else 0.0
    print(f"Tổng kết: {passed}/{total} mẫu đạt ({pct:.2f}%). Log: {log_path}")
    if args.strict and passed < total:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
