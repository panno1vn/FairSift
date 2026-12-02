"""Kiểm tra sức khoẻ cho bộ điều phối (Docker healthcheck, Kubernetes probe, load balancer).

- ``/suc-khoe``: tiến trình còn sống — không chạm database, để database chậm không làm bộ
  điều phối giết nhầm API.
- ``/san-sang``: nhận được request chưa — kết nối được database bằng ``dis_app``.
"""
from __future__ import annotations

import sqlalchemy as sa
from fastapi import APIRouter

from .. import __version__
from ..csdl import giao_dich_xac_thuc
from .loi import tra_loi

router = APIRouter(tags=["Hệ thống"])


@router.get("/suc-khoe")
def suc_khoe() -> dict:
    return {"trang_thai": "song", "phien_ban": __version__}


@router.get("/san-sang")
def san_sang():
    try:
        with giao_dich_xac_thuc() as kn:
            kn.execute(sa.text("SELECT 1"))
    except Exception:   # noqa: BLE001 — mọi lỗi kết nối đều nghĩa là chưa sẵn sàng
        return tra_loi(503, "chua_san_sang", "Chưa kết nối được cơ sở dữ liệu")
    return {"trang_thai": "san_sang"}
