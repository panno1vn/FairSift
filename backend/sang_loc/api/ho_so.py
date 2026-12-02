"""Tệp CV: ứng viên tải lên, xem, xoá; nội bộ tải về để đọc (có ghi nhật ký truy cập).

Định dạng nhận ra bằng **chữ ký tệp** (vài byte đầu), không tin phần đuôi tên tệp hay
Content-Type trình duyệt gửi. Tệp tải lên xong ở ``cho_xu_ly``; worker AI lấy ra bóc tách.
"""
from __future__ import annotations

import hashlib
import json
import uuid

import sqlalchemy as sa
from fastapi import APIRouter, File, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field, field_validator

from ..cau_hinh import cau_hinh
from ..luu_tru import dinh_dang_tep, khoa_moi, kho_tep
from .loi import LoiNghiepVu
from .phu_thuoc import TRUONG_BO_PHAN, TUYEN_DUNG, UNG_VIEN, Csdl, PhienLamViec

router = APIRouter(prefix="/ho-so-cv", tags=["Hồ sơ CV"])

#: Đơn ở các trạng thái này đã được xét trên thông tin lúc đó — ứng viên không sửa thông tin của CV đó nữa
#: (hàm ho_so.sua_trich_xuat chặn lại; ở đây chỉ để giao diện biết mà ẩn nút).
DON_DA_QUA_SANG_LOC = ("vao_vong_phong_van", "da_phong_van", "trung_tuyen")

KIEU_MIME = {"pdf": "application/pdf", "png": "image/png", "jpg": "image/jpeg",
             "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}


def nhan_dinh_dang(du_lieu: bytes) -> str:
    """Định dạng theo chữ ký tệp; không nhận ra thì ném lỗi 415."""
    dd = dinh_dang_tep(du_lieu)
    if dd is not None:
        return dd
    if du_lieu.startswith(b"\xd0\xcf\x11\xe0"):
        raise LoiNghiepVu(415, "dinh_dang_chua_ho_tro",
                          "Tệp .doc (Word 97–2003) chưa đọc được; hãy lưu lại thành .docx hoặc PDF")
    raise LoiNghiepVu(415, "dinh_dang_chua_ho_tro", "Chỉ nhận PDF, DOCX, JPG hoặc PNG")


@router.post("", status_code=201)
async def tai_len(tep: UploadFile = File(...), pl: PhienLamViec = Csdl(UNG_VIEN)) -> dict:
    toi_da = cau_hinh().kich_thuoc_tep_toi_da
    du_lieu = await tep.read(toi_da + 1)
    if len(du_lieu) > toi_da:
        raise LoiNghiepVu(413, "tep_qua_lon", f"Tệp vượt quá {toi_da // (1024 * 1024)} MB")
    if not du_lieu:
        raise LoiNghiepVu(422, "tep_rong", "Tệp rỗng")
    dinh_dang = nhan_dinh_dang(du_lieu)
    ten_tep = (tep.filename or f"cv.{dinh_dang}").replace("\x00", "")[-200:]
    ma_bam = hashlib.sha256(du_lieu).digest()
    khoa = khoa_moi(dinh_dang)
    kn = pl.ket_noi
    try:
        cv = kn.execute(sa.text("""
            INSERT INTO ho_so.ho_so_cv (ung_vien_id, ten_tep, khoa_luu_tru, dinh_dang, kich_thuoc_byte,
                                        ma_bam_tep, phien_ban)
            SELECT core.ung_vien_hien_tai(), :ten, :khoa, CAST(:dd AS ho_so.e_dinh_dang_cv), :kt, :bam,
                   coalesce((SELECT max(phien_ban) FROM ho_so.ho_so_cv
                              WHERE ung_vien_id = core.ung_vien_hien_tai() AND ngay_xoa IS NULL), 0) + 1
            RETURNING cv_id, ten_tep, dinh_dang, kich_thuoc_byte, phien_ban, trang_thai_boc_tach, ngay_tai_len"""),
            {"ten": ten_tep, "khoa": khoa, "dd": dinh_dang, "kt": len(du_lieu), "bam": ma_bam}).mappings().one()
    except sa.exc.IntegrityError as e:
        rang_buoc = getattr(getattr(e.orig, "diag", None), "constraint_name", "")
        if rang_buoc == "ho_so_cv_ma_bam_uq":
            raise LoiNghiepVu(409, "cv_da_co", "Bạn đã tải lên đúng tệp này rồi") from None
        raise
    # Ghi tệp TRONG giao dịch: ghi lỗi thì dòng vừa thêm bị rollback theo.
    kho_tep().luu(khoa, du_lieu)
    return dict(cv)


@router.get("")
def cua_toi(pl: PhienLamViec = Csdl(UNG_VIEN)) -> list[dict]:
    return [dict(r) for r in pl.ket_noi.execute(sa.text("""
        SELECT cv_id, ten_tep, dinh_dang, kich_thuoc_byte, phien_ban, trang_thai_boc_tach, ngay_tai_len
          FROM ho_so.ho_so_cv WHERE ngay_xoa IS NULL ORDER BY phien_ban DESC""")).mappings()]


@router.get("/{cv_id}")
def chi_tiet(cv_id: uuid.UUID, pl: PhienLamViec = Csdl(UNG_VIEN)) -> dict:
    """CV của tôi và những gì hệ thống đọc được từ nó (bước "Kiểm tra thông tin trước khi nộp", Hình 16).

    Ứng viên thấy kỹ năng, số năm, bậc học, chứng chỉ hệ thống trích ra — không có điểm hay thứ hạng nào.
    """
    kn = pl.ket_noi
    cv = kn.execute(sa.text("""
        SELECT cv_id, ten_tep, dinh_dang, kich_thuoc_byte, phien_ban, trang_thai_boc_tach, loi_gan_nhat, ngay_tai_len
          FROM ho_so.ho_so_cv WHERE cv_id = :id AND ngay_xoa IS NULL"""), {"id": cv_id}).mappings().first()
    if cv is None:
        raise LoiNghiepVu(404, "khong_tim_thay", "Không tìm thấy CV")
    tx = kn.execute(sa.text("SELECT trich_xuat_id FROM ho_so.thong_tin_trich_xuat "
                            "WHERE cv_id = :id AND la_ban_moi_nhat"), {"id": cv_id}).scalar()
    trich = None
    if tx:
        ban = doc_ban_trich(kn, tx)
        trich = {k: ban[k] for k in ("can_kiem_tra_tay", "ly_do_kiem_tra_tay", "nguon_van_ban", "so_nam_kinh_nghiem",
                                     "nguon_trich_xuat", "ngay_sua")}
        trich["bac_hoc"] = ban["ten_bac"]
        trich["ky_nang"] = [k["ten_chuan"] for k in ban["ky_nang"]]
        trich["ngoai_ngu"] = [{k: n[k] for k in ("ten_ngon_ngu", "ten_chung_chi", "diem_chung_chi")}
                              for n in ban["ngoai_ngu"]]
        trich["chinh_sua"] = {k: ban[k] for k in ("so_nam_kinh_nghiem", "bac_hoc", "ky_nang", "ngoai_ngu")}
    # Sửa được khi hệ thống đọc xong (kể cả không đọc được — ứng viên tự khai) và CV chưa dùng cho đơn đã qua sàng lọc.
    sua_duoc = cv["trang_thai_boc_tach"] in ("thanh_cong", "that_bai") and not kn.execute(sa.text(
        "SELECT EXISTS (SELECT 1 FROM tuyen_dung.don_ung_tuyen WHERE cv_id = :id "
        "AND trang_thai::text = ANY(:tt))"), {"id": cv_id, "tt": list(DON_DA_QUA_SANG_LOC)}).scalar()
    return {**dict(cv), "trich_xuat": trich, "sua_duoc": sua_duoc}


def doc_ban_trich(kn, trich_xuat_id: uuid.UUID) -> dict:
    """Một bản trích ở dạng người đọc / sửa được — dùng chung cho ứng viên, chuyên viên và phần so với bản AI.

    Số năm và bậc học theo đúng thứ tự của ``ho_so.v_ho_so_khuyet_danh`` (dòng ``kinh_nghiem`` / ``hoc_van`` trước,
    con số trong ``du_lieu_tho`` sau) — người xem thấy đúng thứ bước chấm dùng. Không đọc thẳng view đó: nó chỉ cấp
    cho dịch vụ AI. Tính tháng giống ``ho_so.so_thang_kinh_nghiem`` (hàm đó không cấp cho ứng viên). Không có độ tin
    cậy hay điểm nào: hàm này cũng phục vụ ứng viên.
    """
    tx = kn.execute(sa.text("""
        SELECT tx.trich_xuat_id, tx.can_kiem_tra_tay, tx.ly_do_kiem_tra_tay, tx.nguon_trich_xuat::text,
               tx.sua_tu_id, tx.ngay_sua, tx.nguoi_sua_id,
               tx.du_lieu_tho ->> 'nguon_van_ban' AS nguon_van_ban,
               tx.du_lieu_tho #>> '{nguoi_sua,ghi_chu}' AS ghi_chu_sua,
               CASE WHEN EXISTS (SELECT 1 FROM ho_so.kinh_nghiem k WHERE k.trich_xuat_id = tx.trich_xuat_id)
                    THEN round((SELECT sum(GREATEST(0,
                                  (EXTRACT(YEAR  FROM age(coalesce(k.den_thang, CURRENT_DATE), k.tu_thang)) * 12
                                 + EXTRACT(MONTH FROM age(coalesce(k.den_thang, CURRENT_DATE), k.tu_thang)))::int))
                                  FROM ho_so.kinh_nghiem k WHERE k.trich_xuat_id = tx.trich_xuat_id) / 12.0, 1)
                    WHEN jsonb_typeof(tx.du_lieu_tho -> 'so_nam_kinh_nghiem') = 'number'
                    THEN round((tx.du_lieu_tho ->> 'so_nam_kinh_nghiem')::numeric, 1)
               END AS so_nam_kinh_nghiem,
               coalesce((SELECT b.ma_bac FROM ho_so.hoc_van hv JOIN danh_muc.bac_hoc_van b ON b.bac_id = hv.bac_id
                          WHERE hv.trich_xuat_id = tx.trich_xuat_id ORDER BY b.thu_bac DESC LIMIT 1),
                        (SELECT b.ma_bac FROM danh_muc.bac_hoc_van b
                          WHERE b.ma_bac = tx.du_lieu_tho ->> 'bac_hoc')) AS bac_hoc
          FROM ho_so.thong_tin_trich_xuat tx WHERE tx.trich_xuat_id = :tx"""), {"tx": trich_xuat_id}).mappings().one()
    ban = dict(tx)
    ban["so_nam_kinh_nghiem"] = float(tx["so_nam_kinh_nghiem"]) if tx["so_nam_kinh_nghiem"] is not None else None
    ban["ten_bac"] = kn.execute(sa.text("SELECT ten_bac FROM danh_muc.bac_hoc_van WHERE ma_bac = :m"),
                                {"m": tx["bac_hoc"]}).scalar() if tx["bac_hoc"] else None
    ban["ky_nang"] = [dict(r) for r in kn.execute(sa.text("""
        SELECT k.ky_nang_id, k.ten_chuan, ck.nguon_trich_xuat::text AS nguon
          FROM ho_so.cv_ky_nang ck JOIN danh_muc.ky_nang k ON k.ky_nang_id = ck.ky_nang_id
         WHERE ck.trich_xuat_id = :tx ORDER BY k.ten_chuan"""), {"tx": trich_xuat_id}).mappings()]
    ban["ngoai_ngu"] = [dict(r) for r in kn.execute(sa.text("""
        SELECT n.ma_ngon_ngu, n.ten_ngon_ngu, nn.ten_chung_chi, nn.diem_chung_chi
          FROM ho_so.ngoai_ngu_cv nn JOIN danh_muc.ngon_ngu n ON n.ngon_ngu_id = nn.ngon_ngu_id
         WHERE nn.trich_xuat_id = :tx ORDER BY n.ten_ngon_ngu"""), {"tx": trich_xuat_id}).mappings()]
    for n in ban["ngoai_ngu"]:
        n["diem_chung_chi"] = float(n["diem_chung_chi"]) if n["diem_chung_chi"] is not None else None
    return ban


class NgoaiNguKhai(BaseModel):
    ma_ngon_ngu: str = Field(min_length=2, max_length=10)
    ten_chung_chi: str = Field(min_length=1, max_length=50)
    diem: float | None = Field(None, ge=0, le=1000)


class SuaTrichXuat(BaseModel):
    """Bốn thứ bước chấm dùng. Số năm ``None`` = "không rõ" (khác 0 năm)."""
    so_nam_kinh_nghiem: float | None = Field(None, ge=0, le=60)
    bac_hoc: str | None = Field(None, max_length=30)
    ky_nang: list[uuid.UUID] = Field(default_factory=list, max_length=200)
    ngoai_ngu: list[NgoaiNguKhai] = Field(default_factory=list, max_length=10)
    ghi_chu: str | None = Field(None, max_length=500)

    @field_validator("ngoai_ngu")
    @classmethod
    def _moi_ngon_ngu_mot_dong(cls, v: list[NgoaiNguKhai]) -> list[NgoaiNguKhai]:
        if len({n.ma_ngon_ngu for n in v}) != len(v):
            raise ValueError("mỗi ngôn ngữ chỉ khai một chứng chỉ (chứng chỉ quy đổi cao nhất)")
        return v


@router.put("/{cv_id}/trich-xuat")
def sua_trich_xuat(cv_id: uuid.UUID, yc: SuaTrichXuat, pl: PhienLamViec = Csdl(UNG_VIEN, TUYEN_DUNG)) -> dict:
    """Ứng viên sửa / chuyên viên bổ sung thông tin hệ thống đọc từ CV (UC-04, UC-26).

    Không ghi đè bản của AI: ``ho_so.sua_trich_xuat`` tạo bản mới đứng tên người sửa, giữ bản AI làm nhãn người, và
    đưa các đơn đã chấm bằng CV này về hàng đợi chấm lại. Quyền (CV của mình / trong phạm vi), trạng thái đọc CV, đơn đã
    vào vòng phỏng vấn — hàm kiểm ở database.
    """
    du_lieu = yc.model_dump(mode="json")
    du_lieu["ngoai_ngu"] = [{"ma_ngon_ngu": n["ma_ngon_ngu"], "ten_chung_chi": n["ten_chung_chi"], "diem": n["diem"]}
                            for n in du_lieu["ngoai_ngu"]]
    kq = pl.ket_noi.execute(sa.text("SELECT ho_so.sua_trich_xuat(:cv, CAST(:nd AS jsonb))"),
                            {"cv": cv_id, "nd": json.dumps(du_lieu, ensure_ascii=False)}).scalar_one()
    return {**kq, "ban_moi": doc_ban_trich(pl.ket_noi, uuid.UUID(kq["trich_xuat_id"]))}


@router.delete("/{cv_id}", status_code=204)
def xoa(cv_id: uuid.UUID, pl: PhienLamViec = Csdl(UNG_VIEN)) -> Response:
    """Xoá mềm. Tệp gốc giữ tới khi job ẩn danh hoá (``core.an_danh_ho_so_het_han``) dọn,
    vì đơn đã nộp bằng CV này vẫn cần đối chiếu."""
    so = pl.ket_noi.execute(sa.text("UPDATE ho_so.ho_so_cv SET ngay_xoa = now() "
                                    "WHERE cv_id = :id AND ngay_xoa IS NULL"), {"id": cv_id}).rowcount
    if not so:
        raise LoiNghiepVu(404, "khong_tim_thay", "Không tìm thấy CV")
    return Response(status_code=204)


@router.get("/{cv_id}/tep")
def tai_ve(cv_id: uuid.UUID, pl: PhienLamViec = Csdl(UNG_VIEN, TUYEN_DUNG, TRUONG_BO_PHAN)) -> Response:
    cv = pl.ket_noi.execute(sa.text(
        "SELECT ten_tep, khoa_luu_tru, dinh_dang FROM ho_so.ho_so_cv WHERE cv_id = :id AND ngay_xoa IS NULL"),
        {"id": cv_id}).mappings().first()
    if cv is None:     # RLS: không phải CV của mình / ngoài phạm vi thì cũng như không tồn tại
        raise LoiNghiepVu(404, "khong_tim_thay", "Không tìm thấy CV")
    pl.ket_noi.execute(sa.text(
        "INSERT INTO audit.nhat_ky_truy_cap_cv (cv_id, nguoi_dung_id, muc_dich, dia_chi_ip) "
        "VALUES (:cv, core.nguoi_dung_hien_tai(), 'tai_ve', "
        "NULLIF(current_setting('app.dia_chi_ip', true), '')::inet)"), {"cv": cv_id})
    du_lieu = kho_tep().doc(cv["khoa_luu_tru"])
    ten_ascii = f"cv-{cv_id}.{cv['dinh_dang']}"
    return Response(du_lieu, media_type=KIEU_MIME[cv["dinh_dang"]],
                    headers={"Content-Disposition": f'attachment; filename="{ten_ascii}"',
                             "Cache-Control": "no-store"})
