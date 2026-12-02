"""Lịch phỏng vấn, phiếu đánh giá, quyết định tuyển dụng (kế hoạch cải tiến đợt 2, giai đoạn 3).

Vòng đời lịch theo Hình 11 (``trang_thai.CHUYEN_LICH``, trigger ``kiem_tra_trang_thai_lich`` kiểm lại). Thư mời kèm tệp
``.ics`` và thông báo trong ứng dụng do trigger ``tuyen_dung.bao_tin_lich()`` xếp, cùng giao dịch với mũi tên "gửi thư
mời" — endpoint không tự gửi gì. Quyết định tuyển dụng chỉ trưởng bộ phận ra, cho đơn đã phỏng vấn xong, với phiếu đánh
giá trước mặt; điểm hồ sơ / điểm phỏng vấn trong quyết định do database chụp. Ứng viên không thấy phiếu hay điểm.
"""
from __future__ import annotations

import datetime as dt
import uuid
from typing import Literal

import sqlalchemy as sa
from fastapi import APIRouter, Query
from pydantic import BaseModel, Field, model_validator

from ..trang_thai import CHUYEN_LICH, LICH_CON_HIEU_LUC, duoc_chuyen_lich
from .don import _chuyen
from .loi import LoiNghiepVu
from .phu_thuoc import NOI_BO, TRUONG_BO_PHAN, TUYEN_DUNG, UNG_VIEN, Csdl, PhienLamViec

router = APIRouter(tags=["Phỏng vấn"])

HinhThuc = Literal["truc_tiep", "truc_tuyen", "dien_thoai"]


class NguoiPhongVan(BaseModel):
    nguoi_dung_id: uuid.UUID
    vai_tro_phong_van: Literal["chu_tri", "nguoi_phong_van", "quan_sat"] = "nguoi_phong_van"


class DatLich(BaseModel):
    thoi_gian_bat_dau: dt.datetime
    thoi_luong_phut: int = Field(60, ge=15, le=480)
    hinh_thuc: HinhThuc
    #: Địa chỉ phòng họp (trực tiếp) hoặc link họp (trực tuyến); gọi điện thì để trống được.
    dia_diem_hoac_link: str | None = Field(None, max_length=500)
    #: Lời nhắn in trong thư mời — ứng viên đọc được.
    ghi_chu: str | None = Field(None, max_length=2000)
    nguoi_phong_van: list[NguoiPhongVan] = Field(min_length=1, max_length=6)
    #: Gửi thư mời ngay (mũi tên da_len_lich → cho_xac_nhan). Bỏ chọn = lưu nháp, gửi sau.
    gui_thu_moi: bool = True

    @model_validator(mode="after")
    def _kiem(self) -> DatLich:
        if self.thoi_gian_bat_dau.tzinfo is None:
            raise ValueError("thoi_gian_bat_dau phải kèm múi giờ (ISO 8601, ví dụ 2026-10-20T09:00:00+07:00)")
        if self.hinh_thuc != "dien_thoai" and not (self.dia_diem_hoac_link or "").strip():
            raise ValueError("Phỏng vấn trực tiếp / trực tuyến cần địa điểm hoặc link họp")
        ids = [n.nguoi_dung_id for n in self.nguoi_phong_van]
        if len(set(ids)) != len(ids):
            raise ValueError("Một người chỉ có mặt một lần trong danh sách người phỏng vấn")
        if sum(n.vai_tro_phong_van == "chu_tri" for n in self.nguoi_phong_van) > 1:
            raise ValueError("Mỗi buổi chỉ có một người chủ trì")
        return self


class DoiTrangThaiLich(BaseModel):
    trang_thai: Literal["cho_xac_nhan", "da_xac_nhan", "doi_lich", "hoan_thanh", "ung_vien_vang", "da_huy"]


class PhanHoiUngVien(BaseModel):
    loi_nhan: str | None = Field(None, max_length=1000)


class XinDoiLich(BaseModel):
    loi_nhan: str = Field(min_length=5, max_length=1000)


class PhieuDanhGia(BaseModel):
    diem_chuyen_mon: int = Field(ge=1, le=10)
    diem_thai_do: int = Field(ge=1, le=10)
    diem_giao_tiep: int | None = Field(None, ge=1, le=10)
    nhan_xet: str = Field(min_length=10, max_length=4000)
    de_xuat: Literal["tuyen", "can_can_nhac", "khong_tuyen"]


class QuyetDinh(BaseModel):
    #: ``du_phong`` (0017): đơn giữ ở "đã phỏng vấn", ứng viên chưa thấy gì; chốt sau bằng chính endpoint này.
    ket_qua: Literal["trung_tuyen", "khong_trung_tuyen", "du_phong"]
    ly_do: str = Field(min_length=10, max_length=2000)
    muc_luong_de_xuat: int | None = Field(None, ge=0)
    ngay_du_kien_nhan_viec: dt.date | None = None
    #: Gửi thư báo kết quả — như đổi trạng thái đơn, mặc định KHÔNG gửi.
    gui_thu: bool = False

    @model_validator(mode="after")
    def _kiem(self) -> QuyetDinh:
        if self.ket_qua == "trung_tuyen" and self.muc_luong_de_xuat is None:
            raise ValueError("Trúng tuyển cần mức lương đề xuất")
        return self


_COT_LICH = ("l.lich_id, l.don_id, l.vong_phong_van, l.thoi_gian_bat_dau, l.thoi_luong_phut, l.hinh_thuc, "
             "l.dia_diem_hoac_link, l.ghi_chu, l.trang_thai, l.phan_hoi_ung_vien, l.lan_moi, l.nguoi_tao_id, "
             "l.ngay_tao, l.ngay_cap_nhat")


def _ten(kn, ids) -> dict:
    """Họ tên nhân viên theo id — qua core.ten_nhan_vien vì trưởng bộ phận không đọc được dòng người dùng của
    chuyên viên phòng nhân sự (RLS theo phạm vi)."""
    ids = list({i for i in ids if i})
    if not ids:
        return {}
    return dict(kn.execute(sa.text("SELECT nguoi_dung_id, ho_ten FROM core.ten_nhan_vien(CAST(:ids AS uuid[]))"),
                           {"ids": ids}).all())


def _lich(pl: PhienLamViec, lich_id: uuid.UUID, khoa: bool = False) -> dict:
    r = pl.ket_noi.execute(sa.text(f"SELECT {_COT_LICH} FROM tuyen_dung.lich_phong_van l WHERE l.lich_id = :id"
                                   + (" FOR UPDATE" if khoa else "")), {"id": lich_id}).mappings().first()
    if r is None:
        raise LoiNghiepVu(404, "khong_tim_thay", "Không tìm thấy lịch phỏng vấn")
    return dict(r)


def _doi_lich(pl: PhienLamViec, lich_id: uuid.UUID, tu: str, den: str, **cot) -> None:
    if not duoc_chuyen_lich(pl.nguoi.vai_tro, tu, den):
        raise LoiNghiepVu(409, "chuyen_trang_thai_sai", f"Không chuyển được lịch từ {tu} sang {den}")
    gan = ", ".join(["trang_thai = CAST(:den AS tuyen_dung.e_trang_thai_lich)", *(f"{k} = :{k}" for k in cot)])
    pl.ket_noi.execute(sa.text(f"UPDATE tuyen_dung.lich_phong_van SET {gan} WHERE lich_id = :id"),
                       {"den": den, "id": lich_id, **cot})


def _kiem_nguoi_phong_van(pl: PhienLamViec, vi_tri_id: uuid.UUID, yc: DatLich, bo_qua_lich: uuid.UUID | None) -> None:
    kn = pl.ket_noi
    duoc = {r.nguoi_dung_id: r.ho_ten for r in kn.execute(sa.text(
        "SELECT nguoi_dung_id, ho_ten FROM tuyen_dung.nguoi_phong_van_duoc_chon(:vt)"), {"vt": vi_tri_id})}
    la = [str(n.nguoi_dung_id) for n in yc.nguoi_phong_van if n.nguoi_dung_id not in duoc]
    if la:
        raise LoiNghiepVu(422, "nguoi_phong_van_khong_hop_le",
                          "Người phỏng vấn phải là chuyên viên tuyển dụng / trưởng bộ phận phụ trách phòng ban của tin",
                          {"nguoi_dung_id": la})
    # Báo trùng lịch bằng tên người — ràng buộc loại trừ ở database vẫn là hàng rào cuối (cả với lịch ngoài phạm vi
    # mình thấy được).
    trung = kn.execute(sa.text("""
        SELECT DISTINCT npv.nguoi_dung_id
          FROM tuyen_dung.nguoi_phong_van npv
         WHERE npv.nguoi_dung_id = ANY (CAST(:ids AS uuid[]))
           AND npv.khoang_thoi_gian && tstzrange(:bd, :bd + make_interval(mins => :phut), '[)')
           AND npv.lich_id IS DISTINCT FROM :bo_qua"""),
        {"ids": [n.nguoi_dung_id for n in yc.nguoi_phong_van], "bd": yc.thoi_gian_bat_dau,
         "phut": yc.thoi_luong_phut, "bo_qua": bo_qua_lich}).scalars().all()
    if trung:
        raise LoiNghiepVu(409, "trung_lich", "Trùng giờ với buổi phỏng vấn khác của: "
                          + ", ".join(duoc.get(i, str(i)) for i in trung), {"nguoi_dung_id": [str(i) for i in trung]})


def _ghi_nguoi_phong_van(pl: PhienLamViec, lich_id: uuid.UUID, ds: list[NguoiPhongVan]) -> None:
    kn = pl.ket_noi
    giu = [n.nguoi_dung_id for n in ds]
    # Bỏ người không còn trong danh sách: trigger gửi họ thư huỷ nếu lịch đã từng gửi thư mời.
    kn.execute(sa.text("DELETE FROM tuyen_dung.nguoi_phong_van WHERE lich_id = :id "
                       "AND NOT (nguoi_dung_id = ANY (CAST(:giu AS uuid[])))"), {"id": lich_id, "giu": giu})
    for n in ds:
        kn.execute(sa.text("""
            INSERT INTO tuyen_dung.nguoi_phong_van (lich_id, nguoi_dung_id, vai_tro_phong_van)
            VALUES (:lich, :nd, :vt)
            ON CONFLICT (lich_id, nguoi_dung_id) DO UPDATE SET vai_tro_phong_van = EXCLUDED.vai_tro_phong_van"""),
            {"lich": lich_id, "nd": n.nguoi_dung_id, "vt": n.vai_tro_phong_van})


def _kiem_gio_tuong_lai(pl: PhienLamViec, bat_dau: dt.datetime) -> None:
    if pl.ket_noi.execute(sa.text("SELECT CAST(:bd AS timestamptz) <= now()"), {"bd": bat_dau}).scalar():
        raise LoiNghiepVu(422, "gio_da_qua", "Giờ phỏng vấn phải ở tương lai")


# ------------------------------------------------------------------- nội bộ ----

@router.get("/vi-tri/{vi_tri_id}/nguoi-phong-van")
def nguoi_chon_duoc(vi_tri_id: uuid.UUID, pl: PhienLamViec = Csdl(TUYEN_DUNG)) -> list[dict]:
    """Người chọn được làm người phỏng vấn của tin: chuyên viên / trưởng bộ phận có phạm vi gồm phòng ban của tin."""
    return [dict(r) for r in pl.ket_noi.execute(sa.text(
        "SELECT * FROM tuyen_dung.nguoi_phong_van_duoc_chon(:vt) ORDER BY ho_ten"), {"vt": vi_tri_id}).mappings()]


@router.get("/don/{don_id}/phong-van")
def phong_van_cua_don(don_id: uuid.UUID, pl: PhienLamViec = Csdl(*NOI_BO)) -> dict:
    """Các buổi phỏng vấn của một đơn kèm người phỏng vấn, phiếu đánh giá, quyết định — khung "Phỏng vấn" của
    trang chi tiết hồ sơ."""
    kn = pl.ket_noi
    don = kn.execute(sa.text("SELECT don_id, vi_tri_id, trang_thai FROM tuyen_dung.don_ung_tuyen WHERE don_id = :id"),
                     {"id": don_id}).mappings().first()
    if don is None:
        raise LoiNghiepVu(404, "khong_tim_thay", "Không tìm thấy đơn ứng tuyển")
    lich = [dict(r) for r in kn.execute(sa.text(
        f"SELECT {_COT_LICH} FROM tuyen_dung.lich_phong_van l WHERE l.don_id = :id "
        "ORDER BY l.vong_phong_van, l.ngay_tao"), {"id": don_id}).mappings()]
    ids = [x["lich_id"] for x in lich]
    npv = [dict(r) for r in kn.execute(sa.text("""
        SELECT lich_id, nguoi_dung_id, vai_tro_phong_van FROM tuyen_dung.nguoi_phong_van
         WHERE lich_id = ANY (CAST(:ids AS uuid[])) ORDER BY vai_tro_phong_van"""), {"ids": ids}).mappings()]
    phieu = [dict(r) for r in kn.execute(sa.text("""
        SELECT danh_gia_id, lich_id, nguoi_danh_gia_id, diem_chuyen_mon, diem_thai_do, diem_giao_tiep, nhan_xet,
               de_xuat, ngay_danh_gia
          FROM tuyen_dung.danh_gia_phong_van WHERE lich_id = ANY (CAST(:ids AS uuid[]))
         ORDER BY ngay_danh_gia"""), {"ids": ids}).mappings()]
    qd = kn.execute(sa.text("""
        SELECT quyet_dinh_id, nguoi_quyet_dinh_id, ket_qua, ly_do, diem_ho_so, diem_phong_van, muc_luong_de_xuat,
               ngay_du_kien_nhan_viec, ung_vien_phan_hoi, ngay_quyet_dinh
          FROM tuyen_dung.quyet_dinh_tuyen_dung WHERE don_id = :id"""), {"id": don_id}).mappings().first()
    ten = _ten(kn, [n["nguoi_dung_id"] for n in npv] + [p["nguoi_danh_gia_id"] for p in phieu]
               + [x["nguoi_tao_id"] for x in lich] + ([qd["nguoi_quyet_dinh_id"]] if qd else []))
    toi = pl.nguoi.nguoi_dung_id
    for x in lich:
        x["nguoi_tao"] = ten.get(x["nguoi_tao_id"])
        x["nguoi_phong_van"] = [{**n, "ho_ten": ten.get(n["nguoi_dung_id"]),
                                 "da_danh_gia": any(p["lich_id"] == x["lich_id"] and p["nguoi_danh_gia_id"] == n["nguoi_dung_id"]
                                                    for p in phieu)}
                                for n in npv if n["lich_id"] == x["lich_id"]]
        x["phieu"] = [{**p, "nguoi_danh_gia": ten.get(p["nguoi_danh_gia_id"])} for p in phieu if p["lich_id"] == x["lich_id"]]
        x["chuyen_duoc"] = sorted(CHUYEN_LICH.get(pl.nguoi.vai_tro, {}).get(x["trang_thai"], set()))
        x["toi_phong_van"] = any(n["nguoi_dung_id"] == toi for n in x["nguoi_phong_van"])
    co_lich_mo = any(x["trang_thai"] in LICH_CON_HIEU_LUC for x in lich)
    return {
        "lich": lich,
        "quyet_dinh": {**qd, "nguoi_quyet_dinh": ten.get(qd["nguoi_quyet_dinh_id"])} if qd else None,
        "dat_lich_duoc": pl.nguoi.vai_tro == TUYEN_DUNG and don["trang_thai"] == "vao_vong_phong_van" and not co_lich_mo,
        # Dự phòng (0017): quyết định dự phòng còn chốt được thành trúng tuyển / không trúng tuyển.
        "quyet_dinh_duoc": (pl.nguoi.vai_tro == TRUONG_BO_PHAN and don["trang_thai"] == "da_phong_van"
                            and (qd is None or qd["ket_qua"] == "du_phong") and bool(phieu)),
    }


@router.post("/don/{don_id}/lich-phong-van", status_code=201)
def dat_lich(don_id: uuid.UUID, yc: DatLich, pl: PhienLamViec = Csdl(TUYEN_DUNG)) -> dict:
    kn = pl.ket_noi
    don = kn.execute(sa.text("SELECT vi_tri_id, trang_thai FROM tuyen_dung.don_ung_tuyen WHERE don_id = :id FOR UPDATE"),
                     {"id": don_id}).mappings().first()
    if don is None:
        raise LoiNghiepVu(404, "khong_tim_thay", "Không tìm thấy đơn ứng tuyển")
    if don["trang_thai"] != "vao_vong_phong_van":
        raise LoiNghiepVu(409, "don_chua_vao_phong_van", "Chỉ đặt lịch cho đơn đang ở vòng phỏng vấn")
    if kn.execute(sa.text("SELECT EXISTS (SELECT 1 FROM tuyen_dung.lich_phong_van WHERE don_id = :id "
                          "AND trang_thai = ANY (CAST(:mo AS tuyen_dung.e_trang_thai_lich[])))"),
                  {"id": don_id, "mo": list(LICH_CON_HIEU_LUC)}).scalar():
        raise LoiNghiepVu(409, "con_lich_mo", "Đơn đang có một buổi phỏng vấn chưa khép — đổi giờ hoặc huỷ buổi đó")
    _kiem_gio_tuong_lai(pl, yc.thoi_gian_bat_dau)
    _kiem_nguoi_phong_van(pl, don["vi_tri_id"], yc, None)
    vong = kn.execute(sa.text("SELECT coalesce(max(vong_phong_van), 0) + 1 FROM tuyen_dung.lich_phong_van "
                              "WHERE don_id = :id AND trang_thai <> 'da_huy'"), {"id": don_id}).scalar_one()
    if vong > 5:
        raise LoiNghiepVu(409, "qua_so_vong", "Một đơn có tối đa 5 vòng phỏng vấn")
    lich_id = kn.execute(sa.text("""
        INSERT INTO tuyen_dung.lich_phong_van (don_id, vong_phong_van, thoi_gian_bat_dau, thoi_luong_phut, hinh_thuc,
                                               dia_diem_hoac_link, ghi_chu, nguoi_tao_id)
        VALUES (:don, :vong, :bd, :phut, CAST(:ht AS tuyen_dung.e_hinh_thuc_phong_van), :dd, :gc,
                core.nguoi_dung_hien_tai())
        RETURNING lich_id"""), {"don": don_id, "vong": vong, "bd": yc.thoi_gian_bat_dau, "phut": yc.thoi_luong_phut,
                                "ht": yc.hinh_thuc, "dd": (yc.dia_diem_hoac_link or "").strip() or None,
                                "gc": (yc.ghi_chu or "").strip() or None}).scalar_one()
    _ghi_nguoi_phong_van(pl, lich_id, yc.nguoi_phong_van)
    if yc.gui_thu_moi:
        _doi_lich(pl, lich_id, "da_len_lich", "cho_xac_nhan")
    return _lich(pl, lich_id)


@router.put("/lich-phong-van/{lich_id}")
def sua_lich(lich_id: uuid.UUID, yc: DatLich, pl: PhienLamViec = Csdl(TUYEN_DUNG)) -> dict:
    """Đổi giờ / địa điểm / người phỏng vấn. Lịch đã gửi thư mời đi qua doi_lich → da_len_lich (Hình 11); gửi lại thư
    thì tệp .ics mới (cùng UID, SEQUENCE lớn hơn) thay sự kiện cũ trong lịch của người nhận."""
    kn = pl.ket_noi
    l = _lich(pl, lich_id, khoa=True)
    if l["trang_thai"] not in LICH_CON_HIEU_LUC:
        raise LoiNghiepVu(409, "lich_da_khep", "Buổi phỏng vấn đã khép, không sửa được")
    if kn.execute(sa.text("SELECT EXISTS (SELECT 1 FROM tuyen_dung.danh_gia_phong_van WHERE lich_id = :id)"),
                  {"id": lich_id}).scalar():
        raise LoiNghiepVu(409, "da_co_phieu", "Buổi phỏng vấn đã có phiếu đánh giá, không đổi giờ được")
    _kiem_gio_tuong_lai(pl, yc.thoi_gian_bat_dau)
    vi_tri_id = kn.execute(sa.text("SELECT vi_tri_id FROM tuyen_dung.don_ung_tuyen WHERE don_id = :id"),
                           {"id": l["don_id"]}).scalar_one()
    _kiem_nguoi_phong_van(pl, vi_tri_id, yc, lich_id)
    tt = l["trang_thai"]
    if tt in ("cho_xac_nhan", "da_xac_nhan"):
        _doi_lich(pl, lich_id, tt, "doi_lich")
        tt = "doi_lich"
    cot = {"thoi_gian_bat_dau": yc.thoi_gian_bat_dau, "thoi_luong_phut": yc.thoi_luong_phut,
           "dia_diem_hoac_link": (yc.dia_diem_hoac_link or "").strip() or None,
           "ghi_chu": (yc.ghi_chu or "").strip() or None}
    gan = ", ".join(f"{k} = :{k}" for k in cot) + ", hinh_thuc = CAST(:ht AS tuyen_dung.e_hinh_thuc_phong_van)"
    if tt == "doi_lich":
        _doi_lich(pl, lich_id, "doi_lich", "da_len_lich", **cot)   # sửa giờ và về da_len_lich trong một lệnh
        kn.execute(sa.text("UPDATE tuyen_dung.lich_phong_van SET hinh_thuc = CAST(:ht AS tuyen_dung.e_hinh_thuc_phong_van) "
                           "WHERE lich_id = :id"), {"ht": yc.hinh_thuc, "id": lich_id})
    else:
        kn.execute(sa.text(f"UPDATE tuyen_dung.lich_phong_van SET {gan} WHERE lich_id = :id"),
                   {**cot, "ht": yc.hinh_thuc, "id": lich_id})
    _ghi_nguoi_phong_van(pl, lich_id, yc.nguoi_phong_van)
    if yc.gui_thu_moi:
        _doi_lich(pl, lich_id, "da_len_lich", "cho_xac_nhan")
    return _lich(pl, lich_id)


@router.post("/lich-phong-van/{lich_id}/trang-thai")
def doi_trang_thai_lich(lich_id: uuid.UUID, yc: DoiTrangThaiLich, pl: PhienLamViec = Csdl(TUYEN_DUNG)) -> dict:
    """Gửi thư mời (cho_xac_nhan), ghi nhận ứng viên xác nhận qua điện thoại (da_xac_nhan), mở lại để đổi giờ
    (doi_lich), xong / vắng sau giờ phỏng vấn, huỷ."""
    l = _lich(pl, lich_id, khoa=True)
    if yc.trang_thai == "cho_xac_nhan":
        _kiem_gio_tuong_lai(pl, l["thoi_gian_bat_dau"])
    _doi_lich(pl, lich_id, l["trang_thai"], yc.trang_thai)
    return _lich(pl, lich_id)


@router.get("/lich-phong-van")
def danh_sach_lich(tu: dt.date | None = None, den: dt.date | None = None,
                   cua_toi: bool = Query(False, description="Chỉ buổi tôi là người phỏng vấn"),
                   pl: PhienLamViec = Csdl(*NOI_BO)) -> list[dict]:
    """Trang "Lịch phỏng vấn": các buổi trong phạm vi (RLS), kèm việc của tôi — buổi đã diễn ra mà tôi chưa viết
    phiếu. Mặc định từ 14 ngày trước tới 60 ngày sau."""
    kn = pl.ket_noi
    rows = [dict(r) for r in kn.execute(sa.text(f"""
        SELECT {_COT_LICH}, vt.vi_tri_id, vt.tieu_de AS vi_tri, nd.ho_ten AS ung_vien, d.trang_thai AS trang_thai_don,
               l.thoi_gian_bat_dau <= now() AS da_den_gio,
               npv.vai_tro_phong_van AS vai_tro_cua_toi,
               EXISTS (SELECT 1 FROM tuyen_dung.danh_gia_phong_van dg
                        WHERE dg.lich_id = l.lich_id AND dg.nguoi_danh_gia_id = core.nguoi_dung_hien_tai()) AS toi_da_danh_gia
          FROM tuyen_dung.lich_phong_van l
          JOIN tuyen_dung.don_ung_tuyen d ON d.don_id = l.don_id
          JOIN tuyen_dung.vi_tri_tuyen_dung vt ON vt.vi_tri_id = d.vi_tri_id
          JOIN core.ung_vien uv ON uv.ung_vien_id = d.ung_vien_id
          LEFT JOIN core.nguoi_dung nd ON nd.nguoi_dung_id = uv.nguoi_dung_id
          LEFT JOIN tuyen_dung.nguoi_phong_van npv
                 ON npv.lich_id = l.lich_id AND npv.nguoi_dung_id = core.nguoi_dung_hien_tai()
         WHERE l.thoi_gian_bat_dau >= coalesce(CAST(:tu AS date), current_date - 14)
           AND l.thoi_gian_bat_dau < coalesce(CAST(:den AS date), current_date + 60) + 1
           AND (NOT :cua_toi OR npv.nguoi_dung_id IS NOT NULL)
         ORDER BY l.thoi_gian_bat_dau"""), {"tu": tu, "den": den, "cua_toi": cua_toi}).mappings()]
    npv = kn.execute(sa.text("SELECT lich_id, nguoi_dung_id FROM tuyen_dung.nguoi_phong_van "
                             "WHERE lich_id = ANY (CAST(:ids AS uuid[]))"),
                     {"ids": [r["lich_id"] for r in rows]}).all()
    ten = _ten(kn, [n.nguoi_dung_id for n in npv])
    for r in rows:
        r["nguoi_phong_van"] = [ten.get(n.nguoi_dung_id) for n in npv if n.lich_id == r["lich_id"]]
        r["can_viet_phieu"] = (r["vai_tro_cua_toi"] is not None and r["da_den_gio"] and not r["toi_da_danh_gia"]
                               and r["trang_thai"] in ("da_xac_nhan", "hoan_thanh")
                               and r["trang_thai_don"] in ("vao_vong_phong_van", "da_phong_van"))
    return rows


@router.put("/lich-phong-van/{lich_id}/danh-gia")
def viet_phieu(lich_id: uuid.UUID, yc: PhieuDanhGia,
               pl: PhienLamViec = Csdl(TUYEN_DUNG, TRUONG_BO_PHAN)) -> dict:
    """Phiếu đánh giá của chính người đang đăng nhập (viết mới hoặc sửa). Chỉ người được phân công; chỉ sau giờ
    phỏng vấn; khoá khi đơn đã có quyết định — trigger kiem_tra_phieu_danh_gia kiểm lại cả ba."""
    kn = pl.ket_noi
    _lich(pl, lich_id)
    if not kn.execute(sa.text("SELECT EXISTS (SELECT 1 FROM tuyen_dung.nguoi_phong_van WHERE lich_id = :id "
                              "AND nguoi_dung_id = core.nguoi_dung_hien_tai())"), {"id": lich_id}).scalar():
        raise LoiNghiepVu(403, "khong_duoc_phan_cong", "Bạn không được phân công phỏng vấn buổi này")
    r = kn.execute(sa.text("""
        INSERT INTO tuyen_dung.danh_gia_phong_van (lich_id, nguoi_danh_gia_id, diem_chuyen_mon, diem_thai_do,
                                                   diem_giao_tiep, nhan_xet, de_xuat)
        VALUES (:lich, core.nguoi_dung_hien_tai(), :diem_chuyen_mon, :diem_thai_do, :diem_giao_tiep, :nhan_xet,
                CAST(:de_xuat AS tuyen_dung.e_de_xuat_phong_van))
        ON CONFLICT (lich_id, nguoi_danh_gia_id) DO UPDATE
           SET diem_chuyen_mon = EXCLUDED.diem_chuyen_mon, diem_thai_do = EXCLUDED.diem_thai_do,
               diem_giao_tiep = EXCLUDED.diem_giao_tiep, nhan_xet = EXCLUDED.nhan_xet, de_xuat = EXCLUDED.de_xuat
        RETURNING danh_gia_id, ngay_danh_gia"""), {"lich": lich_id, **yc.model_dump()}).mappings().one()
    return dict(r)


@router.post("/don/{don_id}/quyet-dinh", status_code=201)
def ra_quyet_dinh(don_id: uuid.UUID, yc: QuyetDinh, pl: PhienLamViec = Csdl(TRUONG_BO_PHAN)) -> dict:
    """Quyết định tuyển dụng của trưởng bộ phận cho đơn đã phỏng vấn xong: ghi quyet_dinh_tuyen_dung (đứng tên chính
    mình, có lý do) rồi chuyển đơn sang trúng tuyển / không trúng tuyển trong cùng giao dịch.

    Dự phòng (0017): ghi quyết định, đơn giữ ở "đã phỏng vấn", không thư. Gọi lại trên đơn đang dự phòng là CHỐT nó —
    database chỉ cho sửa đúng dòng dự phòng (trigger ``kiem_tra_quyet_dinh``), chụp lại điểm, ngày quyết định = lúc chốt."""
    kn = pl.ket_noi
    tt = kn.execute(sa.text("SELECT trang_thai FROM tuyen_dung.don_ung_tuyen WHERE don_id = :id FOR UPDATE"),
                    {"id": don_id}).scalar()
    if tt is None:
        raise LoiNghiepVu(404, "khong_tim_thay", "Không tìm thấy đơn ứng tuyển")
    if tt != "da_phong_van":
        raise LoiNghiepVu(409, "don_chua_phong_van_xong", "Chỉ ra quyết định cho đơn đã phỏng vấn xong")
    cu = kn.execute(sa.text("SELECT ket_qua FROM tuyen_dung.quyet_dinh_tuyen_dung WHERE don_id = :id"),
                    {"id": don_id}).scalar()
    if cu is not None and cu != "du_phong":
        raise LoiNghiepVu(409, "da_co_quyet_dinh", "Đơn này đã có quyết định tuyển dụng")
    if cu == "du_phong" and yc.ket_qua == "du_phong":
        raise LoiNghiepVu(409, "da_du_phong", "Đơn đã ở danh sách dự phòng — chốt thành trúng tuyển hoặc không trúng tuyển")
    ts = {"don": don_id, "ket_qua": yc.ket_qua, "ly_do": yc.ly_do.strip(),
          "luong": yc.muc_luong_de_xuat if yc.ket_qua == "trung_tuyen" else None,
          "ngay": yc.ngay_du_kien_nhan_viec if yc.ket_qua == "trung_tuyen" else None}
    tra_ve = "RETURNING quyet_dinh_id, ket_qua, diem_ho_so, diem_phong_van, ngay_quyet_dinh"
    try:
        with kn.begin_nested():
            if cu == "du_phong":
                qd = kn.execute(sa.text(f"""
                    UPDATE tuyen_dung.quyet_dinh_tuyen_dung
                       SET ket_qua = CAST(:ket_qua AS tuyen_dung.e_ket_qua_tuyen_dung), ly_do = :ly_do,
                           muc_luong_de_xuat = :luong, ngay_du_kien_nhan_viec = :ngay,
                           nguoi_quyet_dinh_id = core.nguoi_dung_hien_tai()
                     WHERE don_id = :don {tra_ve}"""), ts).mappings().first()
                if qd is None:   # RLS: đơn ngoài phạm vi của người chốt
                    raise LoiNghiepVu(403, "khong_co_quyen", "Đơn ngoài phạm vi của bạn")
            else:
                qd = kn.execute(sa.text(f"""
                    INSERT INTO tuyen_dung.quyet_dinh_tuyen_dung (don_id, nguoi_quyet_dinh_id, ket_qua, ly_do,
                                                                  muc_luong_de_xuat, ngay_du_kien_nhan_viec)
                    VALUES (:don, core.nguoi_dung_hien_tai(), CAST(:ket_qua AS tuyen_dung.e_ket_qua_tuyen_dung), :ly_do,
                            :luong, :ngay) {tra_ve}"""), ts).mappings().one()
    except sa.exc.IntegrityError as e:
        if getattr(getattr(e.orig, "diag", None), "constraint_name", "") == "quyet_dinh_tuyen_dung_don_id_key":
            raise LoiNghiepVu(409, "da_co_quyet_dinh", "Đơn này đã có quyết định tuyển dụng") from None
        raise
    if yc.ket_qua == "du_phong":
        return {**dict(qd), "don_id": don_id, "tu": tt, "trang_thai": tt}
    kq = {**dict(qd), **_chuyen(pl, don_id, yc.ket_qua)}
    if yc.gui_thu:
        kq["da_xep_thu"] = kn.execute(sa.text("SELECT tuyen_dung.xep_thu_ket_qua(:id)"), {"id": don_id}).scalar_one()
    return kq


# ----------------------------------------------------------------- ứng viên ----

@router.get("/lich-phong-van/cua-toi")
def lich_cua_toi(pl: PhienLamViec = Csdl(UNG_VIEN)) -> list[dict]:
    """Buổi phỏng vấn của các đơn của tôi — chỉ buổi đã gửi thư mời (lịch nháp không hiện). Lịch đang được xếp lại
    (da_len_lich sau một lần mời) không hiện giờ mới chưa chốt. Không có người phỏng vấn, phiếu hay điểm."""
    rows = [dict(r) for r in pl.ket_noi.execute(sa.text("""
        SELECT l.lich_id, l.don_id, vt.tieu_de AS vi_tri, l.vong_phong_van, l.trang_thai, l.phan_hoi_ung_vien,
               CASE WHEN l.trang_thai = 'da_len_lich' THEN NULL ELSE l.thoi_gian_bat_dau END AS thoi_gian_bat_dau,
               l.thoi_luong_phut, l.hinh_thuc,
               CASE WHEN l.trang_thai = 'da_len_lich' THEN NULL ELSE l.dia_diem_hoac_link END AS dia_diem_hoac_link,
               CASE WHEN l.trang_thai = 'da_len_lich' THEN NULL ELSE l.ghi_chu END AS ghi_chu
          FROM tuyen_dung.lich_phong_van l
          JOIN tuyen_dung.don_ung_tuyen d ON d.don_id = l.don_id
          LEFT JOIN tuyen_dung.vi_tri_tuyen_dung vt ON vt.vi_tri_id = d.vi_tri_id
         WHERE l.lan_moi > 0
         ORDER BY l.thoi_gian_bat_dau DESC""")).mappings()]
    for r in rows:
        r["chuyen_duoc"] = sorted(CHUYEN_LICH[UNG_VIEN].get(r["trang_thai"], set()))
    return rows


@router.post("/lich-phong-van/{lich_id}/xac-nhan")
def xac_nhan(lich_id: uuid.UUID, yc: PhanHoiUngVien, pl: PhienLamViec = Csdl(UNG_VIEN)) -> dict:
    l = _lich(pl, lich_id, khoa=True)
    _doi_lich(pl, lich_id, l["trang_thai"], "da_xac_nhan", phan_hoi_ung_vien=(yc.loi_nhan or "").strip() or None)
    return {"lich_id": lich_id, "trang_thai": "da_xac_nhan"}


@router.post("/lich-phong-van/{lich_id}/xin-doi")
def xin_doi(lich_id: uuid.UUID, yc: XinDoiLich, pl: PhienLamViec = Csdl(UNG_VIEN)) -> dict:
    l = _lich(pl, lich_id, khoa=True)
    _doi_lich(pl, lich_id, l["trang_thai"], "doi_lich", phan_hoi_ung_vien=yc.loi_nhan.strip())
    return {"lich_id": lich_id, "trang_thai": "doi_lich"}
