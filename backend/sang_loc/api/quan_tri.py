"""Quản trị người dùng và danh mục (kế hoạch cải tiến đợt 2, giai đoạn 4; UC-18, UC-19).

Mời nhân viên, gán vai trò nội bộ, khoá / mở khoá, gửi lại thư đi qua hàm SECURITY DEFINER (``db/ddl/10_ham_trigger.sql``
mục 15): chỉ ba vai trò nội bộ, không tự gỡ quyền / tự khoá, luôn còn một quản trị viên, đổi vai trò / khoá thì thu hồi
phiên — ràng buộc nằm ở database, endpoint chỉ chuyển tiếp. Phòng ban và duyệt kỹ năng đề xuất dùng quyền bảng sẵn có
của ``dis_quan_tri`` (``core.phong_ban``, ``danh_muc.*``).
"""
from __future__ import annotations

import datetime as dt
import json
import uuid
from typing import Literal

import sqlalchemy as sa
from fastapi import APIRouter, Query
from pydantic import BaseModel, EmailStr, Field

from .loi import LoiNghiepVu
from .phu_thuoc import QUAN_TRI, Csdl, PhienLamViec

router = APIRouter(prefix="/quan-tri", tags=["Quản trị"])

VAI_TRO_NOI_BO = ("tuyen_dung", "truong_bo_phan", "quan_tri")


class GanVaiTro(BaseModel):
    ma_vai_tro: Literal["tuyen_dung", "truong_bo_phan", "quan_tri"]
    #: None = toàn hệ thống.
    pham_vi_phong_ban_id: uuid.UUID | None = None
    hieu_luc_den: dt.datetime | None = None
    ghi_chu: str | None = Field(None, max_length=500)


class MoiNhanVien(BaseModel):
    ho_ten: str = Field(min_length=1, max_length=200)
    email: EmailStr
    phong_ban_id: uuid.UUID | None = None
    vai_tro: list[GanVaiTro] = Field(min_length=1, max_length=3)


class KhoaTaiKhoan(BaseModel):
    khoa: bool


class SuaNguoiDung(BaseModel):
    ho_ten: str | None = Field(None, min_length=1, max_length=200)
    phong_ban_id: uuid.UUID | None = None


class PhongBanMoi(BaseModel):
    ma_phong_ban: str = Field(min_length=1, max_length=30, pattern=r"^[A-Z0-9_]+$")
    ten_phong_ban: str = Field(min_length=1, max_length=200)


class SuaPhongBan(BaseModel):
    ten_phong_ban: str | None = Field(None, min_length=1, max_length=200)
    dang_hoat_dong: bool | None = None


class DuyetKyNang(BaseModel):
    hanh_dong: Literal["duyet", "tu_choi", "gop"]
    nhom_id: uuid.UUID | None = None
    #: Gộp: kỹ năng đề xuất thành từ đồng nghĩa của kỹ năng này.
    vao_ky_nang_id: uuid.UUID | None = None


def _vai_tro_json(ds: list[GanVaiTro]) -> str:
    return json.dumps([v.model_dump(mode="json") for v in ds], ensure_ascii=False)


# ------------------------------------------------------------------- người dùng ----

@router.get("/nguoi-dung")
def danh_sach(q: str = Query("", max_length=100),
              nhom: Literal["noi_bo", "ung_vien", "tat_ca"] = "noi_bo",
              pl: PhienLamViec = Csdl(QUAN_TRI)) -> list[dict]:
    """Tài khoản kèm vai trò nội bộ (phạm vi, thời hạn). Tìm theo tên / email không dấu; tối đa 200 dòng."""
    dong = pl.ket_noi.execute(sa.text("""
        SELECT nd.nguoi_dung_id, nd.ho_ten, nd.email::text AS email, nd.trang_thai::text AS trang_thai,
               nd.nguon_tai_khoan::text AS nguon_tai_khoan, nd.lan_dang_nhap_cuoi, nd.ngay_tao,
               nd.phong_ban_id, pb.ten_phong_ban,
               EXISTS (SELECT 1 FROM core.ung_vien uv WHERE uv.nguoi_dung_id = nd.nguoi_dung_id) AS la_ung_vien,
               coalesce((SELECT jsonb_agg(jsonb_build_object(
                           'ma_vai_tro', vt.ma_vai_tro, 'ten_vai_tro', vt.ten_vai_tro,
                           'pham_vi_phong_ban_id', ndvt.pham_vi_phong_ban_id, 'ten_pham_vi', pv.ten_phong_ban,
                           'hieu_luc_den', ndvt.hieu_luc_den, 'ghi_chu', ndvt.ghi_chu,
                           'con_hieu_luc', ndvt.hieu_luc_tu <= now()
                                           AND (ndvt.hieu_luc_den IS NULL OR ndvt.hieu_luc_den > now()))
                           ORDER BY vt.ma_vai_tro)
                           FROM core.nguoi_dung_vai_tro ndvt
                           JOIN core.vai_tro vt ON vt.vai_tro_id = ndvt.vai_tro_id
                           LEFT JOIN core.phong_ban pv ON pv.phong_ban_id = ndvt.pham_vi_phong_ban_id
                          WHERE ndvt.nguoi_dung_id = nd.nguoi_dung_id
                            AND vt.ma_vai_tro = ANY(:noi_bo)), '[]'::jsonb) AS vai_tro
          FROM core.nguoi_dung nd
          LEFT JOIN core.phong_ban pb ON pb.phong_ban_id = nd.phong_ban_id
         WHERE nd.ngay_xoa IS NULL
           AND (:q = '' OR core.bo_dau(nd.ho_ten) ILIKE '%' || core.bo_dau(:q) || '%'
                OR nd.email::text ILIKE '%' || :q || '%')
           AND (:nhom = 'tat_ca'
                OR (:nhom = 'ung_vien') = EXISTS (SELECT 1 FROM core.ung_vien uv WHERE uv.nguoi_dung_id = nd.nguoi_dung_id))
         ORDER BY nd.ho_ten
         LIMIT 200"""), {"q": q.strip(), "nhom": nhom, "noi_bo": list(VAI_TRO_NOI_BO)}).mappings()
    return [dict(r) for r in dong]


@router.post("/nguoi-dung", status_code=201)
def moi(yc: MoiNhanVien, pl: PhienLamViec = Csdl(QUAN_TRI)) -> dict:
    """Mời nhân viên: tài khoản chờ kích hoạt + thư mời đặt mật khẩu (xếp cùng giao dịch, gửi bởi tiến trình gửi thư)."""
    nd_id = pl.ket_noi.execute(sa.text("SELECT core.moi_nhan_vien(:ten, :email, :pb, CAST(:vt AS jsonb))"), {
        "ten": yc.ho_ten, "email": str(yc.email), "pb": yc.phong_ban_id, "vt": _vai_tro_json(yc.vai_tro)}).scalar_one()
    return {"nguoi_dung_id": nd_id}


@router.patch("/nguoi-dung/{nguoi_dung_id}")
def sua(nguoi_dung_id: uuid.UUID, yc: SuaNguoiDung, pl: PhienLamViec = Csdl(QUAN_TRI)) -> dict:
    """Đổi họ tên / phòng ban trực thuộc. Email không đổi ở đây (là tên đăng nhập)."""
    thay = yc.model_dump(exclude_unset=True)
    if not thay:
        raise LoiNghiepVu(422, "khong_co_gi", "Không có gì để sửa")
    so = pl.ket_noi.execute(sa.text(
        "UPDATE core.nguoi_dung SET " + ", ".join(f"{k} = :{k}" for k in thay)
        + " WHERE nguoi_dung_id = :id AND ngay_xoa IS NULL"), {**thay, "id": nguoi_dung_id}).rowcount
    if not so:
        raise LoiNghiepVu(404, "khong_tim_thay", "Không tìm thấy tài khoản")
    return {"nguoi_dung_id": nguoi_dung_id, **thay}


@router.put("/nguoi-dung/{nguoi_dung_id}/vai-tro")
def dat_vai_tro(nguoi_dung_id: uuid.UUID, yc: list[GanVaiTro], pl: PhienLamViec = Csdl(QUAN_TRI)) -> dict:
    """Thay toàn bộ vai trò nội bộ (danh sách rỗng = gỡ hết). Người bị đổi phải đăng nhập lại."""
    n = pl.ket_noi.execute(sa.text("SELECT core.dat_vai_tro_noi_bo(:id, CAST(:vt AS jsonb))"),
                           {"id": nguoi_dung_id, "vt": _vai_tro_json(yc)}).scalar_one()
    return {"nguoi_dung_id": nguoi_dung_id, "so_vai_tro": n}


@router.post("/nguoi-dung/{nguoi_dung_id}/khoa")
def khoa(nguoi_dung_id: uuid.UUID, yc: KhoaTaiKhoan, pl: PhienLamViec = Csdl(QUAN_TRI)) -> dict:
    tt = pl.ket_noi.execute(sa.text("SELECT core.khoa_tai_khoan(:id, :k)"),
                            {"id": nguoi_dung_id, "k": yc.khoa}).scalar_one()
    return {"nguoi_dung_id": nguoi_dung_id, "trang_thai": tt}


@router.post("/nguoi-dung/{nguoi_dung_id}/gui-lai-thu")
def gui_lai_thu(nguoi_dung_id: uuid.UUID, pl: PhienLamViec = Csdl(QUAN_TRI)) -> dict:
    """Chưa kích hoạt (được mời) → thư mời mới; còn lại → thư đặt lại mật khẩu. Tối đa một thư mỗi 2 phút."""
    loai = pl.ket_noi.execute(sa.text("SELECT core.gui_lai_thu_tai_khoan(:id)"), {"id": nguoi_dung_id}).scalar_one()
    return {"nguoi_dung_id": nguoi_dung_id, "loai_thu": loai}


# ------------------------------------------------------------------- phòng ban ----

@router.get("/phong-ban")
def phong_ban(pl: PhienLamViec = Csdl(QUAN_TRI)) -> list[dict]:
    """Cả phòng ban đã ngừng — kèm số nhân viên và số tin để biết ngừng có ảnh hưởng gì."""
    return [dict(r) for r in pl.ket_noi.execute(sa.text("""
        SELECT pb.phong_ban_id, pb.ma_phong_ban, pb.ten_phong_ban, pb.dang_hoat_dong,
               (SELECT count(*) FROM core.nguoi_dung nd WHERE nd.phong_ban_id = pb.phong_ban_id
                   AND nd.ngay_xoa IS NULL) AS so_nhan_vien,
               (SELECT count(*) FROM tuyen_dung.vi_tri_tuyen_dung vt WHERE vt.phong_ban_id = pb.phong_ban_id) AS so_tin
          FROM core.phong_ban pb ORDER BY pb.dang_hoat_dong DESC, pb.ten_phong_ban""")).mappings()]


@router.post("/phong-ban", status_code=201)
def them_phong_ban(yc: PhongBanMoi, pl: PhienLamViec = Csdl(QUAN_TRI)) -> dict:
    return dict(pl.ket_noi.execute(sa.text(
        "INSERT INTO core.phong_ban (ma_phong_ban, ten_phong_ban) VALUES (:ma, :ten) "
        "RETURNING phong_ban_id, ma_phong_ban, ten_phong_ban, dang_hoat_dong"),
        {"ma": yc.ma_phong_ban, "ten": yc.ten_phong_ban}).mappings().one())


@router.patch("/phong-ban/{phong_ban_id}")
def sua_phong_ban(phong_ban_id: uuid.UUID, yc: SuaPhongBan, pl: PhienLamViec = Csdl(QUAN_TRI)) -> dict:
    """Không xoá phòng ban (tin, đơn, phạm vi vai trò trỏ tới nó) — chỉ ngừng: không chọn được cho tin / vai trò mới."""
    thay = {k: v for k, v in yc.model_dump(exclude_unset=True).items() if v is not None}
    if not thay:
        raise LoiNghiepVu(422, "khong_co_gi", "Không có gì để sửa")
    r = pl.ket_noi.execute(sa.text(
        "UPDATE core.phong_ban SET " + ", ".join(f"{k} = :{k}" for k in thay)
        + " WHERE phong_ban_id = :id RETURNING phong_ban_id, ma_phong_ban, ten_phong_ban, dang_hoat_dong"),
        {**thay, "id": phong_ban_id}).mappings().first()
    if r is None:
        raise LoiNghiepVu(404, "khong_tim_thay", "Không tìm thấy phòng ban")
    return dict(r)


# ------------------------------------------------------------- kỹ năng đề xuất ----

@router.get("/nhom-ky-nang")
def nhom_ky_nang(pl: PhienLamViec = Csdl(QUAN_TRI)) -> list[dict]:
    return [dict(r) for r in pl.ket_noi.execute(sa.text("""
        SELECT n.nhom_id, n.ma_nhom, n.ten_nhom, n.thu_tu_hien_thi,
               (SELECT count(*) FROM danh_muc.ky_nang k WHERE k.nhom_id = n.nhom_id AND k.da_duyet) AS so_ky_nang
          FROM danh_muc.nhom_ky_nang n ORDER BY n.thu_tu_hien_thi, n.ten_nhom""")).mappings()]


@router.get("/ky-nang-de-xuat")
def ky_nang_de_xuat(pl: PhienLamViec = Csdl(QUAN_TRI)) -> list[dict]:
    """Kỹ năng chuyên viên đề xuất, chờ duyệt (UC-19): ai đề xuất, lúc nào, kỹ năng gần giống trong danh mục."""
    return [dict(r) for r in pl.ket_noi.execute(sa.text("""
        SELECT kn.ky_nang_id, kn.ten_chuan, kn.mo_ta, kn.ngay_tao, nd.ho_ten AS nguoi_de_xuat,
               coalesce((SELECT jsonb_agg(jsonb_build_object('ky_nang_id', g.ky_nang_id, 'ten_chuan', g.ten_chuan))
                           FROM (SELECT g.ky_nang_id, g.ten_chuan FROM danh_muc.ky_nang g
                                  WHERE g.da_duyet AND g.dang_hoat_dong
                                    AND ext.similarity(lower(core.bo_dau(g.ten_chuan)), lower(core.bo_dau(kn.ten_chuan))) > 0.3
                                  ORDER BY ext.similarity(lower(core.bo_dau(g.ten_chuan)), lower(core.bo_dau(kn.ten_chuan))) DESC
                                  LIMIT 5) g), '[]'::jsonb) AS gan_giong
          FROM danh_muc.ky_nang kn
          LEFT JOIN core.nguoi_dung nd ON nd.nguoi_dung_id = kn.nguoi_tao_id
         WHERE NOT kn.da_duyet AND kn.dang_hoat_dong
         ORDER BY kn.ngay_tao""")).mappings()]


@router.post("/ky-nang/{ky_nang_id}/duyet")
def duyet_ky_nang(ky_nang_id: uuid.UUID, yc: DuyetKyNang, pl: PhienLamViec = Csdl(QUAN_TRI)) -> dict:
    """Duyệt → dùng được ở tiêu chí, bộ trích đọc từ lần nạp từ điển sau; từ chối → ngừng (tên giữ lại để lần đề xuất
    sau biết đã bị từ chối); gộp → thành từ đồng nghĩa của kỹ năng có sẵn rồi ngừng kỹ năng đề xuất."""
    kn = pl.ket_noi
    ten = kn.execute(sa.text("SELECT ten_chuan FROM danh_muc.ky_nang WHERE ky_nang_id = :id "
                             "AND NOT da_duyet AND dang_hoat_dong FOR UPDATE"), {"id": ky_nang_id}).scalar()
    if ten is None:
        raise LoiNghiepVu(404, "khong_tim_thay", "Không có kỹ năng đề xuất này (hoặc đã xử lý)")
    if yc.hanh_dong == "duyet":
        kn.execute(sa.text("UPDATE danh_muc.ky_nang SET da_duyet = true, nhom_id = coalesce(:nhom, nhom_id) "
                           "WHERE ky_nang_id = :id"), {"id": ky_nang_id, "nhom": yc.nhom_id})
    elif yc.hanh_dong == "tu_choi":
        kn.execute(sa.text("UPDATE danh_muc.ky_nang SET dang_hoat_dong = false WHERE ky_nang_id = :id"),
                   {"id": ky_nang_id})
    else:
        if yc.vao_ky_nang_id is None:
            raise LoiNghiepVu(422, "thieu_ky_nang_dich", "Chọn kỹ năng có sẵn để gộp vào")
        if not kn.execute(sa.text("SELECT EXISTS (SELECT 1 FROM danh_muc.ky_nang WHERE ky_nang_id = :id "
                                  "AND da_duyet AND dang_hoat_dong)"), {"id": yc.vao_ky_nang_id}).scalar():
            raise LoiNghiepVu(422, "ky_nang_dich_sai", "Kỹ năng để gộp vào phải đã duyệt và đang dùng")
        kn.execute(sa.text("INSERT INTO danh_muc.tu_dong_nghia (ky_nang_id, tu_dong_nghia, nguon) "
                           "VALUES (:dich, :ten, 'quan_tri')"), {"dich": yc.vao_ky_nang_id, "ten": ten})
        kn.execute(sa.text("UPDATE danh_muc.ky_nang SET dang_hoat_dong = false WHERE ky_nang_id = :id"),
                   {"id": ky_nang_id})
    return {"ky_nang_id": ky_nang_id, "hanh_dong": yc.hanh_dong}


# ------------------------------------------------------------- danh mục kỹ năng ----
# Sửa tay danh mục đã duyệt (0017): tên chuẩn, nhóm, mô tả, ngừng / dùng lại, từ đồng nghĩa; thêm / sửa / xoá nhóm. Danh
# mục là từ điển của bộ trích xuất: worker nạp lại mỗi 5 phút (worker/tai_nguyen.py) — áp cho CV đọc từ đó về sau, CV đã
# đọc không tự đọc lại. Một chuỗi (so không dấu, không hoa thường) chỉ được là tên chuẩn HOẶC từ đồng nghĩa của đúng một
# kỹ năng, nếu không bộ trích ra hai kết quả cho cùng một chữ. Mọi thay đổi vào nhật ký (trigger, 0017).

GHI_CHU_TU_DIEN = ("Bộ trích xuất nạp lại danh mục mỗi 5 phút: thay đổi áp cho CV đọc từ đó về sau; CV đã đọc giữ kết "
                   "quả cũ tới khi được đọc lại.")


class KyNangMoi(BaseModel):
    ten_chuan: str = Field(min_length=1, max_length=100)
    nhom_id: uuid.UUID | None = None
    mo_ta: str | None = Field(None, max_length=500)


class SuaKyNang(BaseModel):
    ten_chuan: str | None = Field(None, min_length=1, max_length=100)
    #: Gửi ``null`` để bỏ nhóm; không gửi thì giữ nguyên.
    nhom_id: uuid.UUID | None = None
    mo_ta: str | None = Field(None, max_length=500)
    dang_hoat_dong: bool | None = None


class TuDongNghiaMoi(BaseModel):
    tu_dong_nghia: str = Field(min_length=1, max_length=100)


class NhomMoi(BaseModel):
    ma_nhom: str = Field(min_length=1, max_length=40, pattern=r"^[a-z0-9_]+$")
    ten_nhom: str = Field(min_length=1, max_length=100)
    thu_tu_hien_thi: int = Field(0, ge=0, le=999)


class SuaNhom(BaseModel):
    ten_nhom: str | None = Field(None, min_length=1, max_length=100)
    thu_tu_hien_thi: int | None = Field(None, ge=0, le=999)


def _trung(kn, chuoi: str, bo_qua_ky_nang: uuid.UUID | None = None, la_tu_dong_nghia: bool = False) -> None:
    """Báo 409 nếu ``chuoi`` đã là tên chuẩn hoặc từ đồng nghĩa (của kỹ năng khác ``bo_qua_ky_nang``)."""
    r = kn.execute(sa.text("""
        SELECT 'ten' AS loai, k.ky_nang_id, k.ten_chuan, k.dang_hoat_dong, k.da_duyet FROM danh_muc.ky_nang k
         WHERE lower(core.bo_dau(k.ten_chuan)) = lower(core.bo_dau(:c))
           AND (CAST(:bo AS uuid) IS NULL OR k.ky_nang_id <> :bo OR :ld)
        UNION ALL
        SELECT 'dong_nghia', k.ky_nang_id, k.ten_chuan, k.dang_hoat_dong, k.da_duyet
          FROM danh_muc.tu_dong_nghia t JOIN danh_muc.ky_nang k ON k.ky_nang_id = t.ky_nang_id
         WHERE lower(core.bo_dau(t.tu_dong_nghia)) = lower(core.bo_dau(:c))
         LIMIT 1"""), {"c": chuoi, "bo": bo_qua_ky_nang, "ld": la_tu_dong_nghia}).mappings().first()
    if r is None:
        return
    if r["loai"] == "ten" and r["ky_nang_id"] == bo_qua_ky_nang:
        raise LoiNghiepVu(409, "trung_ten", f"“{chuoi}” đã là tên chuẩn của chính kỹ năng này")
    trang_thai = "" if r["dang_hoat_dong"] and r["da_duyet"] else (" (đang chờ duyệt)" if not r["da_duyet"] else " (đang ngừng dùng)")
    loai = "tên chuẩn" if r["loai"] == "ten" else "từ đồng nghĩa"
    raise LoiNghiepVu(409, "trung_ten", f"“{chuoi}” đã là {loai} của kỹ năng “{r['ten_chuan']}”{trang_thai}",
                      {"ky_nang_id": str(r["ky_nang_id"])})


def _mot_ky_nang(kn, ky_nang_id: uuid.UUID) -> dict:
    ds = _doc_ky_nang(kn, "k.ky_nang_id = :id", {"id": ky_nang_id})
    if not ds:
        raise LoiNghiepVu(404, "khong_tim_thay", "Không có kỹ năng này trong danh mục đã duyệt")
    return ds[0]


def _doc_ky_nang(kn, dieu_kien: str, ts: dict, gioi_han: int = 1) -> list[dict]:
    return [dict(r) for r in kn.execute(sa.text(f"""
        SELECT k.ky_nang_id, k.ten_chuan, k.mo_ta, k.nhom_id, n.ten_nhom, k.dang_hoat_dong, k.ngay_cap_nhat,
               coalesce((SELECT jsonb_agg(jsonb_build_object('tu_dong_nghia_id', t.tu_dong_nghia_id,
                                                             'tu_dong_nghia', t.tu_dong_nghia, 'nguon', t.nguon)
                                          ORDER BY lower(t.tu_dong_nghia))
                           FROM danh_muc.tu_dong_nghia t WHERE t.ky_nang_id = k.ky_nang_id), '[]'::jsonb) AS tu_dong_nghia,
               (SELECT count(*) FROM tuyen_dung.tieu_chi_sang_loc tc WHERE tc.ky_nang_id = k.ky_nang_id) AS so_tieu_chi
          FROM danh_muc.ky_nang k
          LEFT JOIN danh_muc.nhom_ky_nang n ON n.nhom_id = k.nhom_id
         WHERE k.da_duyet AND {dieu_kien}
         ORDER BY lower(k.ten_chuan)
         LIMIT {int(gioi_han)}"""), ts).mappings()]


@router.get("/ky-nang")
def danh_muc_ky_nang(q: str = Query("", max_length=100), nhom_id: uuid.UUID | None = None,
                     trang_thai: Literal["dang_dung", "ngung", "tat_ca"] = "dang_dung",
                     gioi_han: int = Query(50, ge=1, le=200), pl: PhienLamViec = Csdl(QUAN_TRI)) -> dict:
    """Danh mục kỹ năng đã duyệt: tìm theo tên chuẩn hoặc từ đồng nghĩa (không dấu), lọc theo nhóm / trạng thái."""
    dk = ["(CAST(:nhom AS uuid) IS NULL OR k.nhom_id = :nhom)",
          {"dang_dung": "k.dang_hoat_dong", "ngung": "NOT k.dang_hoat_dong", "tat_ca": "true"}[trang_thai]]
    ts: dict = {"nhom": nhom_id}
    if q.strip():
        ts["q"] = "%" + q.strip().lower() + "%"
        dk.append("""(lower(core.bo_dau(k.ten_chuan)) LIKE core.bo_dau(:q)
                      OR EXISTS (SELECT 1 FROM danh_muc.tu_dong_nghia t WHERE t.ky_nang_id = k.ky_nang_id
                                    AND lower(core.bo_dau(t.tu_dong_nghia)) LIKE core.bo_dau(:q)))""")
    kn = pl.ket_noi
    dieu_kien = " AND ".join(dk)
    tong = kn.execute(sa.text(f"SELECT count(*) FROM danh_muc.ky_nang k WHERE k.da_duyet AND {dieu_kien}"), ts).scalar_one()
    return {"tong": tong, "ky_nang": _doc_ky_nang(kn, dieu_kien, ts, gioi_han), "ghi_chu": GHI_CHU_TU_DIEN}


@router.post("/ky-nang", status_code=201)
def them_ky_nang(yc: KyNangMoi, pl: PhienLamViec = Csdl(QUAN_TRI)) -> dict:
    kn = pl.ket_noi
    ten = yc.ten_chuan.strip()
    _trung(kn, ten)
    kid = kn.execute(sa.text("""
        INSERT INTO danh_muc.ky_nang (ten_chuan, nhom_id, mo_ta, da_duyet, nguoi_tao_id)
        VALUES (:ten, :nhom, :mo_ta, true, core.nguoi_dung_hien_tai()) RETURNING ky_nang_id"""),
        {"ten": ten, "nhom": yc.nhom_id, "mo_ta": (yc.mo_ta or "").strip() or None}).scalar_one()
    return _mot_ky_nang(kn, kid)


@router.patch("/ky-nang/{ky_nang_id}")
def sua_ky_nang(ky_nang_id: uuid.UUID, yc: SuaKyNang, pl: PhienLamViec = Csdl(QUAN_TRI)) -> dict:
    kn = pl.ket_noi
    _mot_ky_nang(kn, ky_nang_id)
    gan, ts = [], {"id": ky_nang_id}
    if yc.ten_chuan is not None:
        ts["ten"] = yc.ten_chuan.strip()
        _trung(kn, ts["ten"], ky_nang_id)
        gan.append("ten_chuan = :ten")
    if "nhom_id" in yc.model_fields_set:
        gan.append("nhom_id = :nhom")
        ts["nhom"] = yc.nhom_id
    if "mo_ta" in yc.model_fields_set:
        gan.append("mo_ta = :mo_ta")
        ts["mo_ta"] = (yc.mo_ta or "").strip() or None
    if yc.dang_hoat_dong is not None:
        gan.append("dang_hoat_dong = :hd")
        ts["hd"] = yc.dang_hoat_dong
    if gan:
        kn.execute(sa.text(f"UPDATE danh_muc.ky_nang SET {', '.join(gan)} WHERE ky_nang_id = :id"), ts)
    return _mot_ky_nang(kn, ky_nang_id)


@router.post("/ky-nang/{ky_nang_id}/tu-dong-nghia", status_code=201)
def them_tu_dong_nghia(ky_nang_id: uuid.UUID, yc: TuDongNghiaMoi, pl: PhienLamViec = Csdl(QUAN_TRI)) -> dict:
    kn = pl.ket_noi
    _mot_ky_nang(kn, ky_nang_id)
    tu = yc.tu_dong_nghia.strip()
    _trung(kn, tu, ky_nang_id, la_tu_dong_nghia=True)
    kn.execute(sa.text("INSERT INTO danh_muc.tu_dong_nghia (ky_nang_id, tu_dong_nghia, nguon) "
                       "VALUES (:id, :tu, 'quan_tri')"), {"id": ky_nang_id, "tu": tu})
    return _mot_ky_nang(kn, ky_nang_id)


@router.delete("/tu-dong-nghia/{tu_dong_nghia_id}")
def xoa_tu_dong_nghia(tu_dong_nghia_id: uuid.UUID, pl: PhienLamViec = Csdl(QUAN_TRI)) -> dict:
    kid = pl.ket_noi.execute(sa.text("DELETE FROM danh_muc.tu_dong_nghia WHERE tu_dong_nghia_id = :id "
                                     "RETURNING ky_nang_id"), {"id": tu_dong_nghia_id}).scalar()
    if kid is None:
        raise LoiNghiepVu(404, "khong_tim_thay", "Không có từ đồng nghĩa này")
    return _mot_ky_nang(pl.ket_noi, kid)


@router.post("/nhom-ky-nang", status_code=201)
def them_nhom(yc: NhomMoi, pl: PhienLamViec = Csdl(QUAN_TRI)) -> dict:
    return dict(pl.ket_noi.execute(sa.text("""
        INSERT INTO danh_muc.nhom_ky_nang (ma_nhom, ten_nhom, thu_tu_hien_thi) VALUES (:ma, :ten, :tt)
        RETURNING nhom_id, ma_nhom, ten_nhom, thu_tu_hien_thi"""),
        {"ma": yc.ma_nhom, "ten": yc.ten_nhom.strip(), "tt": yc.thu_tu_hien_thi}).mappings().one())


@router.patch("/nhom-ky-nang/{nhom_id}")
def sua_nhom(nhom_id: uuid.UUID, yc: SuaNhom, pl: PhienLamViec = Csdl(QUAN_TRI)) -> dict:
    r = pl.ket_noi.execute(sa.text("""
        UPDATE danh_muc.nhom_ky_nang SET ten_nhom = coalesce(:ten, ten_nhom), thu_tu_hien_thi = coalesce(:tt, thu_tu_hien_thi)
         WHERE nhom_id = :id RETURNING nhom_id, ma_nhom, ten_nhom, thu_tu_hien_thi"""),
        {"id": nhom_id, "ten": yc.ten_nhom.strip() if yc.ten_nhom else None, "tt": yc.thu_tu_hien_thi}).mappings().first()
    if r is None:
        raise LoiNghiepVu(404, "khong_tim_thay", "Không có nhóm kỹ năng này")
    return dict(r)


@router.delete("/nhom-ky-nang/{nhom_id}", status_code=204)
def xoa_nhom(nhom_id: uuid.UUID, pl: PhienLamViec = Csdl(QUAN_TRI)) -> None:
    kn = pl.ket_noi
    so = kn.execute(sa.text("SELECT count(*) FROM danh_muc.ky_nang WHERE nhom_id = :id"), {"id": nhom_id}).scalar_one()
    if so:
        raise LoiNghiepVu(409, "nhom_con_ky_nang", f"Nhóm còn {so} kỹ năng — chuyển chúng sang nhóm khác trước khi xoá")
    if not kn.execute(sa.text("DELETE FROM danh_muc.nhom_ky_nang WHERE nhom_id = :id"), {"id": nhom_id}).rowcount:
        raise LoiNghiepVu(404, "khong_tim_thay", "Không có nhóm kỹ năng này")


# ------------------------------------------------------------------- tham số ----
# UC-20 (0016). Màn hình chỉ cho sửa tham số mà hệ thống THẬT SỰ đọc; tham số cố định thì hiện kèm lý do; dòng có trong
# database mà không thứ gì đọc thì ghi rõ là không có tác dụng — sửa một con số không ai đọc là lừa người dùng.

def _so(v, tu: float, den: float, nguyen: bool = False) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and tu <= v <= den and (not nguyen or float(v).is_integer())


THAM_SO: dict[str, dict] = {
    "ai.nguong_do_tin_cay": {
        "nhom": "ai", "kieu": "so", "mac_dinh": 0.75, "sua_duoc": True,
        "mo_ta": "Độ tin cậy trích xuất dưới ngưỡng này thì hồ sơ bị gắn cờ cần kiểm tra tay — KHÔNG bị loại",
        "anh_huong": "Áp cho CV đọc từ nay về sau; CV đã đọc giữ cờ cũ.", "gioi_han": "0,3 – 0,95",
        "kiem": lambda v: _so(v, 0.3, 0.95)},
    "cham_diem.nguong_hien_thi": {
        "nhom": "cham_diem", "kieu": "doi_tuong", "mac_dinh": {"phu_hop": 60, "rat_phu_hop": 80}, "sua_duoc": True,
        "mo_ta": "Ngưỡng tô màu điểm trên bảng xếp hạng — chỉ để quét bằng mắt, KHÔNG dùng để loại hồ sơ",
        "anh_huong": "Có hiệu lực ngay ở bảng xếp hạng.", "gioi_han": "0 ≤ phù hợp < rất phù hợp ≤ 100",
        "kiem": lambda v: isinstance(v, dict) and set(v) == {"phu_hop", "rat_phu_hop"}
        and _so(v["phu_hop"], 0, 100) and _so(v["rat_phu_hop"], 0, 100) and v["phu_hop"] < v["rat_phu_hop"]},
    "luu_tru.so_thang_luu_ho_so": {
        "nhom": "luu_tru", "kieu": "so", "mac_dinh": 24, "sua_duoc": True,
        "mo_ta": "Số tháng giữ hồ sơ ứng viên kể từ lần hoạt động cuối (Luật Bảo vệ dữ liệu cá nhân 2025); đang có đơn chưa khép thì không tính",
        "anh_huong": "Lần dọn hằng ngày kế tiếp: hồ sơ quá hạn bị ẩn danh và xoá tệp CV — KHÔNG hoàn tác được.",
        "gioi_han": "6 – 120 tháng", "kiem": lambda v: _so(v, 6, 120, nguyen=True)},
    "luu_tru.so_ngay_giu_tep_lo_nhap": {
        "nhom": "luu_tru", "kieu": "so", "mac_dinh": 30, "sua_duoc": True,
        "mo_ta": "Số ngày giữ tệp của dòng lô nhập CV không thành hồ sơ (bỏ qua, trùng, đã có đơn) — tính từ lúc xử lý dòng; "
                 "dòng chưa ai xác nhận quá số ngày này thì tự bỏ qua",
        "anh_huong": "Lượt dọn kế tiếp: tệp quá hạn bị xoá cùng họ tên / email / SĐT đọc được — KHÔNG hoàn tác được.",
        "gioi_han": "7 – 365 ngày", "kiem": lambda v: _so(v, 7, 365, nguyen=True)},
    "tep.dung_luong_toi_da_mb": {
        "nhom": "tep", "kieu": "so", "sua_duoc": False, "mo_ta": "Dung lượng tối đa của một tệp CV (MB)",
        "ly_do": "Đặt khi triển khai (biến môi trường SANG_LOC_KICH_THUOC_TEP_TOI_DA); máy chủ web chặn yêu cầu trên 6 MB."},
    "tep.dinh_dang_cho_phep": {
        "nhom": "tep", "kieu": "danh_sach", "sua_duoc": False, "mac_dinh": ["pdf", "docx", "jpg", "png"],
        "mo_ta": "Định dạng tệp CV được nhận",
        "ly_do": "Nhận dạng theo chữ ký tệp trong mã nguồn — thêm định dạng phải viết bộ đọc cho nó (.doc chưa đọc được)."},
    "cham_diem.ty_le_ky_nang_bat_buoc": {
        "nhom": "cham_diem", "kieu": "so", "sua_duoc": False, "mac_dinh": 0.7,
        "mo_ta": "Kỹ năng bắt buộc chiếm 70% trọng số của thành phần kỹ năng",
        "ly_do": "Cố định theo lúc huấn luyện mô hình xếp hạng — đổi thì đặc trưng lệch với mô hình."},
    "cham_diem.trong_so_mac_dinh": {
        "nhom": "cham_diem", "kieu": "doi_tuong", "sua_duoc": False,
        "mac_dinh": {"ky_nang": 0.4, "kinh_nghiem": 0.3, "hoc_van": 0.2, "ngoai_ngu": 0.1},
        "mo_ta": "Trọng số mặc định của bốn thành phần điểm",
        "ly_do": "Mỗi tin tự khai trọng số ở màn hình tiêu chí; mặc định này là cách mô hình được huấn luyện."},
}


class SuaThamSo(BaseModel):
    gia_tri: float | int | dict | list


@router.get("/tham-so")
def tham_so(pl: PhienLamViec = Csdl(QUAN_TRI)) -> dict:
    from ..cau_hinh import cau_hinh
    kn = pl.ket_noi
    db = {r["ma_tham_so"]: dict(r) for r in kn.execute(sa.text("""
        SELECT t.ma_tham_so, t.gia_tri, t.mo_ta, t.ngay_cap_nhat, nd.ho_ten AS nguoi_sua
          FROM danh_muc.tham_so_he_thong t LEFT JOIN core.nguoi_dung nd ON nd.nguoi_dung_id = t.nguoi_sua_id""")).mappings()}
    ds = []
    for ma, d in THAM_SO.items():
        dong = db.get(ma, {})
        # Tham số cố định: hiện giá trị mã nguồn / cấu hình THẬT SỰ dùng, không phải dòng (có thể cũ) trong database.
        gia_tri = (cau_hinh().kich_thuoc_tep_toi_da // (1024 * 1024) if ma == "tep.dung_luong_toi_da_mb"
                   else dong.get("gia_tri", d.get("mac_dinh")) if d["sua_duoc"] else d.get("mac_dinh"))
        ds.append({"ma_tham_so": ma, "nhom": d["nhom"], "mo_ta": d["mo_ta"], "gia_tri": gia_tri,
                   "trang_thai": "sua_duoc" if d["sua_duoc"] else "co_dinh", "ly_do": d.get("ly_do"),
                   "anh_huong": d.get("anh_huong"), "gioi_han": d.get("gioi_han"),
                   "nguoi_sua": dong.get("nguoi_sua"), "ngay_cap_nhat": dong.get("ngay_cap_nhat") if dong.get("nguoi_sua") else None})
    for ma, dong in sorted(db.items()):
        if ma not in THAM_SO:
            ds.append({"ma_tham_so": ma, "nhom": ma.split(".")[0], "mo_ta": dong["mo_ta"], "gia_tri": dong["gia_tri"],
                       "trang_thai": "khong_dung", "ly_do": "Có trong database nhưng không thành phần nào đọc — sửa không có tác dụng."})
    thong_ke = dict(kn.execute(sa.text("""
        SELECT count(*) FILTER (WHERE uv.ngay_het_han_luu < CURRENT_DATE + 30 AND nd.ho_ten <> 'Đã ẩn danh') AS sap_het_han_30_ngay,
               count(*) FILTER (WHERE nd.ho_ten = 'Đã ẩn danh') AS da_an_danh
          FROM core.ung_vien uv JOIN core.nguoi_dung nd ON nd.nguoi_dung_id = uv.nguoi_dung_id""")).mappings().one())
    return {"tham_so": ds, "luu_tru": thong_ke}


@router.put("/tham-so/{ma_tham_so}")
def sua_tham_so(ma_tham_so: str, yc: SuaThamSo, pl: PhienLamViec = Csdl(QUAN_TRI)) -> dict:
    d = THAM_SO.get(ma_tham_so)
    if d is None or not d["sua_duoc"]:
        raise LoiNghiepVu(422, "khong_sua_duoc", "Tham số này không sửa được trên màn hình")
    if not d["kiem"](yc.gia_tri):
        raise LoiNghiepVu(422, "gia_tri_sai", f"Giá trị phải trong khoảng {d['gioi_han']}")
    pl.ket_noi.execute(sa.text("""
        INSERT INTO danh_muc.tham_so_he_thong (ma_tham_so, gia_tri, kieu_du_lieu, mo_ta, nhom_tham_so, nguoi_sua_id)
        VALUES (:ma, CAST(:gt AS jsonb), :kieu, :mo_ta, :nhom, core.nguoi_dung_hien_tai())
        ON CONFLICT (ma_tham_so) DO UPDATE
           SET gia_tri = EXCLUDED.gia_tri, nguoi_sua_id = EXCLUDED.nguoi_sua_id"""),
        {"ma": ma_tham_so, "gt": json.dumps(yc.gia_tri), "kieu": d["kieu"], "mo_ta": d["mo_ta"], "nhom": d["nhom"]})
    return {"ma_tham_so": ma_tham_so, "gia_tri": yc.gia_tri}
