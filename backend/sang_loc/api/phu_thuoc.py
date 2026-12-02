"""Dependency dùng chung: người đang đăng nhập, giao dịch database theo role.

Endpoint nào cần database thì khai ``pl: PhienLamViec = Depends(csdl(ROLE…))``. Đây là đường
duy nhất mở giao dịch trong API — không endpoint nào tự gọi ``dong_co()``.
"""
from __future__ import annotations

import ipaddress
from collections.abc import Callable, Iterator
from dataclasses import dataclass

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.engine import Connection

from ..bao_mat import NguoiDangNhap, doc_access_token
from ..cau_hinh import cau_hinh
from ..csdl import ROLE_KHACH, giao_dich
from .loi import LoiNghiepVu

UNG_VIEN, TUYEN_DUNG, TRUONG_BO_PHAN, QUAN_TRI = (
    "dis_ung_vien", "dis_tuyen_dung", "dis_truong_bo_phan", "dis_quan_tri")
NOI_BO = (TUYEN_DUNG, TRUONG_BO_PHAN, QUAN_TRI)

_bearer = HTTPBearer(auto_error=False)


def dia_chi_ip(request: Request) -> str | None:
    """IP của máy khách để ghi nhật ký. Chuỗi không phải IP (header giả, client thử) → None,
    vì cột ``inet`` sẽ từ chối cả câu lệnh."""
    ung_vien = request.client.host if request.client else None
    if cau_hinh().sau_proxy:
        xff = request.headers.get("x-forwarded-for")
        if xff:
            ung_vien = xff.split(",")[0].strip()
    try:
        return str(ipaddress.ip_address(ung_vien)) if ung_vien else None
    except ValueError:
        return None


def nguoi_dang_nhap(cred: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> NguoiDangNhap:
    if cred is None or cred.scheme.lower() != "bearer":
        raise LoiNghiepVu(401, "chua_dang_nhap", "Cần đăng nhập")
    try:
        return doc_access_token(cred.credentials)
    except jwt.ExpiredSignatureError:
        raise LoiNghiepVu(401, "phien_het_han", "Phiên đăng nhập đã hết hạn") from None
    except (jwt.InvalidTokenError, ValueError):
        raise LoiNghiepVu(401, "token_khong_hop_le", "Token không hợp lệ") from None


@dataclass
class PhienLamViec:
    ket_noi: Connection
    nguoi: NguoiDangNhap


def csdl(*vai_tro: str) -> Callable[..., Iterator[PhienLamViec]]:
    """Dependency mở MỘT giao dịch bằng role của người đăng nhập.

    ``vai_tro`` rỗng = mọi role người dùng. Kiểm role ở đây chỉ để trả 403 sớm và rõ; hàng rào
    thật vẫn là GRANT + RLS ở database.
    """
    def _phu_thuoc(request: Request,
                   nguoi: NguoiDangNhap = Depends(nguoi_dang_nhap)) -> Iterator[PhienLamViec]:
        if vai_tro and nguoi.vai_tro not in vai_tro:
            raise LoiNghiepVu(403, "khong_co_quyen", "Vai trò hiện tại không dùng được chức năng này")
        with giao_dich(nguoi.vai_tro, nguoi.nguoi_dung_id, dia_chi_ip(request)) as ket_noi:
            yield PhienLamViec(ket_noi, nguoi)
    return _phu_thuoc


def Csdl(*vai_tro: str):   # noqa: N802 — đọc như một kiểu: pl: PhienLamViec = Csdl(TUYEN_DUNG)
    """``Depends(csdl(...), scope="function")``: COMMIT chạy TRƯỚC khi gửi response.

    Mặc định của FastAPI (``scope="request"``) chạy phần sau ``yield`` sau khi response đã đi —
    commit hỏng (ràng buộc DEFERRABLE, mất kết nối) mà client vẫn nhận 200. Phép thử
    ``test_commit_hong_thi_khong_tra_200``.
    """
    return Depends(csdl(*vai_tro), scope="function")


def _csdl_khach(request: Request) -> Iterator[Connection]:
    with giao_dich(ROLE_KHACH, None, dia_chi_ip(request)) as ket_noi:
        yield ket_noi


def CsdlKhach():   # noqa: N802
    """Giao dịch bằng ``dis_khach`` cho trang tuyển dụng công khai — KHÔNG cần token. Role này không có quyền
    trên bảng nào, chỉ đọc hai view công khai (phép thử phân quyền 25)."""
    return Depends(_csdl_khach, scope="function")
