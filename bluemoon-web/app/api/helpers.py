"""Tiện ích chung cho tầng API: xử lý lỗi tiếng Việt, đọc JSON an toàn, xác thực cookie phiên và phân trang."""

from __future__ import annotations

import functools
import json
import os
import sqlite3
from typing import Any, Callable

import pymysql
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.core.config import SESSION_COOKIE_NAME
from app.core.security import AppError, ConflictError, ValidationError, verify_session_token
from app.services.auth_service import get_authenticated_user


def is_cookie_secure(request: Request) -> bool:
    """Bật cờ Secure cho cookie khi chạy qua HTTPS hoặc cấu hình BLUEMOON_COOKIE_SECURE=1."""
    if os.environ.get("BLUEMOON_COOKIE_SECURE", "").strip() in ("1", "true", "TRUE"):
        return True
    forwarded_proto = (request.headers.get("x-forwarded-proto") or "").lower()
    return request.url.scheme == "https" or forwarded_proto == "https"


async def read_json_body(request: Request) -> dict[str, Any]:
    try:
        raw = await request.body()
        if not raw:
            return {}
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, dict):
            raise ValidationError("Dữ liệu gửi lên phải là đối tượng JSON.")
        return data
    except AppError:
        raise
    except Exception as exc:
        raise ValidationError("Định dạng dữ liệu JSON không hợp lệ.") from exc


def get_session_payload(request: Request) -> dict[str, Any] | None:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    return verify_session_token(token)


def get_current_user(request: Request) -> dict[str, Any] | None:
    payload = get_session_payload(request)
    return get_authenticated_user(payload)


def paginate_params(request: Request, default_size: int = 20) -> tuple[int, int]:
    try:
        page = max(1, int(request.query_params.get("page", "1")))
    except ValueError:
        page = 1
    try:
        size = min(200, max(1, int(request.query_params.get("page_size", str(default_size)))))
    except ValueError:
        size = default_size
    return page, size


def int_param(val: str | None) -> int | None:
    if val is None or not val.strip():
        return None
    try:
        return int(val.strip())
    except ValueError as exc:
        raise ValidationError("Tham số ID phải là số nguyên hợp lệ.") from exc


def _app_error_response(err: AppError) -> JSONResponse:
    return JSONResponse(
        {"error": err.message, "field": err.field, "code": err.code, "details": err.details},
        status_code=err.status_code,
    )


def handle_errors(fn: Callable[..., Any]) -> Callable[..., Any]:
    @functools.wraps(fn)
    async def wrapper(request: Request, *args: Any, **kwargs: Any) -> Response:
        try:
            return await fn(request, *args, **kwargs)
        except AppError as err:
            return _app_error_response(err)
        except (sqlite3.IntegrityError, pymysql.IntegrityError):
            return _app_error_response(ConflictError("Dữ liệu xung đột với ràng buộc cơ sở dữ liệu."))
        except (sqlite3.Error, pymysql.MySQLError):
            # FR-C02: Phân biệt lỗi CSDL/hệ thống, không rò rỉ chi tiết kỹ thuật
            return JSONResponse(
                {
                    "error": "Lỗi hệ thống hoặc cơ sở dữ liệu khi xử lý yêu cầu. Dữ liệu đã được bảo toàn, vui lòng thử lại.",
                    "code": "DB_ERROR",
                },
                status_code=500,
            )
        except Exception:
            return JSONResponse(
                {
                    "error": "Đã xảy ra lỗi kỹ thuật ngoài ý muốn trên máy chủ. Vui lòng thử lại sau.",
                    "code": "INTERNAL_ERROR",
                },
                status_code=500,
            )

    return wrapper
