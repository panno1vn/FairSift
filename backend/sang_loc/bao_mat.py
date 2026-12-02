"""Băm mật khẩu, access token (JWT) và refresh token.

- Mật khẩu mới băm bằng **argon2id** (``thuat_toan_bam = 'argon2id'``); tài khoản cũ băm
  bcrypt vẫn đăng nhập được — cột ``thuat_toan_bam`` có để nâng cấp dần.
- Access token: JWT HS256, sống ngắn (mặc định 15 phút), mang ``sub`` (nguoi_dung_id), role
  đang dùng và danh sách role được phép. Mỗi request vẫn SET ROLE và RLS kiểm lại ở tầng
  database — token sai lệch cũng không vượt được lớp đó.
- Refresh token: chuỗi ngẫu nhiên 256 bit; database chỉ lưu SHA-256 của nó
  (``core.phien_dang_nhap.token_hash``), xoay vòng mỗi lần làm mới (``core.doi_phien``).
"""
from __future__ import annotations

import datetime as dt
import hashlib
import secrets
import uuid
from dataclasses import dataclass

import bcrypt
import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from .cau_hinh import cau_hinh

_ARGON2 = PasswordHasher()   # tham số mặc định của argon2-cffi (RFC 9106, cấu hình "low memory")
#: Băm sẵn một mật khẩu giả: tài khoản không tồn tại vẫn tốn đúng một lần kiểm, để thời gian
#: trả lời không lộ email nào đã đăng ký.
_BAM_GIA = _ARGON2.hash(secrets.token_urlsafe(16))
NHA_PHAT_HANH = "sang-loc-cv"


def bam_mat_khau(mat_khau: str) -> tuple[str, str]:
    """Trả (chuỗi băm, tên thuật toán) để ghi vào ``mat_khau_hash``, ``thuat_toan_bam``."""
    return _ARGON2.hash(mat_khau), "argon2id"


def kiem_mat_khau(mat_khau: str, chuoi_bam: str | None, thuat_toan: str | None) -> bool:
    if not chuoi_bam:
        try:
            _ARGON2.verify(_BAM_GIA, mat_khau)
        except VerificationError:
            pass
        return False
    try:
        if thuat_toan == "bcrypt":
            return bcrypt.checkpw(mat_khau.encode(), chuoi_bam.encode())
        if thuat_toan == "argon2id":
            return _ARGON2.verify(chuoi_bam, mat_khau)
    except (VerificationError, InvalidHashError, ValueError):
        return False
    return False


@dataclass(frozen=True)
class NguoiDangNhap:
    nguoi_dung_id: uuid.UUID
    vai_tro: str              # role database đang dùng cho request này
    cac_vai_tro: tuple[str, ...]


def tao_access_token(nguoi: NguoiDangNhap) -> tuple[str, int]:
    ch = cau_hinh()
    bay_gio = dt.datetime.now(dt.UTC)
    het_han = ch.jwt_phut * 60
    claims = {
        "iss": NHA_PHAT_HANH, "sub": str(nguoi.nguoi_dung_id), "vt": nguoi.vai_tro,
        "vts": list(nguoi.cac_vai_tro), "iat": bay_gio, "exp": bay_gio + dt.timedelta(seconds=het_han),
        "jti": secrets.token_hex(8),
    }
    return jwt.encode(claims, ch.khoa_jwt.get_secret_value(), algorithm="HS256"), het_han


def doc_access_token(token: str) -> NguoiDangNhap:
    """Ném ``jwt.InvalidTokenError`` nếu token sai, hết hạn hay thiếu trường."""
    ch = cau_hinh()
    d = jwt.decode(token, ch.khoa_jwt.get_secret_value(), algorithms=["HS256"], issuer=NHA_PHAT_HANH,
                   options={"require": ["exp", "iat", "sub", "iss"]})
    vt, vts = d.get("vt"), tuple(d.get("vts") or ())
    if not isinstance(vt, str) or vt not in vts:
        raise jwt.InvalidTokenError("vai trò trong token không hợp lệ")
    return NguoiDangNhap(uuid.UUID(d["sub"]), vt, vts)


def tao_refresh_token() -> tuple[str, bytes, dt.datetime]:
    """Trả (token gửi cho client, SHA-256 để lưu, thời điểm hết hạn)."""
    token = secrets.token_urlsafe(32)
    return token, bam_refresh_token(token), dt.datetime.now(dt.UTC) + dt.timedelta(days=cau_hinh().lam_moi_ngay)


def bam_refresh_token(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()
