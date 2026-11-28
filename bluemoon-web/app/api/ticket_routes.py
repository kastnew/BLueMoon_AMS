"""API Routes cho Yêu cầu / Phản ánh Ticket (UC008 - UC009)."""

from __future__ import annotations

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from app.api.helpers import get_current_user, handle_errors, paginate_params, read_json_body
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
async def api_create_ticket(request: Request) -> JSONResponse:
    user = get_current_user(request)
    data = await read_json_body(request)
    t = ticket_service.create_ticket(user, data)
    return JSONResponse({"ticket": t, "message": "Đã gửi yêu cầu tới Ban Quản trị."}, status_code=201)


@handle_errors
async def api_process_ticket(request: Request) -> JSONResponse:
    user = get_current_user(request)
    tid = int(request.path_params["id"])
    data = await read_json_body(request)
    apply_changes = bool(data.get("apply_changes", True))
    t = ticket_service.process_ticket(user, tid, data.get("decision"), data.get("response"), apply_changes=apply_changes)
    return JSONResponse({"ticket": t, "message": "Đã xử lý và phản hồi yêu cầu."})


routes = [
    Route("/api/tickets", api_list_tickets, methods=["GET"]),
    Route("/api/tickets", api_create_ticket, methods=["POST"]),
    Route("/api/tickets/{id:int}", api_get_ticket, methods=["GET"]),
    Route("/api/tickets/{id:int}/process", api_process_ticket, methods=["POST"]),
]
