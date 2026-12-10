"""API Routes cho Căn hộ, Hộ gia đình, Nhân khẩu, Tạm trú/Tạm vắng & Nhập CSV (UC005 - UC007)."""

from __future__ import annotations

from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from app.api.helpers import get_current_user, handle_errors, int_param, paginate_params, read_json_body
from app.services import household_service


@handle_errors
async def api_list_apartments(request: Request) -> JSONResponse:
    user = get_current_user(request)
    page, page_size = paginate_params(request)
    res = household_service.list_apartments(
        user,
        keyword=request.query_params.get("keyword"),
        status=request.query_params.get("status"),
        floor=int_param(request.query_params.get("floor")),
        page=page,
        page_size=page_size,
    )
    return JSONResponse(res)


@handle_errors
async def api_create_apartment(request: Request) -> JSONResponse:
    user = get_current_user(request)
    data = await read_json_body(request)
    apt = household_service.create_apartment(user, data)
    return JSONResponse({"apartment": apt, "message": "Đã thêm căn hộ mới."}, status_code=201)


@handle_errors
async def api_update_apartment(request: Request) -> JSONResponse:
    user = get_current_user(request)
    apt_id = int(request.path_params["id"])
    data = await read_json_body(request)
    apt = household_service.update_apartment(user, apt_id, data)
    return JSONResponse({"apartment": apt, "message": "Đã cập nhật thông tin căn hộ."})


@handle_errors
async def api_delete_apartment(request: Request) -> JSONResponse:
    user = get_current_user(request)
    apt_id = int(request.path_params["id"])
    return JSONResponse(household_service.deactivate_apartment(user, apt_id))


@handle_errors
async def api_list_households(request: Request) -> JSONResponse:
    user = get_current_user(request)
    page, page_size = paginate_params(request)
    res = household_service.list_households(
        user,
        keyword=request.query_params.get("keyword"),
        status=request.query_params.get("status"),
        page=page,
        page_size=page_size,
    )
    return JSONResponse(res)


@handle_errors
async def api_get_household(request: Request) -> JSONResponse:
    user = get_current_user(request)
    hh_id = int(request.path_params["id"])
    return JSONResponse({"household": household_service.get_household_detail(user, hh_id)})


@handle_errors
async def api_create_household(request: Request) -> JSONResponse:
    user = get_current_user(request)
    data = await read_json_body(request)
    hh = household_service.create_household(user, data)
    return JSONResponse({"household": hh, "message": "Đã tạo hộ gia đình mới."}, status_code=201)


@handle_errors
async def api_update_household(request: Request) -> JSONResponse:
    user = get_current_user(request)
    hh_id = int(request.path_params["id"])
    data = await read_json_body(request)
    hh = household_service.update_household(user, hh_id, data)
    return JSONResponse({"household": hh, "message": "Đã cập nhật thông tin hộ gia đình."})


@handle_errors
async def api_delete_household(request: Request) -> JSONResponse:
    user = get_current_user(request)
    hh_id = int(request.path_params["id"])
    return JSONResponse(household_service.deactivate_household(user, hh_id))


@handle_errors
async def api_list_residents(request: Request) -> JSONResponse:
    user = get_current_user(request)
    page, page_size = paginate_params(request)
    res = household_service.list_residents(
        user,
        keyword=request.query_params.get("keyword"),
        status=request.query_params.get("status"),
        household_id=int_param(request.query_params.get("household_id")),
        page=page,
        page_size=page_size,
    )
    return JSONResponse(res)


@handle_errors
async def api_create_resident(request: Request) -> JSONResponse:
    user = get_current_user(request)
    data = await read_json_body(request)
    r = household_service.create_resident(user, data)
    return JSONResponse({"resident": r, "message": "Đã thêm nhân khẩu mới."}, status_code=201)


@handle_errors
async def api_update_resident(request: Request) -> JSONResponse:
    user = get_current_user(request)
    rid = int(request.path_params["id"])
    data = await read_json_body(request)
    r = household_service.update_resident(user, rid, data)
    return JSONResponse({"resident": r, "message": "Đã cập nhật hồ sơ nhân khẩu."})


@handle_errors
async def api_delete_resident(request: Request) -> JSONResponse:
    user = get_current_user(request)
    rid = int(request.path_params["id"])
    return JSONResponse(household_service.deactivate_resident(user, rid))


@handle_errors
async def api_list_residence_records(request: Request) -> JSONResponse:
    user = get_current_user(request)
    page, page_size = paginate_params(request)
    res = household_service.list_residence_records(
        user,
        rtype=request.query_params.get("type"),
        keyword=request.query_params.get("keyword"),
        validity=request.query_params.get("validity"),
        page=page,
        page_size=page_size,
    )
    return JSONResponse(res)


@handle_errors
async def api_create_residence_record(request: Request) -> JSONResponse:
    user = get_current_user(request)
    data = await read_json_body(request)
    rec = household_service.create_residence_record(user, data)
    return JSONResponse({"record": rec, "message": "Đã ghi nhận biến động cư trú."}, status_code=201)


@handle_errors
async def api_update_residence_record(request: Request) -> JSONResponse:
    user = get_current_user(request)
    rec_id = int(request.path_params["id"])
    data = await read_json_body(request)
    rec = household_service.update_residence_record(user, rec_id, data)
    return JSONResponse({"record": rec, "message": "Đã cập nhật hồ sơ tạm trú / tạm vắng."})


@handle_errors
async def api_import_template(request: Request) -> Response:
    user = get_current_user(request)
    dt = request.path_params["data_type"]
    fmt = request.query_params.get("format") or "csv"
    filename, content_bytes, media_type = household_service.get_import_template(user, dt, fmt=fmt)
    return Response(
        content_bytes,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@handle_errors
async def api_import_preview(request: Request) -> JSONResponse:
    user = get_current_user(request)
    data = await read_json_body(request)
    res = household_service.preview_import(
        user,
        data.get("data_type") or "",
        csv_text=data.get("csv_text") or "",
        xlsx_base64=data.get("xlsx_base64"),
    )
    return JSONResponse(res)


@handle_errors
async def api_import_confirm(request: Request) -> JSONResponse:
    user = get_current_user(request)
    data = await read_json_body(request)
    res = household_service.confirm_import(
        user,
        data.get("data_type") or "",
        data.get("file_name") or "import.csv",
        csv_text=data.get("csv_text") or "",
        xlsx_base64=data.get("xlsx_base64"),
    )
    return JSONResponse({**res, "message": f"Đã nhập thành công {res['valid_count']} bản ghi."})


@handle_errors
async def api_import_histories(request: Request) -> JSONResponse:
    user = get_current_user(request)
    return JSONResponse({"items": household_service.list_import_histories(user)})


routes = [
    Route("/api/apartments", api_list_apartments, methods=["GET"]),
    Route("/api/apartments", api_create_apartment, methods=["POST"]),
    Route("/api/apartments/{id:int}", api_update_apartment, methods=["PUT"]),
    Route("/api/apartments/{id:int}", api_delete_apartment, methods=["DELETE"]),
    Route("/api/households", api_list_households, methods=["GET"]),
    Route("/api/households", api_create_household, methods=["POST"]),
    Route("/api/households/{id:int}", api_get_household, methods=["GET"]),
    Route("/api/households/{id:int}", api_update_household, methods=["PUT"]),
    Route("/api/households/{id:int}", api_delete_household, methods=["DELETE"]),
    Route("/api/residents", api_list_residents, methods=["GET"]),
    Route("/api/residents", api_create_resident, methods=["POST"]),
    Route("/api/residents/{id:int}", api_update_resident, methods=["PUT"]),
    Route("/api/residents/{id:int}", api_delete_resident, methods=["DELETE"]),
    Route("/api/residence-records", api_list_residence_records, methods=["GET"]),
    Route("/api/residence-records", api_create_residence_record, methods=["POST"]),
    Route("/api/residence-records/{id:int}", api_update_residence_record, methods=["PUT"]),
    Route("/api/import/template/{data_type:str}", api_import_template, methods=["GET"]),
    Route("/api/import/preview", api_import_preview, methods=["POST"]),
    Route("/api/import/confirm", api_import_confirm, methods=["POST"]),
    Route("/api/import/histories", api_import_histories, methods=["GET"]),
]
