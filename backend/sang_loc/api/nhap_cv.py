"""Nhập CV hàng loạt (kế hoạch cải tiến đợt 2, giai đoạn 1b): chuyên viên nhập CV tải về từ TopCV, VietnamWorks,
đính kèm email… vào một tin.

Luồng: tạo lô (``POST /vi-tri/{id}/lo-nhap``) → tải từng tệp lên (``POST /lo-nhap/{id}/tep``, mỗi tệp một request ≤
5 MB — vừa giới hạn của Caddy; ZIP giải nén ở trình duyệt) → worker đọc họ tên / email / SĐT → chuyên viên xem, sửa,
xác nhận (``POST /lo-nhap/{id}/xac-nhan``) → hàm ``ho_so.nhap_cv_ho`` gộp hồ sơ trùng, tạo tài khoản chờ kích hoạt +
CV + đơn → đơn đi qua đúng luồng chấm như đơn tự nộp. Không bước nào tự loại hồ sơ.
"""
from __future__ import annotations

import hashlib
import json
import uuid

import sqlalchemy as sa
from fastapi import APIRouter, File, Form, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.exc import DBAPIError

from ..cau_hinh import cau_hinh
from ..luu_tru import khoa_moi, kho_tep
from .don import NguonUngTuyen
from .ho_so import nhan_dinh_dang
from .loi import LoiNghiepVu, dich_loi_csdl
from .phu_thuoc import NOI_BO, TUYEN_DUNG, Csdl, PhienLamViec

router = APIRouter(tags=["Nhập CV hàng loạt"])

#: Khớp CHECK của tuyen_dung.lo_nhap_cv (db/models/tuyen_dung.py, SO_TEP_TOI_DA_MOT_LO).
SO_TEP_TOI_DA = 50
_COT_DONG = """dl.dong_id, dl.thu_tu, dl.ten_tep, dl.dinh_dang, dl.kich_thuoc_byte, dl.trang_thai,
               dl.ho_ten_doc_duoc, dl.email_doc_duoc, dl.sdt_doc_duoc, dl.loi, dl.ung_vien_id, dl.don_id,
               dl.ngay_xac_nhan, dl.ngay_xoa_tep"""
_RANG_BUOC = {"d_email_check": "Email không đúng định dạng",
              "d_dien_thoai_check": "Số điện thoại không đúng định dạng",
              "nguoi_dung_ho_ten_check": "Họ tên cần 2 – 150 ký tự"}


class TaoLo(BaseModel):
    nguon: NguonUngTuyen
    so_tep: int = Field(ge=1, le=SO_TEP_TOI_DA)
    ghi_chu: str | None = Field(None, max_length=1000)


class XacNhanDong(BaseModel):
    dong_id: uuid.UUID
    #: Để trống = dùng giá trị worker đọc được; điền = chuyên viên sửa / bổ sung.
    ho_ten: str | None = Field(None, max_length=150)
    email: str | None = Field(None, max_length=254)
    so_dien_thoai: str | None = Field(None, max_length=20)


class XacNhan(BaseModel):
    dong: list[XacNhanDong] = Field(min_length=1, max_length=SO_TEP_TOI_DA)


class BoQua(BaseModel):
    ly_do: str = Field(min_length=3, max_length=500)


def _lo(pl: PhienLamViec, lo_id: uuid.UUID) -> dict:
    lo = pl.ket_noi.execute(sa.text("""
        SELECT lo.lo_id, lo.vi_tri_id, vt.ma_vi_tri, vt.tieu_de, lo.nguon_ung_tuyen, lo.so_tep, lo.ghi_chu,
               lo.nguoi_nhap_id, nd.ho_ten AS nguoi_nhap, lo.ngay_tao
          FROM tuyen_dung.lo_nhap_cv lo
          JOIN tuyen_dung.vi_tri_tuyen_dung vt ON vt.vi_tri_id = lo.vi_tri_id
          LEFT JOIN core.nguoi_dung nd ON nd.nguoi_dung_id = lo.nguoi_nhap_id
         WHERE lo.lo_id = :id"""), {"id": lo_id}).mappings().first()
    if lo is None:
        raise LoiNghiepVu(404, "khong_tim_thay", "Không tìm thấy lô nhập")
    return dict(lo)


@router.post("/vi-tri/{vi_tri_id}/lo-nhap", status_code=201)
def tao_lo(vi_tri_id: uuid.UUID, yc: TaoLo, pl: PhienLamViec = Csdl(TUYEN_DUNG)) -> dict:
    kn = pl.ket_noi
    tt = kn.execute(sa.text("SELECT trang_thai FROM tuyen_dung.vi_tri_tuyen_dung WHERE vi_tri_id = :id"),
                    {"id": vi_tri_id}).scalar()
    if tt is None:
        raise LoiNghiepVu(404, "khong_tim_thay", "Không tìm thấy tin tuyển dụng")
    if tt not in ("dang_dang", "tam_dung"):
        raise LoiNghiepVu(409, "tin_khong_nhan_ho_so", "Chỉ nhập CV được vào tin đang đăng hoặc tạm dừng")
    lo_id = kn.execute(sa.text("""
        INSERT INTO tuyen_dung.lo_nhap_cv (vi_tri_id, nguon_ung_tuyen, nguoi_nhap_id, so_tep, ghi_chu)
        VALUES (:vt, CAST(:nguon AS tuyen_dung.e_nguon_ung_tuyen), core.nguoi_dung_hien_tai(), :so, :gc)
        RETURNING lo_id"""), {"vt": vi_tri_id, "nguon": yc.nguon, "so": yc.so_tep, "gc": yc.ghi_chu}).scalar_one()
    return _lo(pl, lo_id)


@router.post("/lo-nhap/{lo_id}/tep", status_code=201)
async def tai_tep(lo_id: uuid.UUID, thu_tu: int = Form(..., ge=1, le=SO_TEP_TOI_DA),
                  tep: UploadFile = File(...), pl: PhienLamViec = Csdl(TUYEN_DUNG)) -> dict:
    """Một tệp của lô. ``thu_tu`` do giao diện đánh (1, 2, …): gửi lại đúng thứ tự đã có thì báo trùng, không
    thêm dòng thứ hai."""
    kn = pl.ket_noi
    lo = _lo(pl, lo_id)
    if lo["nguoi_nhap_id"] != pl.nguoi.nguoi_dung_id:
        raise LoiNghiepVu(403, "khong_co_quyen", "Chỉ người tạo lô mới thêm tệp vào lô")
    if thu_tu > lo["so_tep"]:
        raise LoiNghiepVu(422, "qua_so_tep", f"Lô này khai {lo['so_tep']} tệp")
    toi_da = cau_hinh().kich_thuoc_tep_toi_da
    du_lieu = await tep.read(toi_da + 1)
    if len(du_lieu) > toi_da:
        raise LoiNghiepVu(413, "tep_qua_lon", f"Tệp vượt quá {toi_da // (1024 * 1024)} MB")
    if not du_lieu:
        raise LoiNghiepVu(422, "tep_rong", "Tệp rỗng")
    dinh_dang = nhan_dinh_dang(du_lieu)
    ma_bam = hashlib.sha256(du_lieu).digest()
    trung = kn.execute(sa.text("SELECT thu_tu FROM tuyen_dung.dong_lo_nhap WHERE lo_id = :lo AND ma_bam_tep = :bam"),
                       {"lo": lo_id, "bam": ma_bam}).scalar()
    if trung is not None:
        raise LoiNghiepVu(409, "trung_tep", f"Trùng nội dung với tệp số {trung} trong lô")
    khoa = khoa_moi(dinh_dang)
    ten_tep = (tep.filename or f"cv.{dinh_dang}").replace("\x00", "")[-200:]
    try:
        dong_id = kn.execute(sa.text("""
            INSERT INTO tuyen_dung.dong_lo_nhap (lo_id, thu_tu, ten_tep, khoa_luu_tru, dinh_dang, kich_thuoc_byte,
                                                 ma_bam_tep)
            VALUES (:lo, :tt, :ten, :khoa, CAST(:dd AS ho_so.e_dinh_dang_cv), :kt, :bam)
            RETURNING dong_id"""),
            {"lo": lo_id, "tt": thu_tu, "ten": ten_tep, "khoa": khoa, "dd": dinh_dang, "kt": len(du_lieu),
             "bam": ma_bam}).scalar_one()
    except sa.exc.IntegrityError as e:
        if getattr(getattr(e.orig, "diag", None), "constraint_name", "") == "dong_lo_nhap_lo_id_thu_tu_key":
            raise LoiNghiepVu(409, "da_tai", f"Tệp số {thu_tu} của lô đã được tải lên") from None
        raise
    # Ghi tệp TRONG giao dịch: ghi lỗi thì dòng vừa thêm bị rollback theo.
    kho_tep().luu(khoa, du_lieu)
    return {"dong_id": dong_id, "thu_tu": thu_tu, "ten_tep": ten_tep, "dinh_dang": dinh_dang, "trang_thai": "cho_doc"}


@router.get("/vi-tri/{vi_tri_id}/lo-nhap")
def danh_sach_lo(vi_tri_id: uuid.UUID, pl: PhienLamViec = Csdl(*NOI_BO)) -> list[dict]:
    return [dict(r) for r in pl.ket_noi.execute(sa.text("""
        SELECT lo.lo_id, lo.nguon_ung_tuyen, lo.so_tep, lo.ghi_chu, nd.ho_ten AS nguoi_nhap, lo.ngay_tao,
               count(dl.dong_id) AS so_dong,
               count(*) FILTER (WHERE dl.trang_thai IN ('cho_doc', 'dang_doc')) AS dang_doc,
               count(*) FILTER (WHERE dl.trang_thai IN ('da_doc', 'loi_doc')) AS cho_xac_nhan,
               count(*) FILTER (WHERE dl.trang_thai = 'da_nhap') AS da_nhap,
               count(*) FILTER (WHERE dl.trang_thai = 'da_co_don') AS da_co_don,
               count(*) FILTER (WHERE dl.trang_thai = 'bo_qua') AS bo_qua
          FROM tuyen_dung.lo_nhap_cv lo
          LEFT JOIN tuyen_dung.dong_lo_nhap dl ON dl.lo_id = lo.lo_id
          LEFT JOIN core.nguoi_dung nd ON nd.nguoi_dung_id = lo.nguoi_nhap_id
         WHERE lo.vi_tri_id = :vt
         GROUP BY lo.lo_id, nd.ho_ten
         ORDER BY lo.ngay_tao DESC"""), {"vt": vi_tri_id}).mappings()]


@router.get("/lo-nhap/{lo_id}")
def chi_tiet_lo(lo_id: uuid.UUID, pl: PhienLamViec = Csdl(*NOI_BO)) -> dict:
    lo = _lo(pl, lo_id)
    lo["dong"] = [dict(r) for r in pl.ket_noi.execute(sa.text(f"""
        SELECT {_COT_DONG}, nd.ho_ten AS ung_vien
          FROM tuyen_dung.dong_lo_nhap dl
          LEFT JOIN core.ung_vien uv   ON uv.ung_vien_id = dl.ung_vien_id
          LEFT JOIN core.nguoi_dung nd ON nd.nguoi_dung_id = uv.nguoi_dung_id
         WHERE dl.lo_id = :lo
         ORDER BY dl.thu_tu"""), {"lo": lo_id}).mappings()]
    return lo


@router.post("/lo-nhap/{lo_id}/xac-nhan")
def xac_nhan(lo_id: uuid.UUID, yc: XacNhan, pl: PhienLamViec = Csdl(TUYEN_DUNG)) -> dict:
    """Xác nhận nhiều dòng một lần. Mỗi dòng một SAVEPOINT: dòng lỗi (thiếu email, email sai…) không làm hỏng các
    dòng khác — kết quả từng dòng trả về để chuyên viên sửa rồi xác nhận lại."""
    kn = pl.ket_noi
    _lo(pl, lo_id)
    thuoc_lo = set(kn.execute(sa.text("SELECT dong_id FROM tuyen_dung.dong_lo_nhap WHERE lo_id = :lo"),
                              {"lo": lo_id}).scalars())
    ket_qua = []
    for d in yc.dong:
        if d.dong_id not in thuoc_lo:
            ket_qua.append({"dong_id": d.dong_id, "trang_thai": "loi", "loi": "Dòng không thuộc lô này"})
            continue
        try:
            with kn.begin_nested():
                r = kn.execute(sa.text("SELECT ho_so.nhap_cv_ho(:id, :ten, :email, :sdt)"),
                               {"id": d.dong_id, "ten": d.ho_ten, "email": d.email, "sdt": d.so_dien_thoai}).scalar_one()
            kq = r if isinstance(r, dict) else json.loads(r)
            ket_qua.append({"dong_id": d.dong_id, **kq})
        except DBAPIError as e:
            dich = dich_loi_csdl(e)
            if dich is None:
                raise
            rang_buoc = (dich[3] or {}).get("rang_buoc")
            ket_qua.append({"dong_id": d.dong_id, "trang_thai": "loi", "loi": _RANG_BUOC.get(rang_buoc, dich[2])})
    return {"lo_id": lo_id, "ket_qua": ket_qua}


@router.post("/lo-nhap/{lo_id}/dong/{dong_id}/bo-qua")
def bo_qua(lo_id: uuid.UUID, dong_id: uuid.UUID, yc: BoQua, pl: PhienLamViec = Csdl(TUYEN_DUNG)) -> dict:
    so = pl.ket_noi.execute(sa.text("""
        UPDATE tuyen_dung.dong_lo_nhap
           SET trang_thai = 'bo_qua', loi = :ly_do, nguoi_xac_nhan_id = core.nguoi_dung_hien_tai(), ngay_xac_nhan = now()
         WHERE dong_id = :id AND lo_id = :lo AND trang_thai IN ('da_doc', 'loi_doc')"""),
        {"id": dong_id, "lo": lo_id, "ly_do": yc.ly_do}).rowcount
    if not so:
        raise LoiNghiepVu(409, "khong_bo_qua_duoc", "Chỉ bỏ qua được dòng đã đọc xong mà chưa nhập")
    return {"dong_id": dong_id, "trang_thai": "bo_qua"}
