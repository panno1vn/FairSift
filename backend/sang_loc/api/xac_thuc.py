"""Đăng ký, đăng nhập, làm mới phiên, đăng xuất, đổi vai trò, thông tin của tôi.

Bốn thao tác đầu chạy TRƯỚC khi biết người dùng là ai, nên đi qua các hàm SECURITY DEFINER
(``giao_dich_xac_thuc``, phép thử phân quyền 17). Mật khẩu kiểm ở đây (argon2id / bcrypt),
không gửi xuống database.

Refresh token trả hai đường: trong thân JSON (ứng dụng di động, script) và cookie
``httpOnly`` chỉ gửi tới ``/xac-thuc`` (trình duyệt — JavaScript không đọc được).
"""
from __future__ import annotations

import datetime as dt
import hashlib
import uuid

import sqlalchemy as sa
from fastapi import APIRouter, Cookie, Depends, Request, Response
from pydantic import BaseModel, EmailStr, Field

from ..bao_mat import (
    NguoiDangNhap,
    bam_mat_khau,
    bam_refresh_token,
    kiem_mat_khau,
    tao_access_token,
    tao_refresh_token,
)
from ..cau_hinh import cau_hinh
from ..csdl import ROLE_NGUOI_DUNG, giao_dich_xac_thuc
from ..nhat_ky import log
from .loi import LoiNghiepVu
from .phu_thuoc import UNG_VIEN, Csdl, PhienLamViec, dia_chi_ip
from .tan_suat import gioi_han

router = APIRouter(prefix="/xac-thuc", tags=["Xác thực"])
_log = log("api.xac_thuc")
COOKIE = "sang_loc_lam_moi"
#: Không chỉ định vai trò thì lấy vai trò đứng trước trong danh sách này.
UU_TIEN_VAI_TRO = ("dis_truong_bo_phan", "dis_tuyen_dung", "dis_quan_tri", "dis_ung_vien")


class YeuCauDangKy(BaseModel):
    ho_ten: str = Field(min_length=2, max_length=150)
    email: EmailStr
    mat_khau: str = Field(min_length=10, max_length=128)
    #: Luật Bảo vệ dữ liệu cá nhân 2025 (Điều 25 khoản 1 điểm b): phải đồng ý mới đăng ký được.
    dong_y_xu_ly_dlcn: bool


class YeuCauDangNhap(BaseModel):
    email: str = Field(max_length=254)
    mat_khau: str = Field(max_length=128)
    #: Role database muốn dùng (ví dụ ``dis_tuyen_dung``); bỏ trống thì hệ thống chọn.
    vai_tro: str | None = None


class YeuCauLamMoi(BaseModel):
    refresh_token: str | None = None


class YeuCauDoiVaiTro(BaseModel):
    vai_tro: str


class YeuCauQuenMatKhau(BaseModel):
    email: str = Field(max_length=254)


class YeuCauMa(BaseModel):
    #: Mã trong đường dẫn của thư (``secrets.token_urlsafe(32)``, 43 ký tự).
    ma: str = Field(min_length=20, max_length=100)


class YeuCauDatMatKhau(YeuCauMa):
    mat_khau: str = Field(min_length=10, max_length=128)
    #: Hồ sơ chuyên viên nhập hộ chưa đồng ý xử lý dữ liệu trên hệ thống: kích hoạt phải kèm đồng ý.
    dong_y_xu_ly_dlcn: bool = False


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    het_han_sau_giay: int
    refresh_token: str | None = None
    vai_tro: str
    cac_vai_tro: list[str]


class TokenSauDatMatKhau(Token):
    #: Ứng tuyển nhanh: đơn vừa tạo khi người nộp bấm đường dẫn (None nếu tin đã ngừng nhận hồ sơ).
    don_id: uuid.UUID | None = None


def _bam_ma(ma: str) -> bytes:
    return hashlib.sha256(ma.encode()).digest()


def _che_email(email: str) -> str:
    ten, _, mien = email.partition("@")
    return f"{ten[:1]}***@{mien}"


def _chon_vai_tro(cac_vai_tro: list[str], muon: str | None) -> tuple[str, tuple[str, ...]]:
    duoc = tuple(v for v in UU_TIEN_VAI_TRO if v in cac_vai_tro and v in ROLE_NGUOI_DUNG)
    if not duoc:
        raise LoiNghiepVu(403, "khong_co_vai_tro", "Tài khoản chưa được gán vai trò nào đang hiệu lực")
    if muon is None:
        return duoc[0], duoc
    if muon not in duoc:
        raise LoiNghiepVu(403, "khong_co_quyen", "Tài khoản không có vai trò này")
    return muon, duoc


def _duong_dan_cookie(request: Request) -> str:
    """Cookie chỉ gửi tới các endpoint xác thực. Có tiền tố (API mount dưới /api) thì đường dẫn công khai
    là /api/xac-thuc — lấy từ root_path, để trình duyệt gửi đúng cookie."""
    return f"{request.scope.get('root_path', '')}/xac-thuc"


def _phat_token(request: Request, response: Response, nguoi_dung_id: uuid.UUID, vai_tro: str,
                cac_vai_tro: tuple[str, ...], refresh: str | None) -> Token:
    access, giay = tao_access_token(NguoiDangNhap(nguoi_dung_id, vai_tro, cac_vai_tro))
    if refresh:
        response.set_cookie(COOKIE, refresh, max_age=cau_hinh().lam_moi_ngay * 86400, httponly=True,
                            secure=cau_hinh().cookie_an_toan, samesite="strict", path=_duong_dan_cookie(request))
    return Token(access_token=access, het_han_sau_giay=giay, refresh_token=refresh,
                 vai_tro=vai_tro, cac_vai_tro=list(cac_vai_tro))


@router.post("/dang-ky", status_code=201, response_model=Token)
def dang_ky(yc: YeuCauDangKy, request: Request, response: Response) -> Token:
    if not yc.dong_y_xu_ly_dlcn:
        raise LoiNghiepVu(422, "chua_dong_y", "Phải đồng ý cho xử lý dữ liệu cá nhân mới đăng ký được")
    bam, thuat_toan = bam_mat_khau(yc.mat_khau)
    refresh, refresh_bam, het_han = tao_refresh_token()
    with giao_dich_xac_thuc() as kn:
        try:
            nguoi_dung_id = kn.execute(
                sa.text("SELECT core.dang_ky_ung_vien(:ho_ten, :email, :bam, :tt, true)"),
                {"ho_ten": yc.ho_ten, "email": yc.email, "bam": bam, "tt": thuat_toan}).scalar_one()
        except sa.exc.IntegrityError as e:
            if getattr(e.orig, "sqlstate", None) == "23505":
                raise LoiNghiepVu(409, "email_da_dung", "Email này đã được đăng ký") from None
            raise
        kn.execute(sa.text("SELECT core.tao_phien(:id, :bam, :het, CAST(:ip AS inet), :tb)"),
                   {"id": nguoi_dung_id, "bam": refresh_bam, "het": het_han,
                    "ip": dia_chi_ip(request), "tb": request.headers.get("user-agent")})
    _log.info("đăng ký ứng viên mới", extra={"them": {"nguoi_dung_id": str(nguoi_dung_id)}})
    return _phat_token(request, response, nguoi_dung_id, "dis_ung_vien", ("dis_ung_vien",), refresh)


@router.post("/dang-nhap", response_model=Token)
def dang_nhap(yc: YeuCauDangNhap, request: Request, response: Response) -> Token:
    ip = dia_chi_ip(request)
    with giao_dich_xac_thuc() as kn:
        tk = kn.execute(sa.text("SELECT * FROM core.tai_khoan_dang_nhap(:email)"),
                        {"email": yc.email}).mappings().first()
        dung = kiem_mat_khau(yc.mat_khau, tk["mat_khau_hash"] if tk else None,
                             tk["thuat_toan_bam"] if tk else None)
        bi_khoa = tk is not None and (
            tk["trang_thai"] != "dang_hoat_dong"
            or (tk["khoa_den"] is not None and tk["khoa_den"] > dt.datetime.now(dt.UTC)))
        kn.execute(sa.text("SELECT core.ghi_dang_nhap(:id, :email, :ok, CAST(:ip AS inet))"),
                   {"id": tk["nguoi_dung_id"] if tk else None, "email": yc.email,
                    "ok": dung and not bi_khoa, "ip": ip})
    # Ghi lần đăng nhập (kể cả lần sai) đã commit ở trên; giờ mới báo lỗi.
    if not dung:
        raise LoiNghiepVu(401, "sai_thong_tin", "Email hoặc mật khẩu không đúng")
    if bi_khoa:
        raise LoiNghiepVu(403, "tai_khoan_bi_khoa",
                          "Tài khoản đang bị khoá hoặc chưa kích hoạt; thử lại sau hoặc liên hệ quản trị viên")
    vai_tro, cac_vai_tro = _chon_vai_tro(tk["vai_tro"], yc.vai_tro)
    refresh, refresh_bam, het_han = tao_refresh_token()
    with giao_dich_xac_thuc() as kn:
        kn.execute(sa.text("SELECT core.tao_phien(:id, :bam, :het, CAST(:ip AS inet), :tb)"),
                   {"id": tk["nguoi_dung_id"], "bam": refresh_bam, "het": het_han, "ip": ip,
                    "tb": request.headers.get("user-agent")})
    return _phat_token(request, response, tk["nguoi_dung_id"], vai_tro, cac_vai_tro, refresh)


@router.post("/lam-moi", response_model=Token)
def lam_moi(request: Request, response: Response, yc: YeuCauLamMoi | None = None,
            cookie: str | None = Cookie(default=None, alias=COOKIE),
            vai_tro: str | None = None) -> Token:
    token_cu = (yc.refresh_token if yc else None) or cookie
    if not token_cu:
        raise LoiNghiepVu(401, "chua_dang_nhap", "Thiếu refresh token")
    refresh, refresh_bam, het_han = tao_refresh_token()
    with giao_dich_xac_thuc() as kn:
        kq = kn.execute(sa.text("SELECT * FROM core.doi_phien(:cu, :moi, :het)"),
                        {"cu": bam_refresh_token(token_cu), "moi": refresh_bam, "het": het_han}
                        ).mappings().first()
    if kq is None:
        response.delete_cookie(COOKIE, path=_duong_dan_cookie(request))
        raise LoiNghiepVu(401, "phien_het_han", "Phiên đăng nhập đã hết hạn hoặc bị thu hồi")
    vt, cac_vai_tro = _chon_vai_tro(kq["vai_tro"], vai_tro)
    return _phat_token(request, response, kq["nguoi_dung_id"], vt, cac_vai_tro, refresh)


@router.post("/dang-xuat", status_code=204)
def dang_xuat(request: Request, response: Response, yc: YeuCauLamMoi | None = None,
              cookie: str | None = Cookie(default=None, alias=COOKIE)) -> Response:
    token = (yc.refresh_token if yc else None) or cookie
    if token:
        with giao_dich_xac_thuc() as kn:
            kn.execute(sa.text("SELECT core.thu_hoi_phien(:bam)"), {"bam": bam_refresh_token(token)})
    response.delete_cookie(COOKIE, path=_duong_dan_cookie(request))
    response.status_code = 204
    return response


@router.post("/doi-vai-tro", response_model=Token)
def doi_vai_tro(yc: YeuCauDoiVaiTro, request: Request, response: Response, pl: PhienLamViec = Csdl()) -> Token:
    """Người có nhiều vai trò (ví dụ trưởng bộ phận kiêm chuyên viên) chuyển role cho các
    request sau. Danh sách role lấy từ token; làm mới phiên thì danh sách được đọc lại."""
    if yc.vai_tro not in pl.nguoi.cac_vai_tro:
        raise LoiNghiepVu(403, "khong_co_quyen", "Tài khoản không có vai trò này")
    return _phat_token(request, response, pl.nguoi.nguoi_dung_id, yc.vai_tro, pl.nguoi.cac_vai_tro, None)


@router.get("/toi")
def toi(pl: PhienLamViec = Csdl()) -> dict:
    """Tài khoản đang đăng nhập và quyền ở tầng ứng dụng (để giao diện ẩn / hiện nút)."""
    nd = pl.ket_noi.execute(sa.text(
        "SELECT nguoi_dung_id, ho_ten, email, trang_thai, ngay_xac_minh_email IS NOT NULL AS email_da_xac_minh "
        "FROM core.nguoi_dung WHERE nguoi_dung_id = core.nguoi_dung_hien_tai()")).mappings().first()
    quyen = pl.ket_noi.execute(sa.text(
        "SELECT DISTINCT ma_quyen FROM core.quyen_cua(core.nguoi_dung_hien_tai()) ORDER BY 1")).scalars().all()
    return {**(dict(nd) if nd else {"nguoi_dung_id": pl.nguoi.nguoi_dung_id}),
            "vai_tro": pl.nguoi.vai_tro, "cac_vai_tro": list(pl.nguoi.cac_vai_tro), "quyen": quyen}


# ------------------------------------------------- đường dẫn trong thư (giai đoạn 2)

@router.post("/quen-mat-khau", status_code=202, dependencies=[Depends(gioi_han(5, 900))])
def quen_mat_khau(yc: YeuCauQuenMatKhau) -> dict:
    """Luôn trả cùng một câu, dù email có tài khoản hay không (không dò được email nào đã đăng ký)."""
    with giao_dich_xac_thuc() as kn:
        kn.execute(sa.text("SELECT core.yeu_cau_dat_lai_mat_khau(:e)"), {"e": yc.email.strip()})
    return {"thong_diep": "Nếu email này có tài khoản, thư đặt mật khẩu đã được gửi tới. Đường dẫn có hiệu lực 1 giờ."}


@router.get("/ma/{ma}", dependencies=[Depends(gioi_han(30, 300))])
def xem_ma(ma: str) -> dict:
    """Thông tin cho trang đặt mật khẩu / xác nhận (không tiêu mã)."""
    with giao_dich_xac_thuc() as kn:
        r = kn.execute(sa.text("SELECT * FROM core.xem_ma_xac_thuc(:bam)"), {"bam": _bam_ma(ma)}).mappings().first()
    if r is None or not r["con_hieu_luc"]:
        raise LoiNghiepVu(410, "het_hieu_luc", "Đường dẫn đã hết hạn hoặc đã được dùng — hãy yêu cầu thư mới")
    return {"muc_dich": r["muc_dich"], "ho_ten": r["ho_ten"], "email": _che_email(r["email"]),
            "can_dong_y": r["can_dong_y"], "tieu_de_tin": r["tieu_de_tin"], "la_nhan_vien": r["la_nhan_vien"]}


@router.post("/dat-mat-khau", response_model=TokenSauDatMatKhau, dependencies=[Depends(gioi_han(10, 900))])
def dat_mat_khau(yc: YeuCauDatMatKhau, request: Request, response: Response) -> TokenSauDatMatKhau:
    """Quên mật khẩu, kích hoạt hồ sơ nhập hộ, xác nhận ứng tuyển nhanh: đặt mật khẩu bằng mã trong thư rồi đăng nhập
    luôn (bấm được đường dẫn gửi tới email là sở hữu email đó). Mọi phiên cũ của tài khoản bị thu hồi."""
    bam, thuat_toan = bam_mat_khau(yc.mat_khau)
    refresh, refresh_bam, het_han = tao_refresh_token()
    with giao_dich_xac_thuc() as kn:
        r = kn.execute(sa.text("SELECT * FROM core.dat_mat_khau_bang_ma(:ma, :bam, :tt, :dy)"),
                       {"ma": _bam_ma(yc.ma), "bam": bam, "tt": thuat_toan, "dy": yc.dong_y_xu_ly_dlcn}
                       ).mappings().one()
        kn.execute(sa.text("SELECT core.tao_phien(:id, :bam, :het, CAST(:ip AS inet), :tb)"),
                   {"id": r["nguoi_dung_id"], "bam": refresh_bam, "het": het_han, "ip": dia_chi_ip(request),
                    "tb": request.headers.get("user-agent")})
    vai_tro, cac_vai_tro = _chon_vai_tro(r["vai_tro"], None)
    tok = _phat_token(request, response, r["nguoi_dung_id"], vai_tro, cac_vai_tro, refresh)
    _log.info("đặt mật khẩu bằng mã", extra={"them": {"nguoi_dung_id": str(r["nguoi_dung_id"]),
                                                       "co_don": r["don_id"] is not None}})
    return TokenSauDatMatKhau(**tok.model_dump(), don_id=r["don_id"])


@router.post("/xac-minh-email", dependencies=[Depends(gioi_han(30, 300))])
def xac_minh_email(yc: YeuCauMa) -> dict:
    with giao_dich_xac_thuc() as kn:
        ok = kn.execute(sa.text("SELECT core.xac_minh_email_bang_ma(:bam)"), {"bam": _bam_ma(yc.ma)}).scalar_one()
    if not ok:
        raise LoiNghiepVu(410, "het_hieu_luc", "Đường dẫn xác minh đã hết hạn hoặc đã được dùng")
    return {"da_xac_minh": True}


@router.post("/gui-lai-xac-minh")
def gui_lai_xac_minh(pl: PhienLamViec = Csdl(UNG_VIEN)) -> dict:
    """Đã xác minh rồi hoặc vừa gửi trong 5 phút thì không gửi thêm (``da_gui`` = false)."""
    return {"da_gui": pl.ket_noi.execute(sa.text("SELECT core.gui_lai_xac_minh()")).scalar_one()}



# ------------------------------------------------- ứng viên tự xoá dữ liệu (0017)

class YeuCauXoaDuLieu(BaseModel):
    mat_khau: str = Field(max_length=128)
    #: Gõ đúng chữ XOA — chặn bấm nhầm (không hoàn tác được).
    xac_nhan: str = Field(max_length=10)


@router.post("/xoa-du-lieu", dependencies=[Depends(gioi_han(5, 900))])
def xoa_du_lieu(yc: YeuCauXoaDuLieu, request: Request, response: Response,
                pl: PhienLamViec = Csdl(UNG_VIEN)) -> dict:
    """Ứng viên tự yêu cầu xoá dữ liệu (Luật Bảo vệ dữ liệu cá nhân 2025, Điều 4): ẩn danh ngay bằng ``core.xoa_du_lieu_cua_toi`` — tài khoản,
    CV, liên hệ, phiên; tệp CV gốc bị worker xoá ở lượt dọn tệp kế tiếp. Đơn đã khép, điểm, quyết định giữ dưới dạng ẩn
    danh cho thống kê. Còn đơn chưa khép thì 409. KHÔNG hoàn tác được — đòi lại mật khẩu và chữ XOA."""
    if yc.xac_nhan.strip().upper() != "XOA":
        raise LoiNghiepVu(422, "chua_xac_nhan", "Gõ XOA để xác nhận xoá dữ liệu")
    kn = pl.ket_noi
    email = kn.execute(sa.text("SELECT email FROM core.nguoi_dung WHERE nguoi_dung_id = core.nguoi_dung_hien_tai()")
                       ).scalar()
    with giao_dich_xac_thuc() as kx:
        tk = kx.execute(sa.text("SELECT * FROM core.tai_khoan_dang_nhap(:email)"), {"email": email}).mappings().first()
    if not tk or not kiem_mat_khau(yc.mat_khau, tk["mat_khau_hash"], tk["thuat_toan_bam"]):
        # 422, không phải 401: giao diện coi 401 là hết phiên và đăng xuất.
        raise LoiNghiepVu(422, "sai_mat_khau", "Mật khẩu không đúng")
    try:
        with kn.begin_nested():
            kq = kn.execute(sa.text("SELECT core.xoa_du_lieu_cua_toi()")).scalar_one()
    except sa.exc.DBAPIError as e:
        diag = getattr(e.orig, "diag", None)
        if diag is not None and diag.message_hint == "con_don_chua_khep":
            raise LoiNghiepVu(409, "con_don_chua_khep", diag.message_primary) from None
        raise
    _log.info("ứng viên tự xoá dữ liệu", extra={"them": {"so_cv": kq.get("so_cv")}})
    response.delete_cookie(COOKIE, path=_duong_dan_cookie(request))
    return {"da_xoa": True, **kq}
