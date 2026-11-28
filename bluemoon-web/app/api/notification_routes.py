"""API Routes cho Thông báo điện tử & Nội quy chung cư (UC017 - UC018)."""

from __future__ import annotations

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from app.api.helpers import get_current_user, handle_errors, paginate_params, read_json_body
from app.services import notification_service


@handle_errors
async def api_list_notifications(request: Request) -> JSONResponse:
    user = get_current_user(request)
    page, page_size = paginate_params(request)
    res = notification_service.list_notifications(
        user,
        ntype=request.query_params.get("type"),
        status=request.query_params.get("status"),
        keyword=request.query_params.get("keyword"),
        scope=request.query_params.get("scope") or "inbox",
        page=page,
        page_size=page_size,
    )
    return JSONResponse(res)


@handle_errors
async def api_create_notification(request: Request) -> JSONResponse:
    user = get_current_user(request)
    data = await read_json_body(request)
    n = notification_service.create_notification(user, data)
    return JSONResponse({"notification": n, "message": "Đã lưu thông báo/nội quy."}, status_code=201)


@handle_errors
async def api_update_notification(request: Request) -> JSONResponse:
    user = get_current_user(request)
    nid = int(request.path_params["id"])
    data = await read_json_body(request)
    n = notification_service.update_notification(user, nid, data)
    return JSONResponse({"notification": n, "message": "Đã cập nhật thông báo/nội quy."})


@handle_errors
async def api_revoke_notification(request: Request) -> JSONResponse:
    user = get_current_user(request)
    nid = int(request.path_params["id"])
    n = notification_service.revoke_notification(user, nid)
    return JSONResponse({"notification": n, "message": "Đã thu hồi / ngừng hiệu lực thông báo."})


routes = [
    Route("/api/notifications", api_list_notifications, methods=["GET"]),
    Route("/api/notifications", api_create_notification, methods=["POST"]),
    Route("/api/notifications/{id:int}", api_update_notification, methods=["PUT"]),
    Route("/api/notifications/{id:int}/revoke", api_revoke_notification, methods=["POST"]),
]
