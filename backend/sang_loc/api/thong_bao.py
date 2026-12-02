"""Thông báo trong ứng dụng (``core.thong_bao``): lời mời / huỷ phỏng vấn, ứng viên xác nhận / xin đổi lịch, nhắc ra
quyết định, kết quả hồ sơ. Thông báo sinh từ trigger cùng giao dịch với sự kiện (``10_ham_trigger.sql``, mục 13) —
ở đây chỉ đọc và đánh dấu đã đọc, luôn lọc theo chính người đang đăng nhập (quản trị viên đọc được mọi dòng theo RLS,
nhưng chuông chỉ hiện thông báo của mình)."""
from __future__ import annotations

import uuid

import sqlalchemy as sa
from fastapi import APIRouter

from .loi import LoiNghiepVu
from .phu_thuoc import Csdl, PhienLamViec

router = APIRouter(tags=["Thông báo"])


@router.get("/thong-bao")
def cua_toi(pl: PhienLamViec = Csdl()) -> dict:
    kn = pl.ket_noi
    ds = [dict(r) for r in kn.execute(sa.text("""
        SELECT thong_bao_id, loai_thong_bao, tieu_de, noi_dung, lien_ket, da_doc, ngay_gui
          FROM core.thong_bao WHERE nguoi_dung_id = core.nguoi_dung_hien_tai()
         ORDER BY ngay_gui DESC LIMIT 30""")).mappings()]
    chua_doc = kn.execute(sa.text("SELECT count(*) FROM core.thong_bao "
                                  "WHERE nguoi_dung_id = core.nguoi_dung_hien_tai() AND NOT da_doc")).scalar_one()
    return {"chua_doc": chua_doc, "ds": ds}


@router.post("/thong-bao/{thong_bao_id}/da-doc")
def da_doc(thong_bao_id: uuid.UUID, pl: PhienLamViec = Csdl()) -> dict:
    so = pl.ket_noi.execute(sa.text("""
        UPDATE core.thong_bao SET da_doc = true, ngay_doc = coalesce(ngay_doc, now())
         WHERE thong_bao_id = :id AND nguoi_dung_id = core.nguoi_dung_hien_tai()"""), {"id": thong_bao_id}).rowcount
    if not so:
        raise LoiNghiepVu(404, "khong_tim_thay", "Không tìm thấy thông báo")
    return {"thong_bao_id": thong_bao_id, "da_doc": True}


@router.post("/thong-bao/da-doc-het")
def da_doc_het(pl: PhienLamViec = Csdl()) -> dict:
    so = pl.ket_noi.execute(sa.text("""
        UPDATE core.thong_bao SET da_doc = true, ngay_doc = now()
         WHERE nguoi_dung_id = core.nguoi_dung_hien_tai() AND NOT da_doc""")).rowcount
    return {"so_da_doc": so}
