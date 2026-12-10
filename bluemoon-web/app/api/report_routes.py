"""API Routes cho Dashboard, Báo cáo Tài chính & Báo cáo Hành chính (UC016)."""

from __future__ import annotations

from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from app.api.helpers import get_current_user, handle_errors, int_param
from app.services import report_service


@handle_errors
async def api_dashboard(request: Request) -> JSONResponse:
    user = get_current_user(request)
    return JSONResponse(report_service.get_dashboard_summary(user))


@handle_errors
async def api_financial_report(request: Request) -> JSONResponse:
    user = get_current_user(request)
    return JSONResponse(
        report_service.generate_financial_report(
            user,
            billing_month=request.query_params.get("billing_month"),
            from_month=request.query_params.get("from_month"),
            to_month=request.query_params.get("to_month"),
        )
    )


@handle_errors
async def api_admin_report(request: Request) -> JSONResponse:
    user = get_current_user(request)
    res = report_service.generate_admin_report(
        user,
        report_type=request.query_params.get("report_type"),
        reference_date_str=request.query_params.get("reference_date"),
        min_age=int_param(request.query_params.get("min_age")),
        max_age=int_param(request.query_params.get("max_age")),
        from_date_str=request.query_params.get("from_date"),
        to_date_str=request.query_params.get("to_date"),
        fee_category_id=int_param(request.query_params.get("fee_category_id")),
    )
    return JSONResponse(res)


@handle_errors
async def api_export_report(request: Request) -> Response:
    user = get_current_user(request)
    kind = (request.query_params.get("kind") or "FINANCIAL").strip().upper()
    filename, data = report_service.export_report_csv(
        user,
        report_kind=kind,
        billing_month=request.query_params.get("billing_month"),
        from_month=request.query_params.get("from_month"),
        to_month=request.query_params.get("to_month"),
        report_type=request.query_params.get("report_type"),
        reference_date_str=request.query_params.get("reference_date"),
        min_age=int_param(request.query_params.get("min_age")),
        max_age=int_param(request.query_params.get("max_age")),
        from_date_str=request.query_params.get("from_date"),
        to_date_str=request.query_params.get("to_date"),
        fee_category_id=int_param(request.query_params.get("fee_category_id")),
    )
    return Response(
        data,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


routes = [
    Route("/api/reports/dashboard", api_dashboard, methods=["GET"]),
    Route("/api/reports/financial", api_financial_report, methods=["GET"]),
    Route("/api/reports/admin", api_admin_report, methods=["GET"]),
    Route("/api/reports/export", api_export_report, methods=["GET"]),
]
