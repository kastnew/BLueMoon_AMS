"""Giữ quyền truy cập độc quyền trong lúc phục hồi dữ liệu và chứng từ."""

import re
from threading import Lock

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send


class RestoreGate:
    def __init__(self) -> None:
        self._lock = Lock()
        self._active = 0
        self._restoring = False

    def enter(self, *, restore: bool = False) -> bool:
        with self._lock:
            if self._restoring or (restore and self._active):
                return False
            if restore:
                self._restoring = True
            else:
                self._active += 1
            return True

    def leave(self, *, restore: bool = False) -> None:
        with self._lock:
            if restore:
                self._restoring = False
            else:
                self._active -= 1


restore_gate = RestoreGate()


class RestoreGateMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not scope["path"].startswith("/api/"):
            await self.app(scope, receive, send)
            return
        restore = scope["method"] == "POST" and bool(re.fullmatch(r"/api/backups/\d+/restore/?", scope["path"]))
        if not restore_gate.enter(restore=restore):
            response = JSONResponse({
                "code": "RESTORE_BUSY",
                "error": "Hệ thống đang bận hoặc đang phục hồi. Vui lòng thử lại.",
            }, status_code=409 if restore else 503)
            await response(scope, receive, send)
            return
        try:
            await self.app(scope, receive, send)
        finally:
            restore_gate.leave(restore=restore)
