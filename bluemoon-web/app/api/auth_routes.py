"""API Routes cho Tài khoản, Đăng ký, Đăng nhập/Đăng xuất, Hồ sơ & RBAC (UC001 - UC004)."""

from __future__ import annotations

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from app.api.helpers import (
    get_current_user,
    get_session_payload,
    handle_errors,
    is_cookie_secure,
    paginate_params,
    read_json_body,
)
from app.core.config import SESSION_COOKIE_NAME, SESSION_MAX_AGE_SECONDS
from app.core.security import create_session_token, require_active_user
from app.services import auth_service


@handle_errors
async def api_register(request: Request) -> JSONResponse:
    data = await read_json_body(request)
    user = auth_service.register_account(data)
    return JSONResponse(
        {
            "user": user,
            "message": "Đã gửi yêu cầu đăng ký tài khoản. Vui lòng chờ Ban Quản trị xác minh và phê duyệt.",
        },
        status_code=201,
    )


@handle_errors
async def api_login(request: Request) -> JSONResponse:
    data = await read_json_body(request)
    user = auth_service.login(data.get("username"), data.get("password"))
    token = create_session_token(int(user["id"]), user["role"], int(user.get("token_version") or 1))
    resp = JSONResponse({"user": user, "message": "Đăng nhập thành công."})
    resp.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=SESSION_MAX_AGE_SECONDS,
        httponly=True,
        secure=is_cookie_secure(request),
        samesite="lax",
        path="/",
    )
    return resp


@handle_errors
async def api_logout(request: Request) -> JSONResponse:
    payload = get_session_payload(request)
    user = get_current_user(request)
    auth_service.logout(user, token_jti=payload.get("jti") if payload else None)
    resp = JSONResponse({"message": "Đã đăng xuất an toàn."})
    resp.delete_cookie(SESSION_COOKIE_NAME, path="/")
    return resp


@handle_errors
async def api_me(request: Request) -> JSONResponse:
    user = require_active_user(get_current_user(request))
    return JSONResponse({"user": auth_service.get_profile(user)})


@handle_errors
async def api_update_profile(request: Request) -> JSONResponse:
    user = get_current_user(request)
    data = await read_json_body(request)
    updated = auth_service.update_profile(user, data)
    return JSONResponse({"user": updated, "message": "Đã cập nhật hồ sơ cá nhân."})


@handle_errors
async def api_change_password(request: Request) -> JSONResponse:
    user = get_current_user(request)
    data = await read_json_body(request)
    updated = auth_service.change_password(
        user,
        data.get("current_password"),
        data.get("new_password"),
        data.get("confirm_password"),
    )
    # Cấp lại cookie phiên mới cho chính trình duyệt hiện tại, đồng thời vô hiệu hóa toàn bộ phiên cũ
    token = create_session_token(int(updated["id"]), updated["role"], int(updated.get("token_version") or 1))
    resp = JSONResponse({"message": "Đổi mật khẩu thành công."})
    resp.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=SESSION_MAX_AGE_SECONDS,
        httponly=True,
        secure=is_cookie_secure(request),
        samesite="lax",
        path="/",
    )
    return resp


@handle_errors
async def api_list_accounts(request: Request) -> JSONResponse:
    user = get_current_user(request)
    page, page_size = paginate_params(request)
    res = auth_service.list_accounts(
        user,
        keyword=request.query_params.get("keyword"),
        role=request.query_params.get("role"),
        status=request.query_params.get("status"),
        page=page,
        page_size=page_size,
    )
    return JSONResponse(res)


@handle_errors
async def api_create_account(request: Request) -> JSONResponse:
    user = get_current_user(request)
    data = await read_json_body(request)
    created = auth_service.create_account_by_admin(user, data)
    return JSONResponse({"user": created, "message": "Đã tạo tài khoản thành công."}, status_code=201)


@handle_errors
async def api_update_account(request: Request) -> JSONResponse:
    user = get_current_user(request)
    uid = int(request.path_params["id"])
    data = await read_json_body(request)
    updated = auth_service.update_account_by_admin(user, uid, data)
    return JSONResponse({"user": updated, "message": "Đã cập nhật tài khoản."})


@handle_errors
async def api_deactivate_account(request: Request) -> JSONResponse:
    user = get_current_user(request)
    uid = int(request.path_params["id"])
    res = auth_service.deactivate_account(user, uid)
    return JSONResponse(res)


@handle_errors
async def api_approve_account(request: Request) -> JSONResponse:
    user = get_current_user(request)
    uid = int(request.path_params["id"])
    data = await read_json_body(request)
    updated = auth_service.approve_registration(user, uid, data.get("role"), data.get("household_id"))
    return JSONResponse({"user": updated, "message": f"Đã phê duyệt tài khoản {updated['username']}."})


@handle_errors
async def api_reject_account(request: Request) -> JSONResponse:
    user = get_current_user(request)
    uid = int(request.path_params["id"])
    data = await read_json_body(request)
    updated = auth_service.reject_registration(user, uid, data.get("reason"))
    return JSONResponse({"user": updated, "message": f"Đã từ chối đăng ký tài khoản {updated['username']}."})


routes = [
    Route("/api/auth/register", api_register, methods=["POST"]),
    Route("/api/auth/login", api_login, methods=["POST"]),
    Route("/api/auth/logout", api_logout, methods=["POST"]),
    Route("/api/auth/me", api_me, methods=["GET"]),
    Route("/api/auth/profile", api_update_profile, methods=["PUT"]),
    Route("/api/auth/change-password", api_change_password, methods=["POST"]),
    Route("/api/accounts", api_list_accounts, methods=["GET"]),
    Route("/api/accounts", api_create_account, methods=["POST"]),
    Route("/api/accounts/{id:int}", api_update_account, methods=["PUT"]),
    Route("/api/accounts/{id:int}", api_deactivate_account, methods=["DELETE"]),
    Route("/api/accounts/{id:int}/approve", api_approve_account, methods=["POST"]),
    Route("/api/accounts/{id:int}/reject", api_reject_account, methods=["POST"]),
]
