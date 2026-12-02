"""Worker AI: một CV đi hết luồng nộp → bóc tách → chấm hai nguồn → bảng xếp hạng.

Cần trọng số e5 trong bộ đệm HuggingFace của máy (đã có từ bộ thử). Gói mô hình ``cham-diem-v3`` phải
được đăng ký đang dùng trên database thử — fixture tự làm.
"""
from __future__ import annotations

import io
import logging
import os

import pytest
import sqlalchemy as sa

from .conftest import QUAN_TRI_URL, dang_ky, dang_nhap, tep_docx
from .test_luong_nghiep_vu import _tao_tin_dang_dang


@pytest.fixture(scope="module")
def tai_nguyen():
    from sang_loc.cau_hinh import cau_hinh
    from sang_loc.quan_ly import dang_ky_mo_hinh
    from sang_loc.worker.tai_nguyen import TaiNguyen
    dang_ky_mo_hinh(QUAN_TRI_URL, cau_hinh().thu_muc_mo_hinh, dung_ngay=True)
    tn = TaiNguyen(cau_hinh())
    assert tn.goi is not None and tn.goi.ma_phien_ban == "cham-diem-v3"
    return tn


def _chay_het(tn):
    from sang_loc.worker.__main__ import mot_vong
    for _ in range(5):
        if mot_vong(tn) == 0:
            return
    raise AssertionError("worker không hết việc sau 5 vòng")


CV_MANH = ("Nguyễn Văn Thử\nEmail: thu.nghiem@gmail.com | 0912345678\nMỤC TIÊU NGHỀ NGHIỆP\nLập trình viên Backend\n"
           "KINH NGHIỆM LÀM VIỆC\nCông ty ABC (01/2020 - nay): phát triển API bằng Python, Django, PostgreSQL\n"
           "HỌC VẤN\nĐại học Bách khoa — Cử nhân Công nghệ thông tin\nKỸ NĂNG\nPython, Django, PostgreSQL, Docker, Git\n"
           "CHỨNG CHỈ\nTOEIC 800")
CV_YEU = ("Trần Thị Yếu\nMỤC TIÊU\nNhân viên văn phòng\nKINH NGHIỆM\nCông ty XYZ (2024 - nay): nhập liệu\n"
          "HỌC VẤN\nCao đẳng Kinh tế\nKỸ NĂNG\nGiao tiếp")


def test_cv_di_het_luong_ra_hai_dong_diem(client, tai_nguyen, caplog):
    vt, cv_h, _ = _tao_tin_dang_dang(client)
    don = {}
    for ten, noi_dung in (("manh", CV_MANH), ("yeu", CV_YEU)):
        uv, _ = dang_ky(client)
        cv_id = client.post("/ho-so-cv", headers=uv, files={"tep": (f"{ten}.docx", tep_docx(noi_dung))}).json()["cv_id"]
        don[ten] = client.post("/don", json={"vi_tri_id": vt, "cv_id": cv_id}, headers=uv).json()["don_id"]
    with caplog.at_level(logging.WARNING, logger="sang_loc"):
        _chay_het(tai_nguyen)
    assert not [r for r in caplog.records if "lệch" in r.getMessage()], "đặc trưng SQL và Python lệch nhau"

    bxh = client.get(f"/vi-tri/{vt}/xep-hang", headers=cv_h).json()["dong"]
    assert [x["don_id"] for x in bxh] == [don["manh"], don["yeu"]]
    manh, yeu = bxh
    assert manh["trang_thai_don"] == "da_cham_diem" and manh["thu_hang"] == 1 and manh["thu_hang_mo_hinh"] == 1
    assert manh["dat_tieu_chi_bat_buoc"] and not yeu["dat_tieu_chi_bat_buoc"]
    assert any("Thiếu kỹ năng bắt buộc: Python" in x for x in yeu["ly_do_khong_dat"])
    assert manh["diem_tong"] > yeu["diem_tong"] and manh["diem_mo_hinh"] is not None
    # Hồ sơ không đạt vẫn nằm trong danh sách và vẫn có điểm (AI không tự loại).
    assert yeu["diem_tong"] is not None and yeu["trang_thai_don"] in ("da_cham_diem", "can_kiem_tra_tay")
    # Bộ lọc của giao diện (Hình 8): điểm tối thiểu, tìm tên không dấu.
    loc = client.get(f"/vi-tri/{vt}/xep-hang", params={"diem_tu": yeu["diem_tong"] + 0.01},
                     headers=cv_h).json()
    assert loc["tong"] == 1 and loc["dong"][0]["don_id"] == don["manh"]
    assert client.get(f"/vi-tri/{vt}/xep-hang", params={"q": "UNG VIEN THU"}, headers=cv_h).json()["tong"] == 2
    assert client.get(f"/vi-tri/{vt}/xep-hang", params={"chi_kiem_tra_tay": True}, headers=cv_h
                      ).json()["tong"] == sum(bool(x["can_kiem_tra_tay"]) for x in bxh)

    ct = client.get(f"/don/{don['manh']}", headers=cv_h).json()
    assert ct["chuyen_duoc"] == ["khong_trung_tuyen", "vao_vong_phong_van"] and ct["cv_id"]
    nguon = {k["nguon_cham"] for k in ct["ket_qua"]}
    assert nguon == {"cong_thuc", "mo_hinh"}
    assert {k["ten_chuan"] for k in ct["ky_nang"]} >= {"Python", "Django", "PostgreSQL"}
    assert ct["trich_xuat"]["do_tin_cay"] >= 0.75
    assert "Thử" not in (ct["trich_xuat"]["tom_tat"] or "") and "@" not in (ct["trich_xuat"]["tom_tat"] or "")
    kn_ct = [k for k in ct["chi_tiet_ky_nang"] if k["nguon_cham"] == "cong_thuc"]
    assert {k["ky_nang"]: k["cach_khop"] for k in kn_ct} == {"Python": "ten_chuan", "Django": "ten_chuan"}

    with sa.create_engine(QUAN_TRI_URL).connect() as kn:
        h = kn.execute(sa.text("SELECT so_nam_kinh_nghiem, bac_hoc_cao_nhat, diem_ngoai_ngu FROM ho_so.v_ho_so_khuyet_danh h "
                               "JOIN tuyen_dung.don_ung_tuyen d ON d.cv_id = h.cv_id WHERE d.don_id = :d"),
                       {"d": don["manh"]}).one()
        assert h.bac_hoc_cao_nhat == 4 and float(h.diem_ngoai_ngu) == 80 and float(h.so_nam_kinh_nghiem) >= 6
        # Đúng hai dòng "mới nhất" mỗi đơn — một cho mỗi nguồn (CLAUDE.md).
        n = kn.execute(sa.text("SELECT count(*) FROM tuyen_dung.ket_qua_cham_diem WHERE don_id = :d AND la_ban_moi_nhat"),
                       {"d": don["manh"]}).scalar()
        assert n == 2
    # Bảng xếp hạng kèm tên kỹ năng khớp / còn thiếu; thống kê đơn theo trạng thái.
    assert manh["ky_nang_khop"] == ["Django", "Python"] and yeu["ky_nang_thieu_bat_buoc"] == ["Python"]
    tk = client.get(f"/vi-tri/{vt}/thong-ke", headers=cv_h).json()
    assert tk["tong"] == 2 and sum(tk["theo_trang_thai"].values()) == 2
    return vt, don, cv_h


def test_ung_vien_xem_thong_tin_he_thong_doc_tu_cv(client, tai_nguyen):
    """Bước 2 của Hình 16: ứng viên thấy kỹ năng, số năm, bậc học hệ thống đọc được — không có điểm."""
    uv, _ = dang_ky(client)
    cv_id = client.post("/ho-so-cv", headers=uv, files={"tep": ("m.docx", tep_docx(CV_MANH))}).json()["cv_id"]
    assert client.get(f"/ho-so-cv/{cv_id}", headers=uv).json()["trich_xuat"] is None    # chưa bóc tách
    _chay_het(tai_nguyen)
    r = client.get(f"/ho-so-cv/{cv_id}", headers=uv).json()
    assert r["trang_thai_boc_tach"] == "thanh_cong" and r["trich_xuat"]["bac_hoc"] == "Đại học"
    assert {"Python", "Django", "PostgreSQL"} <= set(r["trich_xuat"]["ky_nang"])
    assert r["trich_xuat"]["so_nam_kinh_nghiem"] >= 6 and r["trich_xuat"]["ngoai_ngu"][0]["ten_chung_chi"] == "TOEIC"
    assert not any(k.startswith("diem") or "do_tin_cay" == k for k in r["trich_xuat"])
    # Có dòng kinh_nghiem / hoc_van (người bổ sung, dữ liệu mẫu) thì các dòng đó thắng con số bộ trích đọc —
    # đúng thứ tự của v_ho_so_khuyet_danh, tức đúng thứ bước chấm dùng.
    with sa.create_engine(QUAN_TRI_URL).begin() as kn:
        tx = kn.execute(sa.text("SELECT trich_xuat_id FROM ho_so.thong_tin_trich_xuat WHERE cv_id = :c AND la_ban_moi_nhat"),
                        {"c": cv_id}).scalar_one()
        kn.execute(sa.text("INSERT INTO ho_so.kinh_nghiem (trich_xuat_id, cong_ty, chuc_danh, tu_thang, den_thang) "
                           "VALUES (:tx, 'A', 'Dev', '2020-01-01', '2022-07-01')"), {"tx": tx})
        kn.execute(sa.text("INSERT INTO ho_so.hoc_van (trich_xuat_id, truong, bac_id) SELECT :tx, 'B', bac_id "
                           "FROM danh_muc.bac_hoc_van WHERE ma_bac = 'thac_si'"), {"tx": tx})
        h = kn.execute(sa.text("SELECT so_nam_kinh_nghiem FROM ho_so.v_ho_so_khuyet_danh WHERE trich_xuat_id = :tx"),
                       {"tx": tx}).scalar_one()
    r = client.get(f"/ho-so-cv/{cv_id}", headers=uv).json()["trich_xuat"]
    assert r["so_nam_kinh_nghiem"] == float(h) == 2.5 and r["bac_hoc"] == "Thạc sĩ"
    khac, _ = dang_ky(client)
    assert client.get(f"/ho-so-cv/{cv_id}", headers=khac).status_code == 404


def test_doi_tieu_chi_thi_cham_lai(client, tai_nguyen):
    vt, don, cv_h = test_cv_di_het_luong_ra_hai_dong_diem.__wrapped__(client, tai_nguyen) \
        if hasattr(test_cv_di_het_luong_ra_hai_dong_diem, "__wrapped__") else (None, None, None)
    if vt is None:
        vt, cv_h, _ = _tao_tin_dang_dang(client)
        uv, _ = dang_ky(client)
        cv_id = client.post("/ho-so-cv", headers=uv, files={"tep": ("m.docx", tep_docx(CV_MANH))}).json()["cv_id"]
        don = {"manh": client.post("/don", json={"vi_tri_id": vt, "cv_id": cv_id}, headers=uv).json()["don_id"]}
        _chay_het(tai_nguyen)
    tc = client.get(f"/vi-tri/{vt}", headers=cv_h).json()["tieu_chi"]
    moi = [{k: t[k] for k in ("loai_tieu_chi", "ky_nang_id", "ngon_ngu_id", "bac_id", "muc_yeu_cau", "bat_buoc",
                             "trong_so")} for t in tc]
    for t in moi:
        if t["loai_tieu_chi"] == "kinh_nghiem":
            t["muc_yeu_cau"] = "10"
    r = client.put(f"/vi-tri/{vt}/tieu-chi", json=moi, headers=cv_h)
    assert r.status_code == 200, r.text
    assert client.get(f"/don/{don['manh']}", headers=cv_h).json()["don"]["trang_thai_don"] == "dang_sang_loc"
    _chay_het(tai_nguyen)
    ct = client.get(f"/don/{don['manh']}", headers=cv_h).json()
    assert ct["don"]["trang_thai_don"] == "da_cham_diem"
    assert any("Yêu cầu 10 năm" in x for x in ct["don"]["ly_do_khong_dat"])
    with sa.create_engine(QUAN_TRI_URL).connect() as kn:
        ds = kn.execute(sa.text("SELECT nguon_cham, phien_ban_cham, la_ban_moi_nhat FROM tuyen_dung.ket_qua_cham_diem "
                                "WHERE don_id = :d ORDER BY nguon_cham, phien_ban_cham"), {"d": don["manh"]}).all()
    assert [tuple(x) for x in ds] == [("cong_thuc", 1, False), ("cong_thuc", 2, True),
                                      ("mo_hinh", 1, False), ("mo_hinh", 2, True)]


def test_cv_anh_khong_doc_duoc_thi_vao_hang_cho_kiem_tra_tay(client, tai_nguyen, monkeypatch):
    from PIL import Image
    monkeypatch.setattr(tai_nguyen.ch, "lenh_tesseract", "/khong/co/tesseract")
    vt, cv_h, _ = _tao_tin_dang_dang(client)
    uv, _ = dang_ky(client)
    b = io.BytesIO()
    Image.new("RGB", (60, 60), "white").save(b, format="PNG")
    cv_id = client.post("/ho-so-cv", headers=uv, files={"tep": ("anh.png", b.getvalue())}).json()["cv_id"]
    don_id = client.post("/don", json={"vi_tri_id": vt, "cv_id": cv_id}, headers=uv).json()["don_id"]
    _chay_het(tai_nguyen)
    assert client.get("/ho-so-cv", headers=uv).json()[0]["trang_thai_boc_tach"] == "that_bai"
    assert client.get(f"/don/{don_id}", headers=cv_h).json()["don"]["trang_thai_don"] == "can_kiem_tra_tay"
    assert any(x["don_id"] == don_id for x in client.get("/kiem-tra-tay", headers=cv_h).json())
