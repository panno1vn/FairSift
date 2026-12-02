"""Đọc liên hệ cho lô nhập CV hàng loạt (giai đoạn 1b): ``dong_lo_nhap`` ``cho_doc`` → ``da_doc`` / ``loi_doc``.

Chạy bằng ``dis_dich_vu_ai``, cùng kiểu hàng đợi với ``boc_tach`` (``FOR UPDATE SKIP LOCKED``, giao dịch ngắn, đọc tệp
ngoài giao dịch). Worker chỉ GHI họ tên / email / SĐT đọc được — quyền theo cột không cho đọc lại, RLS không cho sửa
dòng đã đọc xong — và không tạo tài khoản: chuyên viên xem, sửa rồi xác nhận qua ``ho_so.nhap_cv_ho``. Sau khi xác
nhận, tệp đi qua ``boc_tach`` như mọi CV (đọc chữ lần hai; đổi lại không phải lưu văn bản CV xuống database).
"""
from __future__ import annotations

import hashlib
import uuid

import sqlalchemy as sa

from ..ai import doc_van_ban, lien_he
from ..csdl import ROLE_DICH_VU_AI, giao_dich
from ..luu_tru import kho_tep
from ..nhat_ky import log
from .tai_nguyen import TaiNguyen

_log = log("worker.doc_lien_he")
SO_LAN_THU_TOI_DA = 3


def tra_lai_qua_han(phut: int) -> int:
    with giao_dich(ROLE_DICH_VU_AI) as kn:
        n = kn.execute(sa.text("""
            UPDATE tuyen_dung.dong_lo_nhap
               SET trang_thai = CASE WHEN so_lan_thu >= :toi_da THEN 'loi_doc' ELSE 'cho_doc' END
                                ::tuyen_dung.e_trang_thai_dong_nhap,
                   loi = CASE WHEN so_lan_thu >= :toi_da THEN 'Quá thời gian đọc (worker dừng giữa chừng)' END
             WHERE trang_thai = 'dang_doc'
               AND ngay_cap_nhat < now() - make_interval(mins => :p)"""),
            {"p": phut, "toi_da": SO_LAN_THU_TOI_DA}).rowcount
    if n:
        _log.warning("trả lại hàng đợi %d dòng nhập quá hạn", n)
    return n


def nhan_viec() -> dict | None:
    with giao_dich(ROLE_DICH_VU_AI) as kn:
        r = kn.execute(sa.text("""
            UPDATE tuyen_dung.dong_lo_nhap d
               SET trang_thai = 'dang_doc', so_lan_thu = d.so_lan_thu + 1
             WHERE d.dong_id = (SELECT x.dong_id FROM tuyen_dung.dong_lo_nhap x
                                 WHERE x.trang_thai = 'cho_doc' AND x.so_lan_thu < :toi_da
                                 ORDER BY x.ngay_tao
                                 LIMIT 1 FOR UPDATE SKIP LOCKED)
            RETURNING d.dong_id, d.khoa_luu_tru, d.dinh_dang, d.ma_bam_tep, d.so_lan_thu"""),
            {"toi_da": SO_LAN_THU_TOI_DA}).mappings().first()
        return dict(r) if r else None


_KIEU = {"trang_thai": "tuyen_dung.e_trang_thai_dong_nhap", "email_doc_duoc": "core.d_email",
         "sdt_doc_duoc": "core.d_dien_thoai"}


def _ket_thuc(dong_id: uuid.UUID, **cot) -> None:
    gan = ", ".join(f"{k} = CAST(:{k} AS {_KIEU[k]})" if k in _KIEU else f"{k} = :{k}" for k in cot)
    with giao_dich(ROLE_DICH_VU_AI) as kn:
        kn.execute(sa.text(f"UPDATE tuyen_dung.dong_lo_nhap SET {gan} WHERE dong_id = :id AND trang_thai = 'dang_doc'"),
                   {"id": dong_id, **cot})


def _loi(viec: dict, loi: str, vinh_vien: bool) -> None:
    het_luot = vinh_vien or viec["so_lan_thu"] >= SO_LAN_THU_TOI_DA
    _ket_thuc(viec["dong_id"], trang_thai="loi_doc" if het_luot else "cho_doc", loi=loi[:500] if het_luot else None)


def xu_ly(tn: TaiNguyen, viec: dict) -> bool:
    dong_id = viec["dong_id"]
    try:
        du_lieu = kho_tep().doc(viec["khoa_luu_tru"])
    except (OSError, ValueError) as e:
        _loi(viec, f"Không đọc được tệp đã lưu: {type(e).__name__}", vinh_vien=False)
        _log.error("dòng nhập %s: không đọc được tệp", dong_id)
        return False
    if hashlib.sha256(du_lieu).digest() != bytes(viec["ma_bam_tep"]):
        _loi(viec, "Tệp đã lưu không khớp mã băm lúc tải lên", vinh_vien=True)
        return False
    try:
        vb = doc_van_ban.doc(du_lieu, viec["dinh_dang"], tn.ch.lenh_tesseract, tn.ch.ngon_ngu_ocr)
    except doc_van_ban.LoiDocVanBan as e:
        # Không đọc được chữ vẫn nhập được: chuyên viên tự điền họ tên / email, CV sang "cần kiểm tra tay".
        _loi(viec, str(e), vinh_vien=not e.tam_thoi)
        _log.warning("dòng nhập %s: %s", dong_id, e)
        return False
    lh = lien_he.doc(vb.noi_dung)
    _ket_thuc(dong_id, trang_thai="da_doc", loi=None, ho_ten_doc_duoc=lh.ho_ten, email_doc_duoc=lh.email,
              sdt_doc_duoc=lh.so_dien_thoai)
    # Không ghi họ tên / email vào log — chỉ ghi đọc được hay không.
    _log.info("đọc liên hệ xong dòng nhập %s", dong_id, extra={"them": {
        "co_ho_ten": lh.ho_ten is not None, "co_email": lh.email is not None, "nguon_van_ban": vb.nguon}})
    return True
