"""Đăng nhập một lần (SSO) cho nhân viên qua OpenID Connect — Google hoặc Microsoft Entra ID (giai đoạn 4, phần còn lại).

Luồng mã cấp quyền (authorization code) + PKCE, máy chủ giữ ``client_secret``:

1. ``GET /xac-thuc/sso/bat-dau?tu=/tin`` — sinh ``state``, ``nonce``, ``code_verifier``; cất vào cookie ngắn hạn (JWT ký bằng
   khoá của hệ thống, httpOnly, SameSite=Lax — cookie phải đi theo lượt chuyển hướng từ Google về); chuyển sang trang đăng
   nhập của nhà cung cấp.
2. ``GET /xac-thuc/sso/callback?code&state`` — so ``state``; đổi ``code`` lấy ID token bằng kênh máy chủ ↔ nhà cung cấp
   (TLS; OpenID Connect Core 3.1.3.7 cho phép không kiểm chữ ký khi token nhận thẳng từ token endpoint — vẫn kiểm
   ``iss``, ``aud``, ``exp``, ``nonce``); lấy email ĐÃ XÁC MINH.
3. Tìm tài khoản trùng email bằng chính ``core.tai_khoan_dang_nhap`` của đăng nhập mật khẩu. Chỉ tài khoản **nhân viên**
   (có vai trò nội bộ đang hiệu lực), đang hoạt động, không bị khoá mới vào được — SSO không tạo tài khoản, không mở cửa cho
   tài khoản ứng viên; nhân viên được mời vẫn kích hoạt qua thư mời trước. Thành công: tạo phiên như đăng nhập mật khẩu
   (``core.ghi_dang_nhap``, ``core.tao_phien``, cookie refresh), chuyển về ``/dang-nhap?tu=…`` — giao diện tự làm mới phiên.

Mọi lỗi chuyển về ``/dang-nhap?sso_loi=<mã>``; giao diện hiện câu tương ứng. Không lưu token của nhà cung cấp.
"""
from __future__ import annotations

import base64
import datetime as dt
import hashlib
import json
import secrets
import urllib.parse
import urllib.request
from functools import lru_cache

import jwt
import sqlalchemy as sa
from fastapi import APIRouter, Cookie, Depends, Request
from fastapi.responses import RedirectResponse

from ..bao_mat import tao_refresh_token
from ..cau_hinh import CauHinh, cau_hinh
from ..csdl import giao_dich_xac_thuc
from ..nhat_ky import log
from .loi import LoiNghiepVu
from .phu_thuoc import dia_chi_ip
from .tan_suat import gioi_han
from .xac_thuc import _che_email, _chon_vai_tro, _duong_dan_cookie, _phat_token

router = APIRouter(prefix="/xac-thuc/sso", tags=["Xác thực"])
_log = log("api.sso")
COOKIE_SSO = "sang_loc_sso"
_NHA_PHAT_HANH_TRANG_THAI = "sang-loc-cv/sso-trang-thai"
_THOI_HAN_GIAY = 600
#: SSO chỉ dành cho nhân viên: token phát ra chỉ mang các vai trò nội bộ, kể cả khi tài khoản có thêm vai trò khác.
VAI_TRO_NOI_BO = ("dis_truong_bo_phan", "dis_tuyen_dung", "dis_quan_tri")
TEN_NHA_CUNG_CAP = {"google": "Google", "entra": "Microsoft"}


def _bat(ch: CauHinh) -> bool:
    return bool(ch.sso_client_id and ch.sso_client_secret.get_secret_value())


def _goc_issuer(ch: CauHinh) -> str:
    if ch.sso_nha_cung_cap == "entra":
        return f"https://login.microsoftonline.com/{ch.sso_tenant_id or 'organizations'}/v2.0"
    return "https://accounts.google.com"


@lru_cache(maxsize=4)
def _kham_pha(issuer: str) -> dict:
    """Tài liệu khám phá OpenID (địa chỉ trang đăng nhập, token endpoint, issuer chính thức)."""
    with urllib.request.urlopen(f"{issuer}/.well-known/openid-configuration", timeout=10) as r:
        return json.load(r)


def _doi_ma(token_endpoint: str, du_lieu: dict) -> dict:
    """Đổi mã cấp quyền lấy token — gọi thẳng từ máy chủ, không qua trình duyệt."""
    yc = urllib.request.Request(token_endpoint, data=urllib.parse.urlencode(du_lieu).encode(),
                                headers={"Content-Type": "application/x-www-form-urlencoded",
                                         "Accept": "application/json"})
    with urllib.request.urlopen(yc, timeout=15) as r:
        return json.load(r)


def _dia_chi_quay_ve(request: Request, ch: CauHinh) -> str:
    """Phải trùng từng ký tự với Redirect URI khai ở Google Cloud / Entra."""
    return f"{ch.dia_chi_giao_dien.rstrip('/')}{request.scope.get('root_path', '')}/xac-thuc/sso/callback"


def _tu_an_toan(tu: str | None) -> str:
    """Chỉ nhận đường dẫn trong cùng trang ("/tin/…"), chặn "//ten-mien-khac" và "https://…" (open redirect)."""
    if not tu or not tu.startswith("/") or tu.startswith("//") or "\\" in tu or len(tu) > 500:
        return "/"
    return tu


def _ve_dang_nhap(**tham_so: str) -> RedirectResponse:
    # Đường dẫn tương đối: trình duyệt về đúng tên miền đang dùng (localhost, devbox…).
    return RedirectResponse("/dang-nhap?" + urllib.parse.urlencode(tham_so), status_code=303)


def _loi(ma: str, request: Request, ly_do: str = "") -> RedirectResponse:
    _log.warning("SSO không thành: %s %s", ma, ly_do)
    r = _ve_dang_nhap(sso_loi=ma)
    r.delete_cookie(COOKIE_SSO, path=f"{request.scope.get('root_path', '')}/xac-thuc/sso")
    return r


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


@router.get("/trang-thai")
def trang_thai() -> dict:
    """Giao diện hỏi để biết có hiện nút "Đăng nhập bằng Google / Microsoft" không."""
    ch = cau_hinh()
    return {"bat": _bat(ch), "nha_cung_cap": TEN_NHA_CUNG_CAP[ch.sso_nha_cung_cap] if _bat(ch) else None}


@router.get("/bat-dau", dependencies=[Depends(gioi_han(30, 300))])
def bat_dau(request: Request, tu: str | None = None) -> RedirectResponse:
    ch = cau_hinh()
    if not _bat(ch):
        raise LoiNghiepVu(404, "sso_chua_bat", "Hệ thống chưa cấu hình đăng nhập một lần")
    tai_lieu = _kham_pha(_goc_issuer(ch))
    state, nonce, verifier = secrets.token_urlsafe(24), secrets.token_urlsafe(24), secrets.token_urlsafe(48)
    tham_so = {
        "client_id": ch.sso_client_id, "response_type": "code", "scope": "openid email profile",
        "redirect_uri": _dia_chi_quay_ve(request, ch), "state": state, "nonce": nonce,
        "code_challenge": _b64(hashlib.sha256(verifier.encode()).digest()), "code_challenge_method": "S256",
        "prompt": "select_account",
    }
    r = RedirectResponse(f"{tai_lieu['authorization_endpoint']}?{urllib.parse.urlencode(tham_so)}", status_code=303)
    het = dt.datetime.now(dt.UTC) + dt.timedelta(seconds=_THOI_HAN_GIAY)
    phieu = jwt.encode({"iss": _NHA_PHAT_HANH_TRANG_THAI, "exp": het, "s": state, "n": nonce, "v": verifier,
                        "tu": _tu_an_toan(tu)}, ch.khoa_jwt.get_secret_value(), algorithm="HS256")
    r.set_cookie(COOKIE_SSO, phieu, max_age=_THOI_HAN_GIAY, httponly=True, secure=ch.cookie_an_toan, samesite="lax",
                 path=f"{request.scope.get('root_path', '')}/xac-thuc/sso")
    return r


def _email_tu_id_token(id_token: str, ch: CauHinh, issuer: str, nonce: str) -> str:
    """Kiểm ID token (nhận thẳng từ token endpoint qua TLS) rồi trả email đã xác minh. Sai thì ``ValueError``."""
    claims = jwt.decode(id_token, options={"verify_signature": False})
    aud = claims.get("aud")
    if claims.get("iss") not in (issuer, issuer.removeprefix("https://")):
        raise ValueError("iss sai")
    if ch.sso_client_id not in (aud if isinstance(aud, list) else [aud]):
        raise ValueError("aud sai")
    if not isinstance(claims.get("exp"), (int, float)) or claims["exp"] < dt.datetime.now(dt.UTC).timestamp():
        raise ValueError("hết hạn")
    if not secrets.compare_digest(str(claims.get("nonce", "")), nonce):
        raise ValueError("nonce sai")
    if ch.sso_nha_cung_cap == "google":
        if claims.get("email_verified") is not True:
            raise PermissionError("email_chua_xac_minh")
        email = claims.get("email")
    else:   # Entra: email do tổ chức quản lý; tài khoản không có hộp thư thì dùng tên đăng nhập (UPN)
        email = claims.get("email") or claims.get("preferred_username")
    if not isinstance(email, str) or "@" not in email:
        raise PermissionError("email_chua_xac_minh")
    return email.strip()


@router.get("/callback", dependencies=[Depends(gioi_han(30, 300))])
def callback(request: Request, code: str | None = None, state: str | None = None, error: str | None = None,
             phieu: str | None = Cookie(default=None, alias=COOKIE_SSO)) -> RedirectResponse:
    ch = cau_hinh()
    if not _bat(ch):
        return _loi("sso_chua_bat", request)
    try:
        p = jwt.decode(phieu or "", ch.khoa_jwt.get_secret_value(), algorithms=["HS256"],
                       issuer=_NHA_PHAT_HANH_TRANG_THAI, options={"require": ["exp", "iss"]})
    except jwt.InvalidTokenError:
        return _loi("phien_sso", request, "thiếu / hết hạn cookie trạng thái")
    if not state or not secrets.compare_digest(state, str(p.get("s", ""))):
        return _loi("phien_sso", request, "state không khớp")
    if error or not code:
        return _loi("huy" if error == "access_denied" else "nha_cung_cap", request, error or "thiếu code")

    tai_lieu = _kham_pha(_goc_issuer(ch))
    try:
        token = _doi_ma(tai_lieu["token_endpoint"], {
            "grant_type": "authorization_code", "code": code, "redirect_uri": _dia_chi_quay_ve(request, ch),
            "client_id": ch.sso_client_id, "client_secret": ch.sso_client_secret.get_secret_value(),
            "code_verifier": p["v"]})
        email = _email_tu_id_token(token.get("id_token", ""), ch, tai_lieu["issuer"], p["n"])
    except PermissionError as e:
        return _loi(str(e), request)
    except (OSError, ValueError, KeyError, jwt.InvalidTokenError) as e:
        return _loi("nha_cung_cap", request, repr(e))

    mien = [m.strip().lower() for m in ch.sso_ten_mien.split(",") if m.strip()]
    if mien and email.rpartition("@")[2].lower() not in mien:
        return _loi("ten_mien", request, _che_email(email))

    ip = dia_chi_ip(request)
    with giao_dich_xac_thuc() as kn:
        tk = kn.execute(sa.text("SELECT * FROM core.tai_khoan_dang_nhap(:email)"), {"email": email}).mappings().first()
    noi_bo = [v for v in (tk["vai_tro"] if tk else []) if v in VAI_TRO_NOI_BO]
    if not noi_bo:
        return _loi("khong_co_tai_khoan_noi_bo", request, _che_email(email))
    if tk["trang_thai"] != "dang_hoat_dong" or (tk["khoa_den"] is not None and tk["khoa_den"] > dt.datetime.now(dt.UTC)):
        return _loi("bi_khoa", request, _che_email(email))

    vai_tro, cac_vai_tro = _chon_vai_tro(noi_bo, None)
    refresh, refresh_bam, het_han = tao_refresh_token()
    with giao_dich_xac_thuc() as kn:
        kn.execute(sa.text("SELECT core.ghi_dang_nhap(:id, :email, true, CAST(:ip AS inet))"),
                   {"id": tk["nguoi_dung_id"], "email": email, "ip": ip})
        kn.execute(sa.text("SELECT core.tao_phien(:id, :bam, :het, CAST(:ip AS inet), :tb)"),
                   {"id": tk["nguoi_dung_id"], "bam": refresh_bam, "het": het_han, "ip": ip,
                    "tb": f"SSO {TEN_NHA_CUNG_CAP[ch.sso_nha_cung_cap]} · {request.headers.get('user-agent', '')}"[:500]})
    r = _ve_dang_nhap(tu=p.get("tu") or "/")
    _phat_token(request, r, tk["nguoi_dung_id"], vai_tro, cac_vai_tro, refresh)
    r.delete_cookie(COOKIE_SSO, path=f"{request.scope.get('root_path', '')}/xac-thuc/sso")
    _log.info("SSO %s: %s đăng nhập", ch.sso_nha_cung_cap, _che_email(email))
    return r
