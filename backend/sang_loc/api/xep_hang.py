"""Bảng xếp hạng ứng viên của một vị trí — màn hình chính của chuyên viên (Hình 8).

Cột chính là **công thức trọng số**; cột "Gợi ý của mô hình" đứng cạnh (mục 6.5, 6.12.8:
mô hình chưa qua cổng thăng cấp). Đổi cột sắp xếp không đổi cột chính.
"""
from __future__ import annotations

import json
import uuid
from typing import Literal

import sqlalchemy as sa
from fastapi import APIRouter, Query

from .loi import LoiNghiepVu
from .phu_thuoc import NOI_BO, Csdl, PhienLamViec

router = APIRouter(tags=["Bảng xếp hạng"])

_SAP_XEP = {
    "cong_thuc": "dat_tieu_chi_bat_buoc DESC NULLS LAST, thu_hang NULLS LAST, ngay_nop",
    "mo_hinh": "thu_hang_mo_hinh NULLS LAST, thu_hang NULLS LAST, ngay_nop",
    "ngay_nop": "ngay_nop",
}


@router.get("/vi-tri/{vi_tri_id}/xep-hang")
def bang_xep_hang(vi_tri_id: uuid.UUID, pl: PhienLamViec = Csdl(*NOI_BO),
                  sap_xep: Literal["cong_thuc", "mo_hinh", "ngay_nop"] = "cong_thuc",
                  trang_thai: str | None = None,
                  diem_tu: float | None = Query(None, ge=0, le=100),
                  q: str | None = Query(None, max_length=100),
                  chi_kiem_tra_tay: bool = False,
                  gioi_han: int = Query(100, ge=1, le=1000), bo_qua: int = Query(0, ge=0)) -> dict:
    """Lọc theo điểm công thức tối thiểu chỉ thu hẹp danh sách đang xem — không phải ngưỡng loại: hồ sơ
    chưa có điểm (đang chấm, cần kiểm tra tay) vẫn hiện, để không bị bỏ sót do đọc CV lỗi (Hình 8)."""
    kn = pl.ket_noi
    if not kn.execute(sa.text("SELECT EXISTS (SELECT 1 FROM tuyen_dung.vi_tri_tuyen_dung WHERE vi_tri_id = :id)"),
                      {"id": vi_tri_id}).scalar():
        raise LoiNghiepVu(404, "khong_tim_thay", "Không tìm thấy tin tuyển dụng")
    dk, ts = "vi_tri_id = :id", {"id": vi_tri_id, "gh": gioi_han, "bq": bo_qua}
    if trang_thai:
        dk += " AND trang_thai_don::text = :tt"
        ts["tt"] = trang_thai
    if diem_tu is not None:
        dk += " AND (diem_tong IS NULL OR diem_tong >= :diem_tu)"
        ts["diem_tu"] = diem_tu
    if q:
        dk += " AND (core.bo_dau(ung_vien) ILIKE '%' || core.bo_dau(:q) || '%' OR email ILIKE '%' || :q || '%')"
        ts["q"] = q.strip()
    if chi_kiem_tra_tay:
        dk += " AND can_kiem_tra_tay"
    # count(*) OVER () thay cho một câu đếm riêng: mỗi lần đọc view là một lần đánh giá RLS trên mọi
    # dòng, đếm riêng là trả giá đó hai lần.
    dong = [dict(r) for r in kn.execute(sa.text(f"""
        SELECT don_id, ung_vien_id, ung_vien, email, trang_thai_don, thu_hang, diem_tong, diem_ky_nang,
               diem_kinh_nghiem, diem_hoc_van, diem_ngoai_ngu, dat_tieu_chi_bat_buoc, ly_do_khong_dat,
               can_kiem_tra_tay, nhan_hien_thi, so_ky_nang_khop, so_ky_nang_thieu, giai_thich,
               thu_hang_mo_hinh, diem_mo_hinh, phien_ban_mo_hinh, ngay_cham, ngay_nop, nguon_ung_tuyen, nhap_ho,
               nguon_thong_tin::text AS nguon_thong_tin,
               count(*) OVER () AS tong_so
          FROM tuyen_dung.v_bang_xep_hang WHERE {dk}
         ORDER BY {_SAP_XEP[sap_xep]} LIMIT :gh OFFSET :bq"""), ts).mappings()]
    if dong:
        tong = dong[0]["tong_so"]
        for x in dong:
            del x["tong_so"]
        # Tên kỹ năng khớp / còn thiếu của trang đang xem (Hình 8: phần giải thích rút gọn ngay trong bảng).
        # Lấy từ dòng công thức — JOIN theo la_ban_moi_nhat phải kèm nguon_cham (CLAUDE.md).
        ten_kn = {r["don_id"]: r for r in kn.execute(sa.text("""
            SELECT don_id,
                   array_agg(ky_nang ORDER BY ky_nang) FILTER (WHERE cach_khop <> 'khong_khop') AS khop,
                   array_agg(ky_nang ORDER BY ky_nang) FILTER (WHERE cach_khop = 'khong_khop' AND bat_buoc) AS thieu_bb,
                   array_agg(ky_nang ORDER BY ky_nang) FILTER (WHERE cach_khop = 'khong_khop' AND NOT bat_buoc) AS thieu_ut
              FROM tuyen_dung.v_giai_thich_diem
             WHERE don_id = ANY(:ids) AND nguon_cham = 'cong_thuc' AND ky_nang IS NOT NULL
             GROUP BY don_id"""), {"ids": [x["don_id"] for x in dong]}).mappings()}
        for x in dong:
            r = ten_kn.get(x["don_id"], {})
            x["ky_nang_khop"] = r.get("khop") or []
            x["ky_nang_thieu_bat_buoc"] = r.get("thieu_bb") or []
            x["ky_nang_thieu_uu_tien"] = r.get("thieu_ut") or []
    elif bo_qua:
        tong = kn.execute(sa.text(f"SELECT count(*) FROM tuyen_dung.v_bang_xep_hang WHERE {dk}"), ts).scalar_one()
    else:
        tong = 0
    # Bản chụp hiển thị (audit.lan_xem_xep_hang): quyết định sau này của chuyên viên mới tách được khỏi
    # thiên lệch theo vị trí trên màn hình. Ghi trong cùng giao dịch — không ghi được thì không trả bảng.
    mo_hinh = kn.execute(sa.text("SELECT ma_phien_ban FROM danh_muc.phien_ban_mo_hinh "
                                 "WHERE loai_mo_hinh = 'cham_diem' AND dang_su_dung")).scalar()
    lan_xem = kn.execute(sa.text(
        "SELECT audit.ghi_lan_xem_xep_hang(:vt, :cot, :loc, :bq, :mh, CAST(:dong AS jsonb))"),
        {"vt": vi_tri_id, "cot": sap_xep, "loc": trang_thai, "bq": bo_qua, "mh": mo_hinh,
         "dong": json.dumps([{k: (str(x[k]) if k == "don_id" else x[k])
                              for k in ("don_id", "thu_hang", "thu_hang_mo_hinh", "diem_tong", "diem_mo_hinh")}
                             for x in dong])}).scalar_one()
    return {"vi_tri_id": vi_tri_id, "tong": tong, "sap_xep": sap_xep, "cot_chinh": "cong_thuc",
            "lan_xem_id": lan_xem, "dong": dong}
