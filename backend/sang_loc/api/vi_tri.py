"""Tin tuyển dụng, tiêu chí sàng lọc, duyệt tin, và danh mục dùng để khai tiêu chí.

Ai thấy tin nào do RLS quyết định (``13_rls.sql``): ứng viên chỉ thấy tin đang đăng (và tin
mình đã nộp), chuyên viên / trưởng bộ phận chỉ thấy tin trong phạm vi phòng ban của mình.
Endpoint không tự lọc lại — lọc hai lần dễ lệch nhau.
"""
from __future__ import annotations

import datetime as dt
import decimal
import secrets
import uuid
from typing import Literal

import sqlalchemy as sa
from fastapi import APIRouter, Query
from pydantic import BaseModel, Field, model_validator

from ..csdl import kiem_rang_buoc_ngay
from ..trang_thai import CHUYEN_VI_TRI, duoc_chuyen_vi_tri
from .loi import LoiNghiepVu
from .phu_thuoc import NOI_BO, TRUONG_BO_PHAN, TUYEN_DUNG, Csdl, PhienLamViec

router = APIRouter(tags=["Tin tuyển dụng"])

_COT_VI_TRI = ("vi_tri_id, ma_vi_tri, tieu_de, phong_ban_id, mo_ta_cong_viec, yeu_cau, quyen_loi, "
               "so_luong_can_tuyen, muc_luong_tu, muc_luong_den, dia_diem, han_nop_ho_so, "
               "trang_thai, ly_do_tu_choi, ngay_dang, ngay_tao")


class NoiDungViTri(BaseModel):
    tieu_de: str = Field(min_length=1, max_length=200)
    mo_ta_cong_viec: str = Field(min_length=1, max_length=20000)
    yeu_cau: str | None = Field(None, max_length=20000)
    quyen_loi: str | None = Field(None, max_length=20000)
    so_luong_can_tuyen: int = Field(1, ge=1, le=1000)
    muc_luong_tu: int | None = Field(None, ge=0)
    muc_luong_den: int | None = Field(None, ge=0)
    dia_diem: str | None = Field(None, max_length=300)
    han_nop_ho_so: dt.date | None = None


class TaoViTri(NoiDungViTri):
    phong_ban_id: uuid.UUID
    ma_vi_tri: str | None = Field(None, pattern=r"^[A-Za-z0-9_\-]{3,40}$")


class SuaViTri(BaseModel):
    tieu_de: str | None = Field(None, min_length=1, max_length=200)
    mo_ta_cong_viec: str | None = Field(None, min_length=1, max_length=20000)
    yeu_cau: str | None = Field(None, max_length=20000)
    quyen_loi: str | None = Field(None, max_length=20000)
    so_luong_can_tuyen: int | None = Field(None, ge=1, le=1000)
    muc_luong_tu: int | None = Field(None, ge=0)
    muc_luong_den: int | None = Field(None, ge=0)
    dia_diem: str | None = Field(None, max_length=300)
    han_nop_ho_so: dt.date | None = None


class TieuChi(BaseModel):
    loai_tieu_chi: Literal["ky_nang", "kinh_nghiem", "hoc_van", "ngoai_ngu"]
    ky_nang_id: uuid.UUID | None = None
    ngon_ngu_id: uuid.UUID | None = None
    bac_id: uuid.UUID | None = None
    #: Số năm kinh nghiệm (kinh_nghiem), bậc ngoại ngữ, mức thành thạo…
    muc_yeu_cau: decimal.Decimal | None = Field(None, ge=0, le=9999)
    bat_buoc: bool = False
    trong_so: decimal.Decimal = Field(ge=0, le=1)
    mo_ta: str | None = Field(None, max_length=500)

    @model_validator(mode="after")
    def _dung_tham_chieu(self) -> "TieuChi":
        can = {"ky_nang": "ky_nang_id", "ngon_ngu": "ngon_ngu_id", "hoc_van": "bac_id"}.get(self.loai_tieu_chi)
        if can and getattr(self, can) is None:
            raise ValueError(f"tiêu chí {self.loai_tieu_chi} cần {can}")
        if self.loai_tieu_chi == "kinh_nghiem" and self.muc_yeu_cau is None:
            raise ValueError("tiêu chí kinh_nghiem cần muc_yeu_cau (số năm)")
        return self


class DuyetViTri(BaseModel):
    dong_y: bool
    ly_do: str | None = Field(None, max_length=2000)


class DoiTrangThaiViTri(BaseModel):
    trang_thai: Literal["nhap", "cho_duyet", "tam_dung", "dang_dang", "da_dong"]


def _mot_vi_tri(pl: PhienLamViec, vi_tri_id: uuid.UUID) -> dict:
    d = pl.ket_noi.execute(sa.text(f"SELECT {_COT_VI_TRI} FROM tuyen_dung.vi_tri_tuyen_dung "
                                   "WHERE vi_tri_id = :id"), {"id": vi_tri_id}).mappings().first()
    if d is None:
        raise LoiNghiepVu(404, "khong_tim_thay", "Không tìm thấy tin tuyển dụng")
    return dict(d)


def _tieu_chi(pl: PhienLamViec, vi_tri_id: uuid.UUID) -> list[dict]:
    return [dict(r) for r in pl.ket_noi.execute(sa.text("""
        SELECT tc.tieu_chi_id, tc.loai_tieu_chi, tc.ky_nang_id, kn.ten_chuan AS ky_nang,
               tc.ngon_ngu_id, nn.ten_ngon_ngu AS ngon_ngu, tc.bac_id, b.ten_bac AS bac_hoc,
               tc.muc_yeu_cau, tc.bat_buoc, tc.trong_so, tc.mo_ta
          FROM tuyen_dung.tieu_chi_sang_loc tc
          LEFT JOIN danh_muc.ky_nang kn ON kn.ky_nang_id = tc.ky_nang_id
          LEFT JOIN danh_muc.ngon_ngu nn ON nn.ngon_ngu_id = tc.ngon_ngu_id
          LEFT JOIN danh_muc.bac_hoc_van b ON b.bac_id = tc.bac_id
         WHERE tc.vi_tri_id = :id
         ORDER BY tc.bat_buoc DESC, tc.loai_tieu_chi, kn.ten_chuan"""), {"id": vi_tri_id}).mappings()]


@router.get("/vi-tri")
def danh_sach(pl: PhienLamViec = Csdl(),
              trang_thai: str | None = None,
              q: str | None = Query(None, max_length=100),
              gioi_han: int = Query(50, ge=1, le=200),
              bo_qua: int = Query(0, ge=0)) -> list[dict]:
    dk, ts = ["true"], {"gh": gioi_han, "bq": bo_qua}
    if trang_thai:
        dk.append("trang_thai::text = :tt")
        ts["tt"] = trang_thai
    if q:
        dk.append("core.bo_dau(tieu_de) ILIKE '%' || core.bo_dau(:q) || '%'")
        ts["q"] = q
    rows = pl.ket_noi.execute(sa.text(
        f"SELECT vi_tri_id, ma_vi_tri, tieu_de, phong_ban_id, dia_diem, so_luong_can_tuyen, "
        f"muc_luong_tu, muc_luong_den, han_nop_ho_so, trang_thai, ngay_dang "
        f"FROM tuyen_dung.vi_tri_tuyen_dung WHERE {' AND '.join(dk)} "
        f"ORDER BY ngay_dang DESC NULLS LAST, ngay_tao DESC LIMIT :gh OFFSET :bq"), ts).mappings()
    return [dict(r) for r in rows]


@router.get("/vi-tri/{vi_tri_id}")
def chi_tiet(vi_tri_id: uuid.UUID, pl: PhienLamViec = Csdl()) -> dict:
    vt = _mot_vi_tri(pl, vi_tri_id)
    # Như /don/{id}: giao diện chỉ hiện nút cho đúng các mũi tên vai trò này đi được (Hình 11).
    chuyen = sorted(CHUYEN_VI_TRI.get(pl.nguoi.vai_tro, {}).get(vt["trang_thai"], set()))
    return {**vt, "tieu_chi": _tieu_chi(pl, vi_tri_id), "chuyen_duoc": chuyen}


@router.get("/vi-tri/{vi_tri_id}/thong-ke")
def thong_ke(vi_tri_id: uuid.UUID, pl: PhienLamViec = Csdl(*NOI_BO)) -> dict:
    """Số đơn theo trạng thái — dòng tóm tắt đầu bảng xếp hạng (Hình 8)."""
    _mot_vi_tri(pl, vi_tri_id)
    theo = dict(pl.ket_noi.execute(sa.text(
        "SELECT trang_thai::text, count(*) FROM tuyen_dung.don_ung_tuyen WHERE vi_tri_id = :id GROUP BY 1"),
        {"id": vi_tri_id}).all())
    return {"tong": sum(theo.values()), "theo_trang_thai": theo}


@router.post("/vi-tri", status_code=201)
def tao(yc: TaoViTri, pl: PhienLamViec = Csdl(TUYEN_DUNG)) -> dict:
    ma = yc.ma_vi_tri
    if not ma:
        pb = pl.ket_noi.execute(sa.text("SELECT ma_phong_ban FROM core.phong_ban WHERE phong_ban_id = :id"),
                                {"id": yc.phong_ban_id}).scalar()
        if pb is None:
            raise LoiNghiepVu(422, "tham_chieu_sai", "Phòng ban không tồn tại")
        ma = f"{pb}-{dt.date.today().year}-{secrets.token_hex(2).upper()}"
    vi_tri_id = pl.ket_noi.execute(sa.text("""
        INSERT INTO tuyen_dung.vi_tri_tuyen_dung
               (ma_vi_tri, tieu_de, phong_ban_id, mo_ta_cong_viec, yeu_cau, quyen_loi, so_luong_can_tuyen,
                muc_luong_tu, muc_luong_den, dia_diem, han_nop_ho_so, nguoi_tao_id)
        VALUES (:ma, :tieu_de, :phong_ban_id, :mo_ta_cong_viec, :yeu_cau, :quyen_loi, :so_luong_can_tuyen,
                :muc_luong_tu, :muc_luong_den, :dia_diem, :han_nop_ho_so, core.nguoi_dung_hien_tai())
        RETURNING vi_tri_id"""), {"ma": ma, **yc.model_dump(exclude={"ma_vi_tri"})}).scalar_one()
    return {**_mot_vi_tri(pl, vi_tri_id), "tieu_chi": []}


@router.patch("/vi-tri/{vi_tri_id}")
def sua(vi_tri_id: uuid.UUID, yc: SuaViTri, pl: PhienLamViec = Csdl(TUYEN_DUNG)) -> dict:
    vt = _mot_vi_tri(pl, vi_tri_id)
    if vt["trang_thai"] not in ("nhap", "bi_tu_choi"):
        raise LoiNghiepVu(409, "khong_sua_duoc",
                          "Chỉ sửa được nội dung tin ở trạng thái nháp hoặc bị từ chối; tin đã đăng thì tạm dừng rồi tạo tin mới")
    thay = yc.model_dump(exclude_unset=True)
    if thay:
        gan = ", ".join(f"{k} = :{k}" for k in thay)
        pl.ket_noi.execute(sa.text(f"UPDATE tuyen_dung.vi_tri_tuyen_dung SET {gan} WHERE vi_tri_id = :id"),
                           {**thay, "id": vi_tri_id})
    return {**_mot_vi_tri(pl, vi_tri_id), "tieu_chi": _tieu_chi(pl, vi_tri_id)}


@router.put("/vi-tri/{vi_tri_id}/tieu-chi")
def dat_tieu_chi(vi_tri_id: uuid.UUID, ds: list[TieuChi], pl: PhienLamViec = Csdl(TUYEN_DUNG)) -> dict:
    """Thay toàn bộ tiêu chí trong một giao dịch. Tin đã rời trạng thái nháp thì tổng trọng số
    phải bằng 100% (trigger ``trg_tong_trong_so``); đổi tiêu chí thì mọi đơn của tin được đưa
    về ``dang_sang_loc`` để chấm lại (trigger ``trg_tieu_chi_doi_cham_lai``)."""
    vt = _mot_vi_tri(pl, vi_tri_id)
    if vt["trang_thai"] == "da_dong":
        raise LoiNghiepVu(409, "tin_da_dong", "Tin đã đóng, không đổi tiêu chí được")
    moi = {_khoa_tieu_chi(t.loai_tieu_chi, t.ky_nang_id or t.ngon_ngu_id or t.bac_id): t for t in ds}
    if len(moi) != len(ds):
        raise LoiNghiepVu(422, "trung_tieu_chi", "Mỗi kỹ năng / ngoại ngữ / bậc học chỉ khai một lần, "
                                                 "kinh nghiệm chỉ khai một dòng")
    kn = pl.ket_noi
    # So khớp với tiêu chí đang có thay vì xoá hết rồi thêm lại: dòng giữ nguyên thì giữ nguyên
    # tieu_chi_id (lịch sử điểm chi tiết trỏ vào đó), dòng không đổi thì không chạm vào — mỗi câu
    # UPDATE / INSERT / DELETE đều kích trigger đưa mọi đơn về chấm lại.
    cu = {_khoa_tieu_chi(r["loai_tieu_chi"], r["ky_nang_id"] or r["ngon_ngu_id"] or r["bac_id"]): r
          for r in _tieu_chi(pl, vi_tri_id)}
    for k, r in cu.items():
        if k not in moi:
            kn.execute(sa.text("DELETE FROM tuyen_dung.tieu_chi_sang_loc WHERE tieu_chi_id = :id"),
                       {"id": r["tieu_chi_id"]})
    for k, t in moi.items():
        r = cu.get(k)
        gia_tri = {"muc_yeu_cau": t.muc_yeu_cau, "bat_buoc": t.bat_buoc, "trong_so": t.trong_so, "mo_ta": t.mo_ta}
        if r is None:
            kn.execute(sa.text("""
                INSERT INTO tuyen_dung.tieu_chi_sang_loc
                       (vi_tri_id, loai_tieu_chi, ky_nang_id, ngon_ngu_id, bac_id, muc_yeu_cau, bat_buoc, trong_so, mo_ta)
                VALUES (:vi_tri_id, CAST(:loai_tieu_chi AS tuyen_dung.e_loai_tieu_chi), :ky_nang_id, :ngon_ngu_id,
                        :bac_id, :muc_yeu_cau, :bat_buoc, :trong_so, :mo_ta)"""),
                {"vi_tri_id": vi_tri_id, **t.model_dump()})
        elif any(_khac(r[c], v) for c, v in gia_tri.items()):
            kn.execute(sa.text("""
                UPDATE tuyen_dung.tieu_chi_sang_loc
                   SET muc_yeu_cau = :muc_yeu_cau, bat_buoc = :bat_buoc, trong_so = :trong_so, mo_ta = :mo_ta
                 WHERE tieu_chi_id = :id"""), {**gia_tri, "id": r["tieu_chi_id"]})
    kiem_rang_buoc_ngay(kn)
    return {**vt, "tieu_chi": _tieu_chi(pl, vi_tri_id)}


def _khoa_tieu_chi(loai: str, tham_chieu) -> tuple[str, str | None]:
    return loai, (str(tham_chieu) if tham_chieu else None)


def _khac(cu, moi) -> bool:
    if cu is None or moi is None:
        return (cu is None) != (moi is None)
    if isinstance(moi, (int, float, decimal.Decimal)) and not isinstance(moi, bool):
        return abs(float(cu) - float(moi)) > 1e-9
    return cu != moi


def _tong_trong_so(pl: PhienLamViec, vi_tri_id: uuid.UUID) -> tuple[int, decimal.Decimal]:
    so, tong = pl.ket_noi.execute(sa.text(
        "SELECT count(*), coalesce(sum(trong_so), 0) FROM tuyen_dung.tieu_chi_sang_loc WHERE vi_tri_id = :id"),
        {"id": vi_tri_id}).one()
    return so, tong


@router.post("/vi-tri/{vi_tri_id}/trang-thai")
def doi_trang_thai(vi_tri_id: uuid.UUID, yc: DoiTrangThaiViTri,
                   pl: PhienLamViec = Csdl(TUYEN_DUNG, TRUONG_BO_PHAN)) -> dict:
    """Gửi duyệt, tạm dừng, đăng lại, đóng tin. Duyệt / từ chối dùng ``/duyet``."""
    vt = _mot_vi_tri(pl, vi_tri_id)
    tu, den = vt["trang_thai"], yc.trang_thai
    if den == "dang_dang" and tu == "cho_duyet":
        raise LoiNghiepVu(409, "can_duyet", "Tin chờ duyệt phải đi qua /duyet")
    if not duoc_chuyen_vi_tri(pl.nguoi.vai_tro, tu, den):
        raise LoiNghiepVu(409, "chuyen_trang_thai_sai", f"Không chuyển được tin từ {tu} sang {den}")
    if den == "cho_duyet":
        so, tong = _tong_trong_so(pl, vi_tri_id)
        if so == 0 or round(tong, 4) != 1:
            raise LoiNghiepVu(422, "tieu_chi_chua_du",
                              f"Cần ít nhất một tiêu chí và tổng trọng số bằng 100% (hiện {tong * 100:.2f}%)")
    pl.ket_noi.execute(sa.text("UPDATE tuyen_dung.vi_tri_tuyen_dung SET trang_thai = "
                               "CAST(:tt AS tuyen_dung.e_trang_thai_vi_tri) WHERE vi_tri_id = :id"),
                       {"tt": den, "id": vi_tri_id})
    return _mot_vi_tri(pl, vi_tri_id)


@router.post("/vi-tri/{vi_tri_id}/duyet")
def duyet(vi_tri_id: uuid.UUID, yc: DuyetViTri, pl: PhienLamViec = Csdl(TRUONG_BO_PHAN)) -> dict:
    vt = _mot_vi_tri(pl, vi_tri_id)
    if vt["trang_thai"] != "cho_duyet":
        raise LoiNghiepVu(409, "chuyen_trang_thai_sai", "Tin không ở trạng thái chờ duyệt")
    if yc.dong_y:
        pl.ket_noi.execute(sa.text("""
            UPDATE tuyen_dung.vi_tri_tuyen_dung
               SET trang_thai = 'dang_dang', nguoi_duyet_id = core.nguoi_dung_hien_tai(),
                   ngay_duyet = now(), ngay_dang = now(), ly_do_tu_choi = NULL
             WHERE vi_tri_id = :id"""), {"id": vi_tri_id})
    else:
        if not yc.ly_do or not yc.ly_do.strip():
            raise LoiNghiepVu(422, "thieu_ly_do", "Từ chối tin phải ghi lý do")
        pl.ket_noi.execute(sa.text("""
            UPDATE tuyen_dung.vi_tri_tuyen_dung
               SET trang_thai = 'bi_tu_choi', ly_do_tu_choi = :ly_do,
                   nguoi_duyet_id = core.nguoi_dung_hien_tai(), ngay_duyet = now()
             WHERE vi_tri_id = :id"""), {"id": vi_tri_id, "ly_do": yc.ly_do.strip()})
    return _mot_vi_tri(pl, vi_tri_id)


# ------------------------------------------------------------------- danh mục ----

@router.get("/danh-muc/ky-nang", tags=["Danh mục"])
def tim_ky_nang(q: str = Query("", max_length=100), gioi_han: int = Query(20, ge=1, le=100),
                pl: PhienLamViec = Csdl()) -> list[dict]:
    """Tìm kỹ năng đã duyệt để khai tiêu chí: không phân biệt dấu, khớp cả từ đồng nghĩa."""
    return [dict(r) for r in pl.ket_noi.execute(sa.text("""
        SELECT kn.ky_nang_id, kn.ten_chuan, nh.ten_nhom
          FROM danh_muc.ky_nang kn
          LEFT JOIN danh_muc.nhom_ky_nang nh ON nh.nhom_id = kn.nhom_id
         WHERE kn.da_duyet AND kn.dang_hoat_dong
           AND (:q = '' OR core.bo_dau(kn.ten_chuan) ILIKE '%' || core.bo_dau(:q) || '%'
                OR EXISTS (SELECT 1 FROM danh_muc.tu_dong_nghia t WHERE t.ky_nang_id = kn.ky_nang_id
                             AND core.bo_dau(t.tu_dong_nghia) ILIKE '%' || core.bo_dau(:q) || '%'))
         ORDER BY length(kn.ten_chuan), kn.ten_chuan
         LIMIT :gh"""), {"q": q.strip(), "gh": gioi_han}).mappings()]


class DeXuatKyNang(BaseModel):
    ten: str = Field(min_length=1, max_length=80)
    mo_ta: str | None = Field(None, max_length=500)


@router.post("/danh-muc/ky-nang/de-xuat", tags=["Danh mục"])
def de_xuat_ky_nang(yc: DeXuatKyNang, pl: PhienLamViec = Csdl(TUYEN_DUNG, TRUONG_BO_PHAN)) -> dict:
    """Kỹ năng chưa có trong danh mục: đề xuất cho quản trị viên duyệt (``danh_muc.de_xuat_ky_nang``). Trùng tên / từ đồng
    nghĩa với kỹ năng có sẵn thì trả kỹ năng đó (``trang_thai = da_co``) — dùng được ngay."""
    return dict(pl.ket_noi.execute(sa.text("SELECT * FROM danh_muc.de_xuat_ky_nang(:ten, :mo_ta)"),
                                   yc.model_dump()).mappings().one())


@router.get("/danh-muc/bac-hoc", tags=["Danh mục"])
def bac_hoc(pl: PhienLamViec = Csdl()) -> list[dict]:
    return [dict(r) for r in pl.ket_noi.execute(sa.text(
        "SELECT bac_id, ma_bac, ten_bac, thu_bac FROM danh_muc.bac_hoc_van ORDER BY thu_bac")).mappings()]


@router.get("/danh-muc/ngon-ngu", tags=["Danh mục"])
def ngon_ngu(pl: PhienLamViec = Csdl()) -> list[dict]:
    return [dict(r) for r in pl.ket_noi.execute(sa.text(
        "SELECT ngon_ngu_id, ma_ngon_ngu, ten_ngon_ngu FROM danh_muc.ngon_ngu ORDER BY ten_ngon_ngu")).mappings()]


@router.get("/danh-muc/phong-ban", tags=["Danh mục"])
def phong_ban(pl: PhienLamViec = Csdl(*NOI_BO)) -> list[dict]:
    return [dict(r) for r in pl.ket_noi.execute(sa.text(
        "SELECT phong_ban_id, ma_phong_ban, ten_phong_ban FROM core.phong_ban "
        "WHERE dang_hoat_dong ORDER BY ten_phong_ban")).mappings()]
