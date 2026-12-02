"""Trang tuyển dụng công khai và nguồn ứng tuyển (kế hoạch cải tiến đợt 2, giai đoạn 1a).

Người bấm link trên TopCV / LinkedIn chưa có tài khoản: xem được tin đang đăng, không cần token, không thấy
gì ngoài các cột in trên tin. Ứng tuyển vẫn phải đăng nhập; đơn ghi lại kênh từ tham số ``?nguon=``.
"""
import typing

import sqlalchemy as sa

from sang_loc.api.don import NguonUngTuyen

from .conftest import dang_ky
from .test_luong_nghiep_vu import _phong_ban, _tao_tin_dang_dang


def test_khach_xem_tin_dang_dang_khong_can_dang_nhap(client):
    vt, cv, _ = _tao_tin_dang_dang(client)
    ma = client.get(f"/vi-tri/{vt}", headers=cv).json()["ma_vi_tri"]
    nhap = client.post("/vi-tri", headers=cv, json={
        "tieu_de": "Tin còn nháp", "phong_ban_id": _phong_ban(client, cv, "CNTT"), "mo_ta_cong_viec": "chưa gửi duyệt"})
    ma_nhap = nhap.json()["ma_vi_tri"]

    ds = client.get("/cong-khai/viec-lam")                      # không có header Authorization
    assert ds.status_code == 200
    ma_hien = {x["ma_vi_tri"] for x in ds.json()}
    assert ma in ma_hien and ma_nhap not in ma_hien
    assert client.get("/cong-khai/viec-lam", params={"q": "LAP TRINH VIEN PYTHON"}).json()[0]["ma_vi_tri"]

    ct = client.get(f"/cong-khai/viec-lam/{ma}").json()
    assert ct["tieu_de"] == "Lập trình viên Python" and ct["ten_phong_ban"]
    assert ct["tieu_chi"] and all("trong_so" not in t for t in ct["tieu_chi"])
    assert not {"trang_thai", "nguoi_tao_id", "nguoi_duyet_id", "phong_ban_id"} & set(ct)
    # Tin nháp: như không tồn tại — người ngoài không dò được.
    assert client.get(f"/cong-khai/viec-lam/{ma_nhap}").status_code == 404


def test_don_ghi_nguon_tu_link(client, cv_mau):
    vt, cv, _ = _tao_tin_dang_dang(client)
    uv, _ = dang_ky(client)
    cv_id = client.post("/ho-so-cv", headers=uv, files={"tep": ("cv.docx", cv_mau)}).json()["cv_id"]
    assert client.post("/don", json={"vi_tri_id": vt, "cv_id": cv_id, "nguon": "abc"}, headers=uv).status_code == 422
    d = client.post("/don", json={"vi_tri_id": vt, "cv_id": cv_id, "nguon": "topcv"}, headers=uv)
    assert d.status_code == 201 and d.json()["nguon_ung_tuyen"] == "topcv", d.text
    dong = client.get(f"/vi-tri/{vt}/xep-hang", headers=cv).json()["dong"]
    assert dong[0]["nguon_ung_tuyen"] == "topcv"
    assert client.get(f"/don/{d.json()['don_id']}", headers=cv).json()["don"]["nguon_ung_tuyen"] == "topcv"


def test_nhan_nguon_cua_api_khop_enum_database(quan_tri):
    with quan_tri.connect() as kn:
        nhan = kn.execute(sa.text("SELECT unnest(enum_range(NULL::tuyen_dung.e_nguon_ung_tuyen))::text")).scalars().all()
    assert list(typing.get_args(NguonUngTuyen)) == nhan


def test_mac_dinh_la_trang_cong_ty(client, cv_mau):
    vt, cv, _ = _tao_tin_dang_dang(client)
    uv, _ = dang_ky(client)
    cv_id = client.post("/ho-so-cv", headers=uv, files={"tep": ("cv.docx", cv_mau)}).json()["cv_id"]
    d = client.post("/don", json={"vi_tri_id": vt, "cv_id": cv_id}, headers=uv)
    assert d.json()["nguon_ung_tuyen"] == "trang_cong_ty"
