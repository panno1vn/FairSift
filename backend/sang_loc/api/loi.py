"""Một định dạng lỗi duy nhất cho mọi endpoint, và ánh xạ lỗi PostgreSQL sang mã HTTP.

Phần lớn ràng buộc nghiệp vụ nằm trong database (CHECK, trigger, RLS — mục 6.4, 6.11 của báo
cáo), nên lỗi database là lỗi nghiệp vụ hợp lệ chứ không phải sự cố. Ở đây đổi chúng thành
4xx có thông điệp đọc được; lỗi lạ thì trả 500 chung chung và ghi log, không lộ chi tiết.

    {"loi": {"ma": "khong_co_quyen", "thong_diep": "...", "chi_tiet": ...}, "ma_yeu_cau": "..."}
"""
from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DBAPIError
from starlette.exceptions import HTTPException as StarletteHTTPException

from ..nhat_ky import log, ma_yeu_cau

_log = log("api.loi")


class LoiNghiepVu(Exception):
    """Lỗi chủ động ném từ endpoint: mã HTTP, mã lỗi ngắn, thông điệp cho người dùng."""

    def __init__(self, ma_http: int, ma: str, thong_diep: str, chi_tiet: Any = None):
        super().__init__(thong_diep)
        self.ma_http, self.ma, self.thong_diep, self.chi_tiet = ma_http, ma, thong_diep, chi_tiet


def tra_loi(ma_http: int, ma: str, thong_diep: str, chi_tiet: Any = None,
            headers: dict | None = None) -> JSONResponse:
    noi_dung = {"loi": {"ma": ma, "thong_diep": thong_diep}, "ma_yeu_cau": ma_yeu_cau.get()}
    if chi_tiet is not None:
        noi_dung["loi"]["chi_tiet"] = chi_tiet
    return JSONResponse(noi_dung, status_code=ma_http, headers=headers)


#: SQLSTATE → (mã HTTP, mã lỗi, thông điệp mặc định). None = dùng thông điệp của database.
_SQLSTATE = {
    "42501": (403, "khong_co_quyen", "Không có quyền thực hiện thao tác này"),
    "23505": (409, "trung_lap", "Dữ liệu đã tồn tại"),
    "23503": (422, "tham_chieu_sai", "Đối tượng được tham chiếu không tồn tại"),
    "23502": (422, "thieu_du_lieu", "Thiếu dữ liệu bắt buộc"),
    "23514": (422, "vi_pham_rang_buoc", None),
    "23P01": (409, "xung_dot", "Trùng với một bản ghi khác (ví dụ trùng lịch)"),
    "22P02": (422, "sai_dinh_dang", "Giá trị không đúng định dạng"),
    "22001": (422, "qua_dai", "Giá trị quá dài"),
    "P0001": (422, "vi_pham_nghiep_vu", None),
    "40001": (409, "xung_dot_dong_thoi", "Có thao tác khác đang sửa cùng dữ liệu, hãy thử lại"),
    "40P01": (409, "xung_dot_dong_thoi", "Có thao tác khác đang sửa cùng dữ liệu, hãy thử lại"),
    "55P03": (503, "dang_ban", "Dữ liệu đang bị khoá, hãy thử lại sau ít giây"),
    "57014": (503, "qua_thoi_gian", "Truy vấn chạy quá thời gian cho phép"),
}


def dich_loi_csdl(e: DBAPIError) -> tuple[int, str, str, dict | None] | None:
    """Lỗi database → (mã HTTP, mã lỗi, thông điệp, chi tiết); None nếu SQLSTATE chưa ánh xạ."""
    goc = e.orig
    sqlstate = getattr(goc, "sqlstate", None)
    diag = getattr(goc, "diag", None)
    if sqlstate not in _SQLSTATE:
        return None
    ma_http, ma, thong_diep = _SQLSTATE[sqlstate]
    chi_tiet = None
    if diag is not None and diag.constraint_name:
        chi_tiet = {"rang_buoc": diag.constraint_name}
    # Không có tên ràng buộc là do trigger / hàm của mình RAISE bằng tiếng Việt (ví dụ tổng trọng số tiêu chí,
    # ho_so.nhap_cv_ho) — dùng nguyên văn, kể cả khi bảng trên có thông điệp mặc định. Có tên ràng buộc là CHECK
    # của PostgreSQL (thông điệp tiếng Anh, lộ tên bảng): chỉ đưa tên ràng buộc.
    if diag is not None and diag.message_primary and not diag.constraint_name and sqlstate in ("23514", "23502", "P0001"):
        thong_diep = diag.message_primary
    elif thong_diep is None:
        thong_diep = "Dữ liệu vi phạm ràng buộc của hệ thống"
    return ma_http, ma, thong_diep, chi_tiet


def _loi_csdl(_: Request, e: DBAPIError) -> JSONResponse:
    dich = dich_loi_csdl(e)
    if dich is not None:
        _log.info("lỗi database %s → %s", getattr(e.orig, "sqlstate", None), dich[0])
        return tra_loi(*dich)
    _log.error("lỗi database chưa ánh xạ: %s", getattr(e.orig, "sqlstate", None), exc_info=e)
    return tra_loi(500, "loi_he_thong", "Lỗi hệ thống, đã ghi lại để xử lý")


def gan_xu_ly_loi(app: FastAPI) -> None:
    @app.exception_handler(LoiNghiepVu)
    async def _nghiep_vu(_: Request, e: LoiNghiepVu) -> JSONResponse:
        return tra_loi(e.ma_http, e.ma, e.thong_diep, e.chi_tiet)

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, e: StarletteHTTPException) -> JSONResponse:
        ma = {401: "chua_dang_nhap", 403: "khong_co_quyen", 404: "khong_tim_thay",
              405: "sai_phuong_thuc"}.get(e.status_code, "loi_http")
        return tra_loi(e.status_code, ma, str(e.detail), headers=getattr(e, "headers", None))

    @app.exception_handler(RequestValidationError)
    async def _du_lieu(_: Request, e: RequestValidationError) -> JSONResponse:
        chi_tiet = [{"vi_tri": list(x.get("loc", ())), "loi": x.get("msg")} for x in e.errors()]
        return tra_loi(422, "du_lieu_khong_hop_le", "Dữ liệu gửi lên không hợp lệ", chi_tiet)

    @app.exception_handler(DBAPIError)
    async def _csdl(r: Request, e: DBAPIError) -> JSONResponse:
        return _loi_csdl(r, e)

    @app.exception_handler(Exception)
    async def _khac(_: Request, e: Exception) -> JSONResponse:
        _log.error("lỗi chưa xử lý", exc_info=e)
        return tra_loi(500, "loi_he_thong", "Lỗi hệ thống, đã ghi lại để xử lý")
