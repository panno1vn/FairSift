"""Báo cáo tuyển dụng (kế hoạch cải tiến đợt 2, giai đoạn 3): phễu theo tin, hiệu quả theo kênh, AI so với người;
xuất CSV mở được bằng Excel, và một tệp Excel ``.xlsx`` hai trang tính (0017 — ô số là số thật, tỷ lệ là phần trăm).

Số liệu đọc từ ba view ``security_invoker`` (``11_view.sql``, mục 5b) — chuyên viên / trưởng bộ phận chỉ thấy tin
trong phạm vi mình, quản trị viên thấy hết. Không dòng nào mang tên ứng viên.
"""
from __future__ import annotations

import csv
import io
import uuid

import sqlalchemy as sa
from fastapi import APIRouter
from fastapi.responses import Response

from ..xlsx import TrangTinh, TyLe, ghi_xlsx
from .phu_thuoc import QUAN_TRI, TRUONG_BO_PHAN, TUYEN_DUNG, Csdl, PhienLamViec

router = APIRouter(tags=["Báo cáo"])
VAI_TRO = (TUYEN_DUNG, TRUONG_BO_PHAN, QUAN_TRI)

#: Đúng nhãn ENUM tuyen_dung.e_nguon_ung_tuyen, như TEN_NGUON của giao diện.
TEN_NGUON = {"trang_cong_ty": "Trang công ty", "topcv": "TopCV", "vietnamworks": "VietnamWorks",
             "linkedin": "LinkedIn", "facebook": "Facebook", "email": "Email", "gioi_thieu": "Giới thiệu",
             "khac": "Khác"}
TEN_TRANG_THAI_TIN = {"nhap": "Nháp", "cho_duyet": "Chờ duyệt", "bi_tu_choi": "Bị từ chối", "dang_dang": "Đang đăng",
                      "tam_dung": "Tạm dừng", "da_dong": "Đã đóng"}


def _pheu(pl: PhienLamViec, phong_ban_id: uuid.UUID | None) -> list[dict]:
    return [dict(r) for r in pl.ket_noi.execute(sa.text("""
        SELECT p.*, a.so_mo_hinh_da_cham, a.so_duoc_moi, a.cong_thuc_trung_lua_chon, a.mo_hinh_trung_lua_chon,
               a.hang_tb_duoc_moi_cong_thuc, a.hang_tb_duoc_moi_mo_hinh,
               a.hang_tb_trung_tuyen_cong_thuc, a.hang_tb_trung_tuyen_mo_hinh
          FROM tuyen_dung.v_pheu_tuyen_dung p
          LEFT JOIN tuyen_dung.v_ai_so_voi_nguoi a ON a.vi_tri_id = p.vi_tri_id
         WHERE p.trang_thai NOT IN ('nhap', 'cho_duyet', 'bi_tu_choi')
           AND (CAST(:pb AS uuid) IS NULL OR p.phong_ban_id = :pb)
         ORDER BY p.ngay_dang DESC NULLS LAST, p.ma_vi_tri"""), {"pb": phong_ban_id}).mappings()]


def _nguon(pl: PhienLamViec, vi_tri_id: uuid.UUID | None, phong_ban_id: uuid.UUID | None) -> list[dict]:
    return [dict(r) for r in pl.ket_noi.execute(sa.text("""
        SELECT nguon_ung_tuyen, sum(so_ho_so)::int AS so_ho_so, sum(so_nhap_ho)::int AS so_nhap_ho,
               sum(so_vao_phong_van)::int AS so_vao_phong_van, sum(so_trung_tuyen)::int AS so_trung_tuyen
          FROM tuyen_dung.v_bao_cao_nguon
         WHERE (CAST(:vt AS uuid) IS NULL OR vi_tri_id = :vt)
           AND (CAST(:pb AS uuid) IS NULL OR phong_ban_id = :pb)
         GROUP BY nguon_ung_tuyen
         ORDER BY sum(so_ho_so) DESC"""), {"vt": vi_tri_id, "pb": phong_ban_id}).mappings()]


def _csv(ten_tep: str, tieu_de: list[str], dong: list[list]) -> Response:
    """CSV UTF-8 có BOM, phân cách bằng dấu phẩy: Excel bản tiếng Việt mở thẳng không lỗi dấu."""
    b = io.StringIO()
    w = csv.writer(b)
    w.writerow(tieu_de)
    w.writerows([["" if x is None else x for x in d] for d in dong])
    return Response("﻿" + b.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{ten_tep}"'})


def _ty_le(tu, mau) -> str:
    return f"{100 * tu / mau:.0f}%" if mau else ""


@router.get("/bao-cao/pheu")
def pheu(phong_ban_id: uuid.UUID | None = None, pl: PhienLamViec = Csdl(*VAI_TRO)) -> list[dict]:
    """Mỗi tin đã đăng một dòng: phễu, số ngày tuyển trung bình, và AI so với người (K = số được mời phỏng vấn;
    bao nhiêu người được mời nằm trong K hạng đầu của công thức / mô hình)."""
    return _pheu(pl, phong_ban_id)


@router.get("/bao-cao/nguon")
def nguon(vi_tri_id: uuid.UUID | None = None, phong_ban_id: uuid.UUID | None = None,
          pl: PhienLamViec = Csdl(*VAI_TRO)) -> list[dict]:
    return _nguon(pl, vi_tri_id, phong_ban_id)


TIEU_DE_PHEU = ["Mã tin", "Tiêu đề", "Phòng ban", "Trạng thái tin", "Cần tuyển", "Ngày đăng", "Hồ sơ", "AI chấm xong",
                "Vào phỏng vấn", "Phỏng vấn xong", "Trúng tuyển", "Dự phòng", "Từ chối nhận việc", "Số ngày tuyển TB",
                "Tỷ lệ vào phỏng vấn", "Tỷ lệ trúng tuyển", "Công thức trùng lựa chọn (top K)",
                "Mô hình trùng lựa chọn (top K)", "Hạng TB người được mời — công thức",
                "Hạng TB người được mời — mô hình"]
TIEU_DE_NGUON = ["Kênh", "Hồ sơ", "Trong đó nhập hộ", "Vào phỏng vấn", "Trúng tuyển", "Tỷ lệ vào phỏng vấn",
                 "Tỷ lệ trúng tuyển"]


def _tl(tu, mau) -> TyLe | None:
    return TyLe(round(tu / mau, 4)) if mau else None


def _dong_pheu(r: dict, ty_le) -> list:
    return [r["ma_vi_tri"], r["tieu_de"], r["ten_phong_ban"], TEN_TRANG_THAI_TIN.get(r["trang_thai"]),
            r["so_luong_can_tuyen"], r["ngay_dang"].date() if r["ngay_dang"] else None,
            r["so_ho_so"], r["so_da_cham"], r["so_vao_phong_van"], r["so_da_phong_van"], r["so_trung_tuyen"],
            r["so_du_phong"], r["so_tu_choi_nhan_viec"], r["so_ngay_tuyen_tb"],
            ty_le(r["so_vao_phong_van"], r["so_ho_so"]), ty_le(r["so_trung_tuyen"], r["so_ho_so"]),
            f"{r['cong_thuc_trung_lua_chon']}/{r['so_duoc_moi']}" if r["so_duoc_moi"] else None,
            f"{r['mo_hinh_trung_lua_chon']}/{r['so_duoc_moi']}" if r["so_duoc_moi"] and r["so_mo_hinh_da_cham"] else None,
            r["hang_tb_duoc_moi_cong_thuc"], r["hang_tb_duoc_moi_mo_hinh"]]


def _dong_nguon(r: dict, ty_le) -> list:
    return [TEN_NGUON.get(r["nguon_ung_tuyen"], r["nguon_ung_tuyen"]), r["so_ho_so"], r["so_nhap_ho"],
            r["so_vao_phong_van"], r["so_trung_tuyen"], ty_le(r["so_vao_phong_van"], r["so_ho_so"]),
            ty_le(r["so_trung_tuyen"], r["so_ho_so"])]


@router.get("/bao-cao/pheu.csv")
def pheu_csv(phong_ban_id: uuid.UUID | None = None, pl: PhienLamViec = Csdl(*VAI_TRO)) -> Response:
    ds = _pheu(pl, phong_ban_id)
    return _csv("pheu-tuyen-dung.csv", TIEU_DE_PHEU,
                [[x.isoformat() if hasattr(x, "isoformat") else x for x in _dong_pheu(r, _ty_le)] for r in ds])


@router.get("/bao-cao/nguon.csv")
def nguon_csv(vi_tri_id: uuid.UUID | None = None, phong_ban_id: uuid.UUID | None = None,
              pl: PhienLamViec = Csdl(*VAI_TRO)) -> Response:
    ds = _nguon(pl, vi_tri_id, phong_ban_id)
    return _csv("hieu-qua-theo-kenh.csv", TIEU_DE_NGUON, [_dong_nguon(r, _ty_le) for r in ds])


@router.get("/bao-cao/bao-cao.xlsx")
def bao_cao_xlsx(phong_ban_id: uuid.UUID | None = None, pl: PhienLamViec = Csdl(*VAI_TRO)) -> Response:
    """Một tệp Excel hai trang tính: phễu theo tin, hiệu quả theo kênh — cùng số liệu và phạm vi như hai tệp CSV."""
    noi_dung = ghi_xlsx([
        TrangTinh("Phễu theo tin", TIEU_DE_PHEU, [_dong_pheu(r, _tl) for r in _pheu(pl, phong_ban_id)]),
        TrangTinh("Hiệu quả theo kênh", TIEU_DE_NGUON, [_dong_nguon(r, _tl) for r in _nguon(pl, None, phong_ban_id)]),
    ])
    return Response(noi_dung, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": 'attachment; filename="bao-cao-tuyen-dung.xlsx"'})
