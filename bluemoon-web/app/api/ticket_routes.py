"""API Routes cho Yêu cầu / Phản ánh Ticket & Chứng từ đính kèm (UC008 - UC009)."""

from __future__ import annotations

from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse
from starlette.routing import Route

from app.api.helpers import get_current_user, handle_errors, paginate_params, read_json_body
from app.core.security import ValidationError
from app.services import ticket_service


@handle_errors
async def api_list_tickets(request: Request) -> JSONResponse:
    user = get_current_user(request)
    page, page_size = paginate_params(request)
    res = ticket_service.list_tickets(
        user,
        status=request.query_params.get("status"),
        ttype=request.query_params.get("type"),
        keyword=request.query_params.get("keyword"),
        page=page,
        page_size=page_size,
    )
    return JSONResponse(res)


@handle_errors
async def api_get_ticket(request: Request) -> JSONResponse:
    user = get_current_user(request)
    tid = int(request.path_params["id"])
    return JSONResponse({"ticket": ticket_service.get_ticket_detail(user, tid)})


@handle_errors
async def api_get_ticket_attachment(request: Request) -> FileResponse:
    user = get_current_user(request)
    tid = int(request.path_params["id"])
    filename, fp = ticket_service.get_ticket_attachment(user, tid)
    return FileResponse(str(fp), filename=filename, headers={"Cache-Control": "private, no-store"})


@handle_errors
async def api_create_ticket(request: Request) -> JSONResponse:
    user = get_current_user(request)
    data = await read_json_body(request)
    t = ticket_service.create_ticket(user, data)
    return JSONResponse({"ticket": t, "message": "Đã gửi yêu cầu tới Ban Quản trị."}, status_code=201)


@handle_errors
async def api_supplement_ticket(request: Request) -> JSONResponse:
    user = get_current_user(request)
    data = await read_json_body(request)
    t = ticket_service.supplement_ticket(user, int(request.path_params["id"]), data)
    return JSONResponse({"ticket": t, "message": "Đã gửi thông tin bổ sung tới Ban Quản trị."})


@handle_errors
async def api_process_ticket(request: Request) -> JSONResponse:
    user = get_current_user(request)
    tid = int(request.path_params["id"])
    data = await read_json_body(request)
    apply_changes = data.get("apply_changes", True)
    force_overwrite = data.get("force_overwrite", False)
    for field, value in (("apply_changes", apply_changes), ("force_overwrite", force_overwrite)):
        if not isinstance(value, bool):
            raise ValidationError("Giá trị xác nhận phải là true hoặc false.", field=field)
    t = ticket_service.process_ticket(
        user,
        tid,
        data.get("decision"),
        data.get("response"),
        apply_changes=apply_changes,
        force_overwrite=force_overwrite,
    )
    return JSONResponse({"ticket": t, "message": "Đã xử lý và phản hồi yêu cầu."})


routes = [
    Route("/api/tickets", api_list_tickets, methods=["GET"]),
    Route("/api/tickets", api_create_ticket, methods=["POST"]),
    Route("/api/tickets/{id:int}", api_get_ticket, methods=["GET"]),
    Route("/api/tickets/{id:int}/attachment", api_get_ticket_attachment, methods=["GET"]),
    Route("/api/tickets/{id:int}/supplement", api_supplement_ticket, methods=["POST"]),
    Route("/api/tickets/{id:int}/process", api_process_ticket, methods=["POST"]),
]
