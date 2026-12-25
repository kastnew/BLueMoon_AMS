"""Khởi tạo ứng dụng Starlette ASGI, bộ lập lịch sao lưu hằng ngày và định tuyến API + Frontend SPA."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import AsyncIterator

from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from app.api import (
    auth_routes,
    billing_routes,
    household_routes,
    notification_routes,
    report_routes,
    service_fee_routes,
    system_routes,
    ticket_routes,
)
from app.core.config import STATIC_DIR
from app.core.restore_gate import RestoreGateMiddleware, restore_gate
from app.db.database import init_db
from app.services.system_service import log_action_safe, run_scheduled_backup_if_due

logger = logging.getLogger("bluemoon.scheduler")
BACKUP_CHECK_INTERVAL_SECONDS = 6 * 60 * 60  # Kiểm tra bản sao đến hạn mỗi 6 giờ khi ứng dụng chạy.


def _run_scheduled_backup() -> None:
    if restore_gate.enter():
        try:
            run_scheduled_backup_if_due(24)
        finally:
            restore_gate.leave()


async def _daily_backup_loop() -> None:
    while True:
        try:
            await asyncio.to_thread(_run_scheduled_backup)
        except Exception as exc:
            utc_ts = datetime.now(timezone.utc).isoformat()
            logger.exception("[%s] Vòng lặp sao lưu tự động gặp ngoại lệ: %s", utc_ts, exc)
            await asyncio.to_thread(
                log_action_safe,
                None,
                "DB_BACKUP_FAIL",
                "backup:SCHEDULER",
                f"[{utc_ts}] {str(exc)[:170]}",
                is_alert=True,
            )
        await asyncio.sleep(BACKUP_CHECK_INTERVAL_SECONDS)


@asynccontextmanager
async def lifespan(_app: Starlette) -> AsyncIterator[None]:
    init_db(seed_data=True)
    scheduler_task: asyncio.Task[None] | None = None
    if os.environ.get("BLUEMOON_DISABLE_SCHEDULER", "").strip() not in ("1", "true", "TRUE"):
        scheduler_task = asyncio.create_task(_daily_backup_loop())
    try:
        yield
    finally:
        if scheduler_task is not None:
            scheduler_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await scheduler_task


FAVICON_SVG = (
    "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'>"
    "<rect width='64' height='64' rx='14' fill='#0f2342'/>"
    "<text x='50%' y='54%' dominant-baseline='middle' text-anchor='middle' "
    "fill='#ffffff' font-family='Arial,sans-serif' font-weight='700' font-size='28'>BM</text>"
    "</svg>"
)


async def health_check(_request: Request) -> JSONResponse:
    return JSONResponse({"status": "ok", "app": "BlueMoon AMS v2.0"})


async def serve_favicon(_request: Request) -> Response:
    return Response(
        FAVICON_SVG,
        media_type="image/svg+xml",
        headers={"Cache-Control": "public, max-age=86400"},
    )


async def serve_spa(_request: Request) -> FileResponse:
    return FileResponse(str(STATIC_DIR / "index.html"))


routes = [
    Route("/api/health", health_check, methods=["GET"]),
    Route("/favicon.ico", serve_favicon, methods=["GET"]),
    *auth_routes.routes,
    *household_routes.routes,
    *ticket_routes.routes,
    *billing_routes.routes,
    *report_routes.routes,
    *service_fee_routes.routes,
    *notification_routes.routes,
    *system_routes.routes,
    Mount("/static", app=StaticFiles(directory=str(STATIC_DIR)), name="static"),
    Route("/", serve_spa, methods=["GET"]),
]

app = Starlette(debug=False, routes=routes, lifespan=lifespan, middleware=[Middleware(RestoreGateMiddleware)])
