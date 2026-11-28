"""Khởi tạo ứng dụng Starlette ASGI và định tuyến API + Frontend SPA."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator

from starlette.applications import Starlette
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
    system_routes,
    ticket_routes,
)
from app.core.config import STATIC_DIR
from app.db.database import init_db


@asynccontextmanager
async def lifespan(_app: Starlette) -> AsyncIterator[None]:
    init_db(seed_data=True)
    yield


FAVICON_SVG = (
    "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'>"
    "<rect width='64' height='64' rx='14' fill='#0f2342'/>"
    "<text x='50%' y='54%' dominant-baseline='middle' text-anchor='middle' "
    "fill='#ffffff' font-family='Arial,sans-serif' font-weight='700' font-size='28'>BM</text>"
    "</svg>"
)


async def health_check(_request: Request) -> JSONResponse:
    return JSONResponse({"status": "ok", "app": "BlueMoon AMS v1.0"})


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
    *notification_routes.routes,
    *system_routes.routes,
    Mount("/static", app=StaticFiles(directory=str(STATIC_DIR)), name="static"),
    Route("/", serve_spa, methods=["GET"]),
]

app = Starlette(debug=False, routes=routes, lifespan=lifespan)
