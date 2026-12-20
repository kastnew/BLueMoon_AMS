"""API Routes cho Nhật ký hoạt động, Cảnh báo & Sao lưu/Phục hồi (UC019 - UC020)."""

from __future__ import annotations

from starlette.requests import Request
from starlette.concurrency import run_in_threadpool
from starlette.responses import FileResponse, JSONResponse
from starlette.routing import Route

from app.api.helpers import get_current_user, handle_errors, paginate_params, read_json_body
from app.services import system_service


@handle_errors
async def api_list_audit_logs(request: Request) -> JSONResponse:
    user = get_current_user(request)
    page, page_size = paginate_params(request)
    res = system_service.list_audit_logs(
        user,
        keyword=request.query_params.get("keyword"),
        action=request.query_params.get("action"),
        is_alert=request.query_params.get("is_alert"),
        from_date=request.query_params.get("from_date"),
        to_date=request.query_params.get("to_date"),
        page=page,
        page_size=page_size,
    )
    return JSONResponse(res)


@handle_errors
async def api_acknowledge_alert(request: Request) -> JSONResponse:
    user = get_current_user(request)
    log_id = int(request.path_params["id"])
    data = await read_json_body(request)
    entry = system_service.acknowledge_alert(user, log_id, data.get("note"))
    return JSONResponse({"log": entry, "message": "Đã ghi nhận kết quả xử lý cảnh báo."})


@handle_errors
async def api_list_backups(request: Request) -> JSONResponse:
    user = get_current_user(request)
    return JSONResponse({"items": system_service.list_backups(user)})


@handle_errors
async def api_create_backup(request: Request) -> JSONResponse:
    user = get_current_user(request)
    data = await read_json_body(request)
    b = await run_in_threadpool(system_service.create_backup, user, data.get("type") or "MANUAL")
    if b["status"] == "FAILED":
        return JSONResponse({
            "error": "Không tạo được gói sao lưu. Kiểm tra nhật ký và cấu hình sao lưu.",
            "code": "BACKUP_FAILED", "backup": b,
        }, status_code=500)
    return JSONResponse({"backup": b, "message": f"Đã tạo bản sao lưu {b['file_name']} ({b['status']})."}, status_code=201)


@handle_errors
async def api_verify_backup(request: Request) -> JSONResponse:
    user = get_current_user(request)
    bid = int(request.path_params["id"])
    b = await run_in_threadpool(system_service.verify_backup, user, bid)
    return JSONResponse({"backup": b, "message": f"Kết quả kiểm tra toàn vẹn: {b['status']}."})


@handle_errors
async def api_restore_backup(request: Request) -> JSONResponse:
    user = get_current_user(request)
    bid = int(request.path_params["id"])
    res = await run_in_threadpool(system_service.restore_backup, user, bid)
    return JSONResponse(res)


@handle_errors
async def api_download_backup(request: Request) -> FileResponse:
    user = get_current_user(request)
    bid = int(request.path_params["id"])
    fp = await run_in_threadpool(system_service.get_backup_file_path, user, bid)
    return FileResponse(path=str(fp), filename=fp.name, media_type="application/octet-stream")


routes = [
    Route("/api/audit-logs", api_list_audit_logs, methods=["GET"]),
    Route("/api/audit-logs/{id:int}/acknowledge", api_acknowledge_alert, methods=["POST"]),
    Route("/api/backups", api_list_backups, methods=["GET"]),
    Route("/api/backups", api_create_backup, methods=["POST"]),
    Route("/api/backups/{id:int}/verify", api_verify_backup, methods=["POST"]),
    Route("/api/backups/{id:int}/restore", api_restore_backup, methods=["POST"]),
    Route("/api/backups/{id:int}/download", api_download_backup, methods=["GET"]),
]
