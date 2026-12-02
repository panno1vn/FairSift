"""Đơn ứng tuyển: ứng viên nộp / theo dõi / rút; nội bộ xem chi tiết, chuyển trạng thái, báo sai.

Mọi chuyển trạng thái do người bấm phải nằm trong ``trang_thai.CHUYEN_DON`` (Hình 10). Không có
endpoint nào cho phép đặt ``da_cham_diem`` hay sửa điểm: điểm chỉ do worker AI sinh ra.
"""
from __future__ import annotations

import uuid
from typing import Literal

import sqlalchemy as sa
from fastapi import APIRouter
from pydantic import BaseModel, Field

from ..trang_thai import CHUYEN_DON, duoc_chuyen_don
from .ho_so import doc_ban_trich
from .loi import LoiNghiepVu
from .phu_thuoc import NOI_BO, TRUONG_BO_PHAN, TUYEN_DUNG, UNG_VIEN, Csdl, PhienLamViec

router = APIRouter(tags=["Đơn ứng tuyển"])


#: Đúng các nhãn của ENUM tuyen_dung.e_nguon_ung_tuyen (db/models/kieu.py, NguonUngTuyen).
NguonUngTuyen = Literal["trang_cong_ty", "topcv", "vietnamworks", "linkedin", "facebook", "email", "gioi_thieu", "khac"]


class NopDon(BaseModel):
    vi_tri_id: uuid.UUID
    cv_id: uuid.UUID
    thu_tuyen: str | None = Field(None, max_length=5000)
    #: Kênh đưa ứng viên tới — tham số ``?nguon=`` trên link đăng ở TopCV, LinkedIn…
    nguon: NguonUngTuyen = "trang_cong_ty"


class DoiTrangThaiDon(BaseModel):
    trang_thai: str
    ghi_chu: str | None = Field(None, max_length=2000)
    #: Gửi thư báo kết quả cho ứng viên — chỉ với "không trúng tuyển" / "trúng tuyển", và chỉ khi người bấm chọn.
    #: Mặc định KHÔNG gửi: hệ thống không tự báo kết quả.
    gui_thu: bool = False


class BaoSai(BaseModel):
    loai_loi: Literal["trich_xuat_sai", "thieu_ky_nang", "khop_sai_ky_nang", "diem_khong_hop_ly", "khac"]
    mo_ta: str = Field(min_length=3, max_length=2000)


def _trang_thai_don(pl: PhienLamViec, don_id: uuid.UUID) -> str:
    tt = pl.ket_noi.execute(sa.text("SELECT trang_thai FROM tuyen_dung.don_ung_tuyen WHERE don_id = :id FOR UPDATE"),
                            {"id": don_id}).scalar()
    if tt is None:
        raise LoiNghiepVu(404, "khong_tim_thay", "Không tìm thấy đơn ứng tuyển")
    return tt


def _chuyen(pl: PhienLamViec, don_id: uuid.UUID, den: str, ghi_chu: str | None = None) -> dict:
    tu = _trang_thai_don(pl, don_id)
    if not duoc_chuyen_don(pl.nguoi.vai_tro, tu, den):
        raise LoiNghiepVu(409, "chuyen_trang_thai_sai", f"Không chuyển được đơn từ {tu} sang {den}")
    gan, ts = "trang_thai = CAST(:den AS tuyen_dung.e_trang_thai_don)", {"den": den, "id": don_id}
    if ghi_chu is not None and pl.nguoi.vai_tro in (TUYEN_DUNG,):
        gan += ", ghi_chu = :ghi_chu"
        ts["ghi_chu"] = ghi_chu
    pl.ket_noi.execute(sa.text(f"UPDATE tuyen_dung.don_ung_tuyen SET {gan} WHERE don_id = :id"), ts)
    return {"don_id": don_id, "tu": tu, "trang_thai": den}


# ------------------------------------------------------------------ ứng viên ----

@router.post("/don", status_code=201)
def nop(yc: NopDon, pl: PhienLamViec = Csdl(UNG_VIEN)) -> dict:
    kn = pl.ket_noi
    vt = kn.execute(sa.text("SELECT trang_thai, han_nop_ho_so FROM tuyen_dung.vi_tri_tuyen_dung "
                            "WHERE vi_tri_id = :id"), {"id": yc.vi_tri_id}).mappings().first()
    if vt is None or vt["trang_thai"] != "dang_dang":
        raise LoiNghiepVu(409, "tin_khong_nhan_ho_so", "Tin này hiện không nhận hồ sơ")
    if vt["han_nop_ho_so"] is not None and kn.execute(sa.text("SELECT CURRENT_DATE > :h"),
                                                      {"h": vt["han_nop_ho_so"]}).scalar():
        raise LoiNghiepVu(409, "het_han_nop", "Đã quá hạn nộp hồ sơ")
    # Khoá ngoại không chịu RLS: phải tự kiểm CV là của mình, nếu không ứng viên đoán được
    # uuid CV người khác là nộp hộ được. Migration 0007 lặp lại kiểm tra này bằng trigger.
    if not kn.execute(sa.text("SELECT EXISTS (SELECT 1 FROM ho_so.ho_so_cv WHERE cv_id = :id AND ngay_xoa IS NULL)"),
                      {"id": yc.cv_id}).scalar():
        raise LoiNghiepVu(422, "cv_khong_hop_le", "CV không tồn tại hoặc không phải của bạn")
    try:
        d = kn.execute(sa.text("""
            INSERT INTO tuyen_dung.don_ung_tuyen (vi_tri_id, ung_vien_id, cv_id, thu_tuyen, nguon_ung_tuyen)
            VALUES (:vi_tri_id, core.ung_vien_hien_tai(), :cv_id, :thu_tuyen,
                    CAST(:nguon AS tuyen_dung.e_nguon_ung_tuyen))
            RETURNING don_id, vi_tri_id, cv_id, trang_thai, nguon_ung_tuyen, ngay_nop"""), yc.model_dump()).mappings().one()
    except sa.exc.IntegrityError as e:
        if getattr(getattr(e.orig, "diag", None), "constraint_name", "") == "don_dang_xu_ly_uq":
            raise LoiNghiepVu(409, "da_nop", "Bạn đang có một đơn chưa khép lại ở vị trí này") from None
        raise
    return dict(d)


@router.get("/don/cua-toi")
def cua_toi(pl: PhienLamViec = Csdl(UNG_VIEN)) -> list[dict]:
    """Kỹ năng khớp / còn thiếu của từng đơn — không có điểm, thứ hạng (phép thử 15). Đơn trúng tuyển kèm ngày dự
    kiến nhận việc và phản hồi của ứng viên (cột ứng viên đọc được của quyết định — không có điểm, lý do)."""
    return [dict(r) for r in pl.ket_noi.execute(sa.text("""
        SELECT k.*, qd.ngay_du_kien_nhan_viec, qd.ung_vien_phan_hoi
          FROM tuyen_dung.v_ket_qua_cua_toi k
          LEFT JOIN tuyen_dung.quyet_dinh_tuyen_dung qd ON qd.don_id = k.don_id AND qd.ket_qua = 'trung_tuyen'
         ORDER BY k.ngay_nop DESC""")).mappings()]


@router.post("/don/{don_id}/rut")
def rut(don_id: uuid.UUID, pl: PhienLamViec = Csdl(UNG_VIEN)) -> dict:
    return _chuyen(pl, don_id, "rut_ho_so")


def _phan_hoi_nhan_viec(pl: PhienLamViec, don_id: uuid.UUID, phan_hoi: str) -> None:
    pl.ket_noi.execute(sa.text("UPDATE tuyen_dung.quyet_dinh_tuyen_dung SET ung_vien_phan_hoi = :ph "
                               "WHERE don_id = :id AND ket_qua = 'trung_tuyen'"), {"ph": phan_hoi, "id": don_id})


@router.post("/don/{don_id}/tu-choi-nhan-viec")
def tu_choi(don_id: uuid.UUID, pl: PhienLamViec = Csdl(UNG_VIEN)) -> dict:
    kq = _chuyen(pl, don_id, "ung_vien_tu_choi")
    _phan_hoi_nhan_viec(pl, don_id, "tu_choi")
    return kq


@router.post("/don/{don_id}/nhan-viec")
def nhan_viec(don_id: uuid.UUID, pl: PhienLamViec = Csdl(UNG_VIEN)) -> dict:
    """Ứng viên đồng ý nhận việc — ghi phản hồi vào quyết định; đơn giữ ở trúng tuyển."""
    if _trang_thai_don(pl, don_id) != "trung_tuyen":
        raise LoiNghiepVu(409, "chua_trung_tuyen", "Chỉ phản hồi nhận việc cho đơn trúng tuyển")
    _phan_hoi_nhan_viec(pl, don_id, "dong_y")
    return {"don_id": don_id, "ung_vien_phan_hoi": "dong_y"}


# -------------------------------------------------------------------- nội bộ ----

@router.get("/don/{don_id}")
def chi_tiet(don_id: uuid.UUID, pl: PhienLamViec = Csdl(*NOI_BO)) -> dict:
    """Khung chi tiết của bảng xếp hạng: hai cột điểm, phần giải thích, dữ liệu đã trích."""
    kn = pl.ket_noi
    hang = kn.execute(sa.text("SELECT * FROM tuyen_dung.v_bang_xep_hang WHERE don_id = :id"),
                      {"id": don_id}).mappings().first()
    if hang is None:
        raise LoiNghiepVu(404, "khong_tim_thay", "Không tìm thấy đơn ứng tuyển")
    cv_id = kn.execute(sa.text("SELECT cv_id FROM tuyen_dung.don_ung_tuyen WHERE don_id = :id"),
                       {"id": don_id}).scalar_one()
    tx = kn.execute(sa.text("""
        SELECT trich_xuat_id, tom_tat, do_tin_cay, can_kiem_tra_tay, ly_do_kiem_tra_tay, ngay_trich_xuat,
               nguon_trich_xuat::text
          FROM ho_so.thong_tin_trich_xuat WHERE cv_id = :cv AND la_ban_moi_nhat"""), {"cv": cv_id}).mappings().first()
    boc_tach = kn.execute(sa.text("SELECT trang_thai_boc_tach::text FROM ho_so.ho_so_cv WHERE cv_id = :cv"),
                          {"cv": cv_id}).scalar()
    ban, ban_ai, nguoi_sua = None, None, None
    if tx:
        ban = doc_ban_trich(kn, tx["trich_xuat_id"])
        if ban["nguon_trich_xuat"] != "ai_trich_xuat":
            # Bản AI gốc: lần ngược sua_tu_id tới bản đầu tiên do bộ trích làm (sửa nhiều lần vẫn so với AI).
            goc = kn.execute(sa.text("""
                WITH RECURSIVE chuoi AS (
                  SELECT trich_xuat_id, sua_tu_id, nguon_trich_xuat FROM ho_so.thong_tin_trich_xuat WHERE trich_xuat_id = :tx
                  UNION ALL
                  SELECT t.trich_xuat_id, t.sua_tu_id, t.nguon_trich_xuat
                    FROM ho_so.thong_tin_trich_xuat t JOIN chuoi c ON t.trich_xuat_id = c.sua_tu_id)
                SELECT trich_xuat_id FROM chuoi WHERE nguon_trich_xuat = 'ai_trich_xuat' LIMIT 1"""),
                {"tx": tx["trich_xuat_id"]}).scalar()
            ban_ai = doc_ban_trich(kn, goc) if goc else None
            nguoi_sua = kn.execute(sa.text("SELECT ho_ten FROM core.ten_nhan_vien(ARRAY[CAST(:id AS uuid)])"),
                                   {"id": ban["nguoi_sua_id"]}).scalar() or "Ứng viên"
    ky_nang, ngoai_ngu = [], []
    if tx:
        ky_nang = [dict(r) for r in kn.execute(sa.text("""
            SELECT ck.ten_tho, kn.ten_chuan, ck.do_khop_danh_muc
              FROM ho_so.cv_ky_nang ck LEFT JOIN danh_muc.ky_nang kn ON kn.ky_nang_id = ck.ky_nang_id
             WHERE ck.trich_xuat_id = :tx ORDER BY kn.ten_chuan"""), {"tx": tx["trich_xuat_id"]}).mappings()]
        ngoai_ngu = [dict(r) for r in kn.execute(sa.text("""
            SELECT n.ten_ngon_ngu, nn.ten_chung_chi, nn.diem_chung_chi
              FROM ho_so.ngoai_ngu_cv nn JOIN danh_muc.ngon_ngu n ON n.ngon_ngu_id = nn.ngon_ngu_id
             WHERE nn.trich_xuat_id = :tx"""), {"tx": tx["trich_xuat_id"]}).mappings()]
    ket_qua = [dict(r) for r in kn.execute(sa.text("""
        SELECT cham_diem_id, nguon_cham, diem_tong, diem_ky_nang, diem_kinh_nghiem, diem_hoc_van,
               diem_ngoai_ngu, thu_hang, dat_tieu_chi_bat_buoc, ly_do_khong_dat, giai_thich, ngay_cham,
               trong_so_da_dung
          FROM tuyen_dung.ket_qua_cham_diem
         WHERE don_id = :id AND la_ban_moi_nhat ORDER BY nguon_cham"""), {"id": don_id}).mappings()]
    chi_tiet_kn = [dict(r) for r in kn.execute(sa.text("""
        SELECT nguon_cham, loai_tieu_chi, ky_nang, bat_buoc, trong_so, cach_khop, muc_khop, diem_dong_gop, ghi_chu
          FROM tuyen_dung.v_giai_thich_diem WHERE don_id = :id
         ORDER BY nguon_cham, bat_buoc DESC, ky_nang"""), {"id": don_id}).mappings()]
    # Mũi tên đi được từ trạng thái hiện tại với vai trò đang dùng — giao diện chỉ hiện đúng các nút này,
    # không giữ một bản sao bảng mũi tên phải đồng bộ tay (trigger database vẫn kiểm lại).
    chuyen_duoc = sorted(CHUYEN_DON.get(pl.nguoi.vai_tro, {}).get(hang["trang_thai_don"], set()))
    return {"don": dict(hang), "cv_id": cv_id, "chuyen_duoc": chuyen_duoc,
            "trich_xuat": dict(tx) if tx else None, "ky_nang": ky_nang,
            # Sửa thông tin trích xuất (giai đoạn 5): bản đang dùng ở dạng sửa được, bản AI gốc để so, người sửa.
            "ban_trich": ban, "ban_ai": ban_ai, "nguoi_sua": nguoi_sua,
            "sua_trich_duoc": pl.nguoi.vai_tro == TUYEN_DUNG and boc_tach in ("thanh_cong", "that_bai"),
            "ngoai_ngu": ngoai_ngu, "ket_qua": ket_qua, "chi_tiet_ky_nang": chi_tiet_kn}


@router.post("/don/{don_id}/trang-thai")
def doi_trang_thai(don_id: uuid.UUID, yc: DoiTrangThaiDon,
                   pl: PhienLamViec = Csdl(TUYEN_DUNG, TRUONG_BO_PHAN)) -> dict:
    if yc.gui_thu and yc.trang_thai not in ("khong_trung_tuyen", "trung_tuyen"):
        raise LoiNghiepVu(422, "khong_gui_thu_duoc", "Chỉ gửi thư kết quả khi chuyển sang không trúng tuyển / trúng tuyển")
    # Mũi tên có điều kiện ngoài sơ đồ (0012, 0019) — chỉ báo khi mũi tên đúng sơ đồ, để lỗi sai sơ đồ vẫn là lỗi sai sơ đồ.
    if yc.trang_thai in ("trung_tuyen", "khong_trung_tuyen", "da_phong_van") and duoc_chuyen_don(
            pl.nguoi.vai_tro, tu := _trang_thai_don(pl, don_id), yc.trang_thai):
        if yc.trang_thai == "trung_tuyen" or (yc.trang_thai == "khong_trung_tuyen" and tu == "da_phong_van"):
            # Trigger kiem_tra_trang_thai_don cũng chặn; ở đây báo rõ đường đúng.
            raise LoiNghiepVu(409, "can_quyet_dinh", "Kết quả sau phỏng vấn ra bằng quyết định tuyển dụng của trưởng bộ "
                                                     "phận (POST /don/{id}/quyet-dinh)")
        # Loại ở vòng hồ sơ (da_cham_diem → khong_trung_tuyen) không cần quyết định; "đã phỏng vấn" cần buổi đã xong.
        if yc.trang_thai == "da_phong_van" and not pl.ket_noi.execute(sa.text(
                "SELECT EXISTS (SELECT 1 FROM tuyen_dung.lich_phong_van "
                "WHERE don_id = :id AND trang_thai = 'hoan_thanh')"), {"id": don_id}).scalar():
            raise LoiNghiepVu(409, "chua_phong_van", "Chưa có buổi phỏng vấn nào hoàn thành (có phiếu đánh giá)")
    kq = _chuyen(pl, don_id, yc.trang_thai, yc.ghi_chu)
    if yc.gui_thu:
        # Cùng giao dịch với đổi trạng thái: đổi không thành thì không có thư.
        kq["da_xep_thu"] = pl.ket_noi.execute(sa.text("SELECT tuyen_dung.xep_thu_ket_qua(:id)"),
                                              {"id": don_id}).scalar_one()
    return kq


@router.post("/don/{don_id}/cham-lai")
def cham_lai(don_id: uuid.UUID, pl: PhienLamViec = Csdl(TUYEN_DUNG)) -> dict:
    """Sau khi bổ sung tay thông tin AI đọc thiếu (UC-26): gỡ cờ kiểm tra tay của bản trích
    mới nhất và đưa đơn về hàng đợi chấm (``can_kiem_tra_tay → dang_sang_loc``)."""
    kq = _chuyen(pl, don_id, "dang_sang_loc")
    pl.ket_noi.execute(sa.text("""
        UPDATE ho_so.thong_tin_trich_xuat tx
           SET can_kiem_tra_tay = false, ly_do_kiem_tra_tay = NULL,
               nguoi_sua_id = core.nguoi_dung_hien_tai(), ngay_sua = now()
          FROM tuyen_dung.don_ung_tuyen d
         WHERE d.don_id = :id AND tx.cv_id = d.cv_id AND tx.la_ban_moi_nhat"""), {"id": don_id})
    return kq


@router.get("/kiem-tra-tay")
def hang_cho_kiem_tra_tay(pl: PhienLamViec = Csdl(TUYEN_DUNG, TRUONG_BO_PHAN)) -> list[dict]:
    return [dict(r) for r in pl.ket_noi.execute(sa.text(
        "SELECT * FROM tuyen_dung.v_can_kiem_tra_tay ORDER BY ngay_nop")).mappings()]


@router.post("/ket-qua/{cham_diem_id}/bao-sai", status_code=201)
def bao_sai(cham_diem_id: uuid.UUID, yc: BaoSai, pl: PhienLamViec = Csdl(TUYEN_DUNG)) -> dict:
    """Nút "Báo sai kết quả" (mục 6.5). Phản hồi này là một nguồn nhãn người cho vòng sau."""
    if not pl.ket_noi.execute(sa.text("SELECT EXISTS (SELECT 1 FROM tuyen_dung.ket_qua_cham_diem "
                                      "WHERE cham_diem_id = :id)"), {"id": cham_diem_id}).scalar():
        raise LoiNghiepVu(404, "khong_tim_thay", "Không tìm thấy kết quả chấm điểm")
    d = pl.ket_noi.execute(sa.text("""
        INSERT INTO tuyen_dung.phan_hoi_ket_qua (cham_diem_id, nguoi_bao_id, loai_loi, mo_ta)
        VALUES (:id, core.nguoi_dung_hien_tai(), :loai_loi, :mo_ta)
        RETURNING phan_hoi_id, ngay_bao"""), {"id": cham_diem_id, **yc.model_dump()}).mappings().one()
    return dict(d)
