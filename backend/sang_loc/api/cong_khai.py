"""Trang tuyển dụng công khai — người CHƯA đăng nhập (bấm link từ TopCV, LinkedIn… sang).

Chạy bằng role ``dis_khach``: không có quyền trên bảng nào, chỉ đọc ``tuyen_dung.v_tin_cong_khai`` và
``tuyen_dung.v_tieu_chi_cong_khai`` — tin đang đăng, còn hạn, đúng các cột in trên tin, không có trọng số
(phép thử phân quyền 25). Ứng tuyển: đăng nhập rồi ``POST /don`` (nhận ``nguon`` lấy từ link), hoặc "ứng tuyển
nhanh" không cần tài khoản (``core.ung_tuyen_nhanh``, phép thử 27) — đơn chỉ có khi người nộp bấm đường dẫn trong thư.
"""
from __future__ import annotations

import hashlib

import sqlalchemy as sa
from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from pydantic import TypeAdapter, ValidationError, EmailStr
from sqlalchemy.engine import Connection

from ..cau_hinh import cau_hinh
from ..csdl import giao_dich_xac_thuc
from ..luu_tru import khoa_moi, kho_tep
from .don import NguonUngTuyen
from .ho_so import nhan_dinh_dang
from .loi import LoiNghiepVu
from .phu_thuoc import CsdlKhach
from .tan_suat import gioi_han

router = APIRouter(prefix="/cong-khai", tags=["Trang tuyển dụng công khai"])

#: Xem tin: 120 yêu cầu / phút / IP. Ứng tuyển nhanh tạo tài khoản và gửi thư: 5 lần / giờ / IP.
gioi_han_tan_suat = gioi_han(120, 60)
gioi_han_ung_tuyen_nhanh = gioi_han(5, 3600, "Bạn đã gửi nhiều hồ sơ từ máy này; thử lại sau một giờ")
_EMAIL = TypeAdapter(EmailStr)
_NGUON = TypeAdapter(NguonUngTuyen)


@router.get("/viec-lam", dependencies=[Depends(gioi_han_tan_suat)])
def danh_sach(kn: Connection = CsdlKhach(), q: str | None = Query(None, max_length=100),
              gioi_han: int = Query(50, ge=1, le=200), bo_qua: int = Query(0, ge=0)) -> list[dict]:
    dk, ts = "true", {"gh": gioi_han, "bq": bo_qua}
    if q and q.strip():
        dk = "core.bo_dau(tieu_de) ILIKE '%' || core.bo_dau(:q) || '%'"
        ts["q"] = q.strip()
    return [dict(r) for r in kn.execute(sa.text(f"""
        SELECT vi_tri_id, ma_vi_tri, tieu_de, ten_phong_ban, dia_diem, so_luong_can_tuyen,
               muc_luong_tu, muc_luong_den, han_nop_ho_so, ngay_dang
          FROM tuyen_dung.v_tin_cong_khai WHERE {dk}
         ORDER BY ngay_dang DESC NULLS LAST, tieu_de LIMIT :gh OFFSET :bq"""), ts).mappings()]


@router.get("/viec-lam/{ma_vi_tri}", dependencies=[Depends(gioi_han_tan_suat)])
def chi_tiet(ma_vi_tri: str, kn: Connection = CsdlKhach()) -> dict:
    tin = kn.execute(sa.text("SELECT * FROM tuyen_dung.v_tin_cong_khai WHERE ma_vi_tri = :ma"),
                     {"ma": ma_vi_tri}).mappings().first()
    if tin is None:
        # Tin nháp, đã đóng, quá hạn cũng trả 404: người ngoài không biết được tin có tồn tại hay không.
        raise LoiNghiepVu(404, "khong_tim_thay", "Tin tuyển dụng không tồn tại hoặc đã ngừng nhận hồ sơ")
    tieu_chi = [dict(r) for r in kn.execute(sa.text("""
        SELECT loai_tieu_chi, ky_nang, ngon_ngu, bac_hoc, muc_yeu_cau, bat_buoc, mo_ta
          FROM tuyen_dung.v_tieu_chi_cong_khai WHERE vi_tri_id = :id
         ORDER BY bat_buoc DESC, loai_tieu_chi, ky_nang"""), {"id": tin["vi_tri_id"]}).mappings()]
    return {**dict(tin), "tieu_chi": tieu_chi}


@router.post("/viec-lam/{ma_vi_tri}/ung-tuyen-nhanh", status_code=202,
             dependencies=[Depends(gioi_han_ung_tuyen_nhanh)])
async def ung_tuyen_nhanh(ma_vi_tri: str, ho_ten: str = Form(..., min_length=2, max_length=150),
                          email: str = Form(..., max_length=254), so_dien_thoai: str | None = Form(None, max_length=20),
                          nguon: str = Form("trang_cong_ty"), dong_y_xu_ly_dlcn: bool = Form(...),
                          tep: UploadFile = File(...)) -> dict:
    """Họ tên, email, CV, đồng ý xử lý dữ liệu → thư xác nhận tới email đó. Trả lời NHƯ NHAU dù email đã có tài khoản
    hay chưa (khi đã có, chỉ gửi thư nhắc đăng nhập) — không dò được email nào đã đăng ký."""
    if not dong_y_xu_ly_dlcn:
        raise LoiNghiepVu(422, "chua_dong_y", "Phải đồng ý cho xử lý dữ liệu cá nhân mới nộp được")
    try:
        email = str(_EMAIL.validate_python(email.strip()))
        nguon = _NGUON.validate_python(nguon)
    except ValidationError:
        raise LoiNghiepVu(422, "sai_dinh_dang", "Email hoặc kênh không hợp lệ") from None
    toi_da = cau_hinh().kich_thuoc_tep_toi_da
    du_lieu = await tep.read(toi_da + 1)
    if len(du_lieu) > toi_da:
        raise LoiNghiepVu(413, "tep_qua_lon", f"Tệp vượt quá {toi_da // (1024 * 1024)} MB")
    if not du_lieu:
        raise LoiNghiepVu(422, "tep_rong", "Tệp rỗng")
    dinh_dang = nhan_dinh_dang(du_lieu)
    khoa = khoa_moi(dinh_dang)
    with giao_dich_xac_thuc() as kn:
        kq = kn.execute(sa.text("""
            SELECT core.ung_tuyen_nhanh(:ma, :ten, :email, :sdt, :nguon,
                                        :ten_tep, :khoa, :dd, :kt, :bam, true)"""),
            {"ma": ma_vi_tri, "ten": ho_ten.strip(), "email": email, "sdt": so_dien_thoai, "nguon": nguon,
             "ten_tep": (tep.filename or f"cv.{dinh_dang}").replace("\x00", "")[-200:], "khoa": khoa,
             "dd": dinh_dang, "kt": len(du_lieu), "bam": hashlib.sha256(du_lieu).digest()}).scalar_one()
        if kq == "da_tao":
            # Ghi tệp TRONG giao dịch: ghi lỗi thì tài khoản vừa tạo bị rollback theo.
            kho_tep().luu(khoa, du_lieu)
    return {"thong_diep": f"Đã nhận. Kiểm tra hộp thư {email} và bấm đường dẫn trong thư để hoàn tất nộp hồ sơ."}

