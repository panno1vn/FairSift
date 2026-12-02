"""Sửa thông tin trích xuất (giai đoạn 5 của kế hoạch đợt 2; UC-04, UC-26).

Ứng viên sửa / chuyên viên bổ sung những gì bộ trích đọc sai → bản trích MỚI đứng tên người sửa, bản AI giữ nguyên,
đơn đã chấm quay về hàng đợi và worker chấm lại trên bản sửa. Phân quyền chi tiết: phép thử phân quyền 30.
"""
from __future__ import annotations

import sqlalchemy as sa

from .conftest import QUAN_TRI_URL, dang_ky, tep_docx
from .test_luong_nghiep_vu import _tao_tin_dang_dang
from .test_worker import CV_MANH, CV_YEU, _chay_het, tai_nguyen  # noqa: F401 — fixture dùng chung


def _ky_nang(client, h: dict, ten: str) -> str:
    return next(k["ky_nang_id"] for k in client.get("/danh-muc/ky-nang", params={"q": ten}, headers=h).json()
                if k["ten_chuan"] == ten)


def _dong(client, vt: str, h: dict, don_id: str) -> dict:
    return next(x for x in client.get(f"/vi-tri/{vt}/xep-hang", headers=h).json()["dong"] if x["don_id"] == don_id)


def test_ung_vien_sua_roi_chuyen_vien_bo_sung(client, tai_nguyen):
    vt, cv_h, truong = _tao_tin_dang_dang(client)
    uv, _ = dang_ky(client)
    cv_id = client.post("/ho-so-cv", headers=uv, files={"tep": ("yeu.docx", tep_docx(CV_YEU))}).json()["cv_id"]
    don_id = client.post("/don", json={"vi_tri_id": vt, "cv_id": cv_id}, headers=uv).json()["don_id"]
    _chay_het(tai_nguyen)
    truoc = _dong(client, vt, cv_h, don_id)
    assert not truoc["dat_tieu_chi_bat_buoc"] and truoc["nguon_thong_tin"] == "ai_trich_xuat"

    # Ứng viên thấy bản sửa được — không có điểm, độ tin cậy.
    cv = client.get(f"/ho-so-cv/{cv_id}", headers=uv).json()
    assert cv["sua_duoc"] and cv["trich_xuat"]["nguon_trich_xuat"] == "ai_trich_xuat"
    assert "Python" not in cv["trich_xuat"]["ky_nang"]
    nam_ai = cv["trich_xuat"]["so_nam_kinh_nghiem"]
    python = _ky_nang(client, uv, "Python")
    giu = [k["ky_nang_id"] for k in cv["trich_xuat"]["chinh_sua"]["ky_nang"]]

    # Kiểm dữ liệu trước khi tới database.
    sai = {"ky_nang": giu, "ngoai_ngu": [{"ma_ngon_ngu": "en", "ten_chung_chi": "IELTS"},
                                         {"ma_ngon_ngu": "en", "ten_chung_chi": "TOEIC"}]}
    assert client.put(f"/ho-so-cv/{cv_id}/trich-xuat", json=sai, headers=uv).status_code == 422
    assert client.put(f"/ho-so-cv/{cv_id}/trich-xuat", json={"so_nam_kinh_nghiem": 61}, headers=uv).status_code == 422
    r = client.put(f"/ho-so-cv/{cv_id}/trich-xuat", json={"bac_hoc": "khong_co"}, headers=uv)
    assert r.status_code == 422 and "Bậc học" in r.json()["loi"]["thong_diep"]
    # Người khác, trưởng bộ phận: không.
    khac, _ = dang_ky(client)
    assert client.put(f"/ho-so-cv/{cv_id}/trich-xuat", json={}, headers=khac).status_code == 403
    assert client.put(f"/ho-so-cv/{cv_id}/trich-xuat", json={}, headers=truong).status_code == 403

    r = client.put(f"/ho-so-cv/{cv_id}/trich-xuat", headers=uv, json={
        "so_nam_kinh_nghiem": 4, "bac_hoc": "dai_hoc", "ky_nang": [*giu, python],
        "ngoai_ngu": [{"ma_ngon_ngu": "en", "ten_chung_chi": "TOEIC", "diem": 750}], "ghi_chu": "CV ghi thiếu"})
    assert r.status_code == 200, r.text
    assert r.json()["so_don_cham_lai"] == 1 and r.json()["ban_moi"]["nguon_trich_xuat"] == "ung_vien_sua"
    cv = client.get(f"/ho-so-cv/{cv_id}", headers=uv).json()["trich_xuat"]
    assert "Python" in cv["ky_nang"] and cv["so_nam_kinh_nghiem"] == 4 and cv["bac_hoc"] == "Đại học"
    assert not any(k.startswith("diem") or k == "do_tin_cay" for k in cv)

    # Worker chấm lại trên bản sửa: giờ đạt tiêu chí bắt buộc (Python, 3 năm).
    _chay_het(tai_nguyen)
    sau = _dong(client, vt, cv_h, don_id)
    assert sau["nguon_thong_tin"] == "ung_vien_sua" and sau["dat_tieu_chi_bat_buoc"]
    assert sau["diem_tong"] > truoc["diem_tong"]

    # Chuyên viên thấy AI đọc gì, ứng viên sửa gì; rồi bổ sung — vẫn so với bản AI gốc.
    ct = client.get(f"/don/{don_id}", headers=cv_h).json()
    assert ct["sua_trich_duoc"] and ct["nguoi_sua"] == "Ứng viên"
    assert "Python" not in {k["ten_chuan"] for k in ct["ban_ai"]["ky_nang"]}
    them = {k["ten_chuan"]: k["nguon"] for k in ct["ban_trich"]["ky_nang"]}
    assert them["Python"] == "ung_vien_sua" and ct["ban_trich"]["ghi_chu_sua"] == "CV ghi thiếu"
    assert not client.get(f"/don/{don_id}", headers=truong).json()["sua_trich_duoc"]
    r = client.put(f"/ho-so-cv/{cv_id}/trich-xuat", headers=cv_h, json={
        "so_nam_kinh_nghiem": 3.5, "bac_hoc": "dai_hoc", "ky_nang": [*giu, python]})
    assert r.status_code == 200 and r.json()["ban_moi"]["nguon_trich_xuat"] == "chuyen_vien_bo_sung", r.text
    ct = client.get(f"/don/{don_id}", headers=cv_h).json()
    assert ct["nguoi_sua"] == "Trần Thị Tuyển" and ct["ban_trich"]["so_nam_kinh_nghiem"] == 3.5
    assert ct["ban_ai"]["so_nam_kinh_nghiem"] == nam_ai     # vẫn so với bản AI gốc, không phải bản ứng viên sửa
    with sa.create_engine(QUAN_TRI_URL).connect() as kn:
        # Ba bản: AI → ứng viên → chuyên viên; mỗi bản giữ nguyên.
        ds = kn.execute(sa.text("SELECT nguon_trich_xuat::text FROM ho_so.thong_tin_trich_xuat WHERE cv_id = :c "
                                "ORDER BY ngay_trich_xuat"), {"c": cv_id}).scalars().all()
        assert ds == ["ai_trich_xuat", "ung_vien_sua", "chuyen_vien_bo_sung"]

    # Đơn vào vòng phỏng vấn: ứng viên không sửa được nữa (database chặn, giao diện ẩn nút).
    _chay_het(tai_nguyen)
    assert client.post(f"/don/{don_id}/trang-thai", json={"trang_thai": "vao_vong_phong_van"},
                       headers=cv_h).status_code == 200
    assert not client.get(f"/ho-so-cv/{cv_id}", headers=uv).json()["sua_duoc"]
    r = client.put(f"/ho-so-cv/{cv_id}/trich-xuat", json={"so_nam_kinh_nghiem": 9}, headers=uv)
    assert r.status_code == 422 and "phỏng vấn" in r.json()["loi"]["thong_diep"]


def test_chuyen_vien_khai_cho_cv_he_thong_khong_doc_duoc(client, tai_nguyen):
    """CV ảnh / bản quét không đọc được: trước đây chỉ gỡ cờ được, giờ chuyên viên khai thông tin từ CV gốc và hồ sơ
    được chấm như mọi hồ sơ khác."""
    vt, cv_h, _ = _tao_tin_dang_dang(client)
    uv, _ = dang_ky(client)
    cv_id = client.post("/ho-so-cv", headers=uv, files={"tep": ("m.docx", tep_docx(CV_MANH))}).json()["cv_id"]
    don_id = client.post("/don", json={"vi_tri_id": vt, "cv_id": cv_id}, headers=uv).json()["don_id"]
    with sa.create_engine(QUAN_TRI_URL).begin() as kn:     # giả như OCR hỏng cả ba lần
        kn.execute(sa.text("UPDATE ho_so.ho_so_cv SET trang_thai_boc_tach = 'that_bai', so_lan_thu = 3, "
                           "loi_gan_nhat = 'Không nhận dạng được chữ' WHERE cv_id = :c"), {"c": cv_id})
    _chay_het(tai_nguyen)
    assert _dong(client, vt, cv_h, don_id)["trang_thai_don"] == "can_kiem_tra_tay"
    ct = client.get(f"/don/{don_id}", headers=cv_h).json()
    assert ct["ban_trich"] is None and ct["sua_trich_duoc"]

    r = client.put(f"/ho-so-cv/{cv_id}/trich-xuat", headers=cv_h, json={
        "so_nam_kinh_nghiem": 6, "bac_hoc": "dai_hoc",
        "ky_nang": [_ky_nang(client, cv_h, "Python"), _ky_nang(client, cv_h, "Django")],
        "ngoai_ngu": [{"ma_ngon_ngu": "en", "ten_chung_chi": "TOEIC", "diem": 800}]})
    assert r.status_code == 200 and r.json()["so_don_cham_lai"] == 1, r.text
    _chay_het(tai_nguyen)
    d = _dong(client, vt, cv_h, don_id)
    assert d["trang_thai_don"] == "da_cham_diem" and d["dat_tieu_chi_bat_buoc"]
    assert d["nguon_thong_tin"] == "chuyen_vien_bo_sung" and not d["can_kiem_tra_tay"]
    ct = client.get(f"/don/{don_id}", headers=cv_h).json()
    assert ct["ban_ai"] is None and ct["ban_trich"]["so_nam_kinh_nghiem"] == 6
    # Ứng viên thấy thông tin chuyên viên khai (không thấy điểm).
    cv = client.get(f"/ho-so-cv/{cv_id}", headers=uv).json()["trich_xuat"]
    assert cv["nguon_trich_xuat"] == "chuyen_vien_bo_sung" and {"Python", "Django"} <= set(cv["ky_nang"])


def test_bo_trich_doc_lai_thi_ban_ai_moi_thang(client, tai_nguyen):
    """Chuyên viên bấm "đọc lại" CV (trang_thai_boc_tach → cho_xu_ly): bản AI mới thành bản mới nhất — sửa tay không
    chặn việc đọc lại, và không có hai bản "mới nhất"."""
    uv, _ = dang_ky(client)
    cv_id = client.post("/ho-so-cv", headers=uv, files={"tep": ("m.docx", tep_docx(CV_MANH))}).json()["cv_id"]
    _chay_het(tai_nguyen)
    assert client.put(f"/ho-so-cv/{cv_id}/trich-xuat", json={"so_nam_kinh_nghiem": 1}, headers=uv).status_code == 200
    with sa.create_engine(QUAN_TRI_URL).begin() as kn:
        kn.execute(sa.text("UPDATE ho_so.ho_so_cv SET trang_thai_boc_tach = 'cho_xu_ly', so_lan_thu = 0 "
                           "WHERE cv_id = :c"), {"c": cv_id})
    assert client.put(f"/ho-so-cv/{cv_id}/trich-xuat", json={}, headers=uv).status_code == 422   # đang đọc
    _chay_het(tai_nguyen)
    with sa.create_engine(QUAN_TRI_URL).connect() as kn:
        moi = kn.execute(sa.text("SELECT nguon_trich_xuat::text FROM ho_so.thong_tin_trich_xuat "
                                 "WHERE cv_id = :c AND la_ban_moi_nhat"), {"c": cv_id}).scalars().all()
    assert moi == ["ai_trich_xuat"]
