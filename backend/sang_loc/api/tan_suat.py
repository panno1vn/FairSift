"""Giới hạn tần suất thô theo IP cho các đường không cần đăng nhập (mỗi tiến trình uvicorn đếm riêng).

Đủ để chặn một máy bấm liên tục (dò email, gửi thư rác qua "quên mật khẩu" / "ứng tuyển nhanh"); không thay được
giới hạn ở proxy hay WAF khi có nhiều bản sao API.
"""
from __future__ import annotations

import time
from collections import defaultdict, deque
from collections.abc import Callable

from fastapi import Request

from .loi import LoiNghiepVu
from .phu_thuoc import dia_chi_ip

_BANG_DEM: list[dict] = []


def xoa_dem() -> None:
    """Xoá mọi bộ đếm (phép thử: mọi yêu cầu của TestClient đến từ cùng một "máy")."""
    for d in _BANG_DEM:
        d.clear()


def gioi_han(so_lan: int, giay: int, thong_diep: str = "Quá nhiều yêu cầu, thử lại sau ít phút") -> Callable:
    """Dependency: quá ``so_lan`` yêu cầu trong ``giay`` giây từ một IP thì trả 429."""
    lan_goi: dict[str, deque] = defaultdict(deque)
    _BANG_DEM.append(lan_goi)

    def _kiem(request: Request) -> None:
        ip = dia_chi_ip(request) or "?"
        bay_gio = time.monotonic()
        q = lan_goi[ip]
        while q and bay_gio - q[0] > giay:
            q.popleft()
        if len(q) >= so_lan:
            raise LoiNghiepVu(429, "qua_nhieu_yeu_cau", thong_diep)
        q.append(bay_gio)
        if len(lan_goi) > 10_000:   # không để bảng đếm phình mãi
            for k in [k for k, v in lan_goi.items() if not v or bay_gio - v[-1] > giay]:
                del lan_goi[k]

    return _kiem
