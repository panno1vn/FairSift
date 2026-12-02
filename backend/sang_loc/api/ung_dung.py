"""Dựng ứng dụng FastAPI.

    uvicorn sang_loc.api.ung_dung:app --host 0.0.0.0 --port 8000

Mọi endpoint nằm dưới ``/api`` (``/api/xac-thuc/…``, ``/api/vi-tri/…``): giao diện web và API cùng một
nguồn gốc sau reverse proxy, không cần CORS, cookie refresh chỉ gửi tới ``/api/xac-thuc``. Tài liệu API ở
``/api/docs`` (tắt ở production, bật bằng ``SANG_LOC_MO_DOCS``). ``ung_dung_api`` là ứng dụng bên trong
(phép thử gọi thẳng, không có tiền tố).
"""
from __future__ import annotations

import secrets
import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from .. import __version__
from ..cau_hinh import cau_hinh
from ..nhat_ky import cai_dat, log, ma_yeu_cau
from . import (bao_cao, cong_khai, don, ho_so, he_thong, nhap_cv, phong_van, quan_tri, sso, thong_bao, vi_tri,
               xac_thuc, xep_hang)
from .loi import gan_xu_ly_loi

_log = log("api")


def tao_ung_dung() -> FastAPI:
    ch = cau_hinh()
    cai_dat(ch.muc_log, ch.log_json)
    an_docs = ch.moi_truong == "production" and not ch.mo_docs
    app = FastAPI(
        title="Hệ thống sàng lọc CV — API",
        version=__version__,
        description="Đề tài 70. AI chỉ đề xuất điểm và thứ hạng, không tự động loại ứng viên.",
        docs_url=None if an_docs else "/docs",
        redoc_url=None,
        openapi_url=None if an_docs else "/openapi.json",
    )
    if ch.ds_cors:
        app.add_middleware(CORSMiddleware, allow_origins=ch.ds_cors, allow_credentials=True,
                           allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
                           allow_headers=["Authorization", "Content-Type", "X-Ma-Yeu-Cau"])

    @app.middleware("http")
    async def _ghi_yeu_cau(request: Request, call_next):
        ma = request.headers.get("x-ma-yeu-cau") or secrets.token_hex(8)
        ma_yeu_cau.set(ma[:64])
        bat_dau = time.perf_counter()
        response = await call_next(request)
        response.headers["X-Ma-Yeu-Cau"] = ma[:64]
        # Header bảo mật cơ bản; HSTS do reverse proxy (TLS) đặt.
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        if request.url.path not in ("/suc-khoe", "/san-sang"):
            _log.info("%s %s %s", request.method, request.url.path, response.status_code,
                      extra={"them": {"ms": round((time.perf_counter() - bat_dau) * 1000, 1),
                                      "ma_http": response.status_code}})
        return response

    gan_xu_ly_loi(app)
    for r in (he_thong.router, xac_thuc.router, sso.router, cong_khai.router, vi_tri.router, ho_so.router, don.router,
              xep_hang.router, nhap_cv.router, phong_van.router, thong_bao.router, bao_cao.router, quan_tri.router):
        app.include_router(r)
    return app


ung_dung_api = tao_ung_dung()
TIEN_TO = "/api"

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.mount(TIEN_TO, ung_dung_api)
