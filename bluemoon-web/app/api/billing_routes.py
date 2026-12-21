"""API Routes cho Thu phí, Hóa đơn, Thanh toán, Đối soát & Chốt sổ (UC010 - UC015)."""

from __future__ import annotations

import csv
import io
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from app.api.helpers import get_current_user, handle_errors, int_param, paginate_params, read_json_body
from app.services import billing_service
from app.services.system_service import log_action_safe


@handle_errors
async def api_list_fee_categories(request: Request) -> JSONResponse:
    user = get_current_user(request)
    items = billing_service.list_fee_categories(
        user,
        ftype=request.query_params.get("type"),
        status=request.query_params.get("status"),
    )
    return JSONResponse({"items": items})


@handle_errors
async def api_create_fee_category(request: Request) -> JSONResponse:
    user = get_current_user(request)
    data = await read_json_body(request)
    fc = billing_service.create_fee_category(user, data)
    return JSONResponse({"fee_category": fc, "message": "Đã thêm danh mục khoản thu mới."}, status_code=201)


@handle_errors
async def api_update_fee_category(request: Request) -> JSONResponse:
    user = get_current_user(request)
    fid = int(request.path_params["id"])
    data = await read_json_body(request)
    fc = billing_service.update_fee_category(user, fid, data)
    return JSONResponse({"fee_category": fc, "message": "Đã cập nhật khoản thu."})


@handle_errors
async def api_delete_fee_category(request: Request) -> JSONResponse:
    user = get_current_user(request)
    fid = int(request.path_params["id"])
    fc = billing_service.deactivate_fee_category(user, fid)
    return JSONResponse({"fee_category": fc, "message": "Đã ngừng hiệu lực khoản thu."})


@handle_errors
async def api_list_fee_prices(request: Request) -> JSONResponse:
    user = get_current_user(request)
    fee_id = int(request.path_params["id"])
    items = billing_service.list_fee_prices(user, fee_id)
    return JSONResponse({"items": items})


@handle_errors
async def api_schedule_fee_price(request: Request) -> JSONResponse:
    user = get_current_user(request)
    fee_id = int(request.path_params["id"])
    data = await read_json_body(request)
    price = billing_service.schedule_fee_price(user, fee_id, data)
    return JSONResponse({"price": price, "message": "Đã lên lịch đơn giá mới."}, status_code=201)


@handle_errors
async def api_preview_billing(request: Request) -> JSONResponse:
    user = get_current_user(request)
    data = await read_json_body(request)
    res = billing_service.preview_monthly_billing(
        user,
        data.get("billing_month"),
        data.get("fee_category_id") or "ALL",
    )
    return JSONResponse(res)


@handle_errors
async def api_issue_billing(request: Request) -> JSONResponse:
    user = get_current_user(request)
    data = await read_json_body(request)
    res = billing_service.issue_monthly_billing(
        user,
        data.get("billing_month"),
        data.get("fee_category_id") or "ALL",
    )
    return JSONResponse(res, status_code=201)


@handle_errors
async def api_list_invoices(request: Request) -> JSONResponse:
    user = get_current_user(request)
    page, page_size = paginate_params(request)
    res = billing_service.list_invoices(
        user,
        household_id=int_param(request.query_params.get("household_id")),
        billing_month=request.query_params.get("billing_month"),
        from_month=request.query_params.get("from_month"),
        to_month=request.query_params.get("to_month"),
        fee_category_id=int_param(request.query_params.get("fee_category_id")),
        status=request.query_params.get("status"),
        keyword=request.query_params.get("keyword"),
        page=page,
        page_size=page_size,
    )
    return JSONResponse(res)


@handle_errors
async def api_list_payments(request: Request) -> JSONResponse:
    user = get_current_user(request)
    page, page_size = paginate_params(request)
    res = billing_service.list_payments(
        user,
        household_id=int_param(request.query_params.get("household_id")),
        status=request.query_params.get("status"),
        method=request.query_params.get("method"),
        ftype=request.query_params.get("type"),
        keyword=request.query_params.get("keyword"),
        page=page,
        page_size=page_size,
    )
    return JSONResponse(res)


@handle_errors
async def api_get_receipt(request: Request) -> JSONResponse:
    user = get_current_user(request)
    pid = int(request.path_params["id"])
    return JSONResponse({"payment": billing_service.get_payment_receipt(user, pid)})


@handle_errors
async def api_submit_transfer(request: Request) -> JSONResponse:
    user = get_current_user(request)
    data = await read_json_body(request)
    p = billing_service.submit_bank_transfer(user, data)
    return JSONResponse(
        {
            "payment": p,
            "message": "Đã gửi thông tin chuyển khoản. Giao dịch đang chờ Thủ quỹ đối soát xác nhận.",
        },
        status_code=201,
    )


@handle_errors
async def api_record_payment(request: Request) -> JSONResponse:
    user = get_current_user(request)
    data = await read_json_body(request)
    p = billing_service.record_payment(user, data)
    return JSONResponse({"payment": p, "message": f"Đã ghi nhận thu tiền thành công ({p['receipt_code']})."}, status_code=201)


@handle_errors
async def api_reconcile_payment(request: Request) -> JSONResponse:
    user = get_current_user(request)
    pid = int(request.path_params["id"])
    data = await read_json_body(request)
    approve = bool(data.get("approve", True))
    p = billing_service.reconcile_bank_transfer(user, pid, approve, data.get("note"))
    msg = "Đã xác nhận đối soát chuyển khoản thành công." if approve else "Đã từ chối giao dịch chuyển khoản."
    return JSONResponse({"payment": p, "message": msg})


@handle_errors
async def api_list_debt_closings(request: Request) -> JSONResponse:
    user = get_current_user(request)
    return JSONResponse({"items": billing_service.list_debt_closings(user)})


@handle_errors
async def api_preview_debt_closing(request: Request) -> JSONResponse:
    user = get_current_user(request)
    data = await read_json_body(request)
    return JSONResponse(billing_service.preview_debt_closing(user, data.get("billing_month")))


@handle_errors
async def api_close_debt_period(request: Request) -> JSONResponse:
    user = get_current_user(request)
    data = await read_json_body(request)
    return JSONResponse(
        billing_service.close_debt_period(user, data.get("billing_month"), force_close=data.get("force_close", False)),
        status_code=201,
    )


@handle_errors
async def api_export_debt_closing(request: Request) -> Response:
    user = get_current_user(request)
    month = request.path_params["month"]
    preview = billing_service.preview_debt_closing(user, month)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Kỳ thu", "Mã hộ", "Căn hộ", "Chủ hộ", "Khoản thu", "Phải thu (VND)", "Đã thu (VND)", "Còn nợ (VND)", "Hạn nộp", "Loại số liệu"])
    for item in preview["unpaid_items"]:
        writer.writerow([
            month,
            item["household_code"],
            item["apartment_number"],
            item["head_name"],
            item["fee_name"],
            item["amount"],
            item["paid_amount"],
            item["remaining_amount"],
            item["due_date"],
            "Công nợ hiện hành",
        ])
    if user:
        log_action_safe(user["id"], "DEBT_EXPORT", f"month:{month}", f"ROWS:{len(preview['unpaid_items'])}", is_alert=False)
    filename = f"cong_no_ton_dong_{month}.csv"
    return Response(
        ("\ufeff" + buf.getvalue()).encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


routes = [
    Route("/api/fee-categories", api_list_fee_categories, methods=["GET"]),
    Route("/api/fee-categories", api_create_fee_category, methods=["POST"]),
    Route("/api/fee-categories/{id:int}", api_update_fee_category, methods=["PUT"]),
    Route("/api/fee-categories/{id:int}", api_delete_fee_category, methods=["DELETE"]),
    Route("/api/fee-categories/{id:int}/prices", api_list_fee_prices, methods=["GET"]),
    Route("/api/fee-categories/{id:int}/prices", api_schedule_fee_price, methods=["POST"]),
    Route("/api/billing/preview", api_preview_billing, methods=["POST"]),
    Route("/api/billing/issue", api_issue_billing, methods=["POST"]),
    Route("/api/invoices", api_list_invoices, methods=["GET"]),
    Route("/api/payments", api_list_payments, methods=["GET"]),
    Route("/api/payments/{id:int}/receipt", api_get_receipt, methods=["GET"]),
    Route("/api/payments/transfer", api_submit_transfer, methods=["POST"]),
    Route("/api/payments/record", api_record_payment, methods=["POST"]),
    Route("/api/payments/{id:int}/reconcile", api_reconcile_payment, methods=["POST"]),
    Route("/api/debt-closings", api_list_debt_closings, methods=["GET"]),
    Route("/api/debt-closings/preview", api_preview_debt_closing, methods=["POST"]),
    Route("/api/debt-closings/close", api_close_debt_period, methods=["POST"]),
    Route("/api/debt-closings/{month:str}/export", api_export_debt_closing, methods=["GET"]),
]
