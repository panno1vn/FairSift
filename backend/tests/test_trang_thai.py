"""Máy trạng thái của đơn: bảng trong ``sang_loc/trang_thai.py`` và trigger
``tuyen_dung.kiem_tra_trang_thai_don()`` phải cho phép ĐÚNG cùng một tập mũi tên (Hình 10).

Thử mọi cặp (từ, đến) với cả bốn role có quyền sửa trạng thái — sửa một bên mà quên bên kia là đỏ.
"""
from __future__ import annotations

import itertools

import pytest
import sqlalchemy as sa

from sang_loc.csdl import giao_dich
from sang_loc.trang_thai import duoc_chuyen_don

from .conftest import QUAN_TRI_URL, dang_ky, tep_docx
from .test_luong_nghiep_vu import _tao_tin_dang_dang

TRANG_THAI = ("moi_nop", "dang_sang_loc", "da_cham_diem", "can_kiem_tra_tay", "vao_vong_phong_van", "da_phong_van",
              "trung_tuyen", "khong_trung_tuyen", "ung_vien_tu_choi", "khong_phan_hoi", "rut_ho_so")


def test_bang_python_trung_trigger_database(client):
    vt, _, _ = _tao_tin_dang_dang(client)
    uv, email = dang_ky(client)
    cv_id = client.post("/ho-so-cv", headers=uv, files={"tep": ("cv.docx", tep_docx("CV thử"))}).json()["cv_id"]
    don_id = client.post("/don", json={"vi_tri_id": vt, "cv_id": cv_id}, headers=uv).json()["don_id"]
    qt = sa.create_engine(QUAN_TRI_URL)
    with qt.connect() as kn:
        id_ = dict(kn.execute(sa.text("SELECT email, nguoi_dung_id FROM core.nguoi_dung WHERE email IN "
                                      "(:a, 'cvtuyendung@congty.vn', 'truongbp.cntt@congty.vn')"), {"a": email}).all())
    nguoi = {"dis_ung_vien": id_[email], "dis_tuyen_dung": id_["cvtuyendung@congty.vn"],
             "dis_truong_bo_phan": id_["truongbp.cntt@congty.vn"], "dis_dich_vu_ai": None}
    with qt.begin() as kn:
        # Trúng tuyển (0012) và không trúng tuyển sau phỏng vấn (0019) cần quyết định tuyển dụng cùng kết quả — có sẵn một
        # quyết định, đặt kết quả theo trạng thái đích ở mỗi lượt, để phép thử chỉ còn đo mũi tên.
        kn.execute(sa.text("""INSERT INTO tuyen_dung.quyet_dinh_tuyen_dung (don_id, nguoi_quyet_dinh_id, ket_qua, ly_do,
                                  muc_luong_de_xuat) VALUES (:d, :n, 'trung_tuyen', 'Quyết định cho phép thử', 1)"""),
                   {"d": don_id, "n": nguoi["dis_truong_bo_phan"]})
    lech = []
    for role, (tu, den) in itertools.product(nguoi, itertools.permutations(TRANG_THAI, 2)):
        with qt.begin() as kn:     # superuser: đặt trạng thái xuất phát, không qua máy trạng thái
            kn.execute(sa.text("UPDATE tuyen_dung.don_ung_tuyen SET trang_thai = CAST(:t AS tuyen_dung.e_trang_thai_don) "
                               "WHERE don_id = :d"), {"t": tu, "d": don_id})
            if den in ("trung_tuyen", "khong_trung_tuyen"):
                kn.execute(sa.text("UPDATE tuyen_dung.quyet_dinh_tuyen_dung SET ket_qua = "
                                   "CAST(:k AS tuyen_dung.e_ket_qua_tuyen_dung) WHERE don_id = :d"), {"k": den, "d": don_id})
        try:
            with giao_dich(role, nguoi[role]) as kn:
                so = kn.execute(sa.text("UPDATE tuyen_dung.don_ung_tuyen SET trang_thai = "
                                        "CAST(:t AS tuyen_dung.e_trang_thai_don) WHERE don_id = :d"),
                                {"t": den, "d": don_id}).rowcount
            db_cho = so == 1
        except sa.exc.IntegrityError as e:
            assert getattr(e.orig, "sqlstate", None) == "23514", e
            db_cho = False
        if db_cho != duoc_chuyen_don(role, tu, den):
            lech.append((role, tu, den, db_cho))
    assert not lech, f"{len(lech)} mũi tên lệch giữa Python và database: {lech[:6]}"


def test_mo_bang_xep_hang_ghi_ban_chup(client):
    from .conftest import dang_nhap
    vt, cv, _ = _tao_tin_dang_dang(client)
    for _ in range(2):
        uv, _ = dang_ky(client)
        cv_id = client.post("/ho-so-cv", headers=uv, files={"tep": ("cv.docx", tep_docx("CV thử"))}).json()["cv_id"]
        client.post("/don", json={"vi_tri_id": vt, "cv_id": cv_id}, headers=uv)
    r = client.get(f"/vi-tri/{vt}/xep-hang", params={"sap_xep": "ngay_nop"}, headers=cv).json()
    with sa.create_engine(QUAN_TRI_URL).connect() as kn:
        lx = kn.execute(sa.text("SELECT cot_sap_xep, so_dong, role_database FROM audit.lan_xem_xep_hang "
                                "WHERE lan_xem_id = :id"), {"id": r["lan_xem_id"]}).one()
        dong = kn.execute(sa.text("SELECT don_id::text FROM audit.dong_xem_xep_hang WHERE lan_xem_id = :id "
                                  "ORDER BY thu_tu_hien_thi"), {"id": r["lan_xem_id"]}).scalars().all()
    assert tuple(lx) == ("ngay_nop", 2, "dis_tuyen_dung")
    assert dong == [x["don_id"] for x in r["dong"]]
