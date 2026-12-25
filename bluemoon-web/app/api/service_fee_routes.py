"""API Routes V2 cho phí gửi xe và thu hộ điện, nước, internet."""

from __future__ import annotations

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from app.api.helpers import get_current_user, handle_errors, read_json_body
from app.services import service_fee_service


@handle_errors
async def api_get_service_sheet(request: Request) -> JSONResponse:
    user = get_current_user(request)
    params = request.query_params
    return JSONResponse(service_fee_service.get_service_sheet(user, params.get("service"), params.get("billing_month")))


@handle_errors
async def api_issue_service_fees(request: Request) -> JSONResponse:
    user = get_current_user(request)
    data = await read_json_body(request)
    return JSONResponse(service_fee_service.issue_service_fees(user, data), status_code=201)


routes = [
    Route("/api/service-fees", api_get_service_sheet, methods=["GET"]),
    Route("/api/service-fees/issue", api_issue_service_fees, methods=["POST"]),
]
