"""Một vòng nghiệp vụ qua API, kiểm cả những chỗ phải bị chặn."""
from __future__ import annotations

import uuid

import sqlalchemy as sa
from fastapi import APIRouter

from sang_loc.api.phu_thuoc import Csdl, PhienLamViec, TUYEN_DUNG

from .conftest import dang_ky, dang_nhap, tep_docx


def _ky_nang(client, h, ten: str) -> str:
    ds = client.get("/danh-muc/ky-nang", params={"q": ten}, headers=h).json()
    return next(k["ky_nang_id"] for k in ds if k["ten_chuan"].lower() == ten.lower())


def _phong_ban(client, h, ma: str) -> str:
    return next(p["phong_ban_id"] for p in client.get("/danh-muc/phong-ban", headers=h).json() if p["ma_phong_ban"] == ma)


def _tao_tin_dang_dang(client) -> tuple[str, dict, dict]:
    cv = dang_nhap(client, "cvtuyendung@congty.vn")
    truong = dang_nhap(client, "truongbp.cntt@congty.vn")
    r = client.post("/vi-tri", headers=cv, json={
        "tieu_de": "Lập trình viên Python", "phong_ban_id": _phong_ban(client, cv, "CNTT"),
        "mo_ta_cong_viec": "Phát triển API bằng Python, Django.", "yeu_cau": "3 năm kinh nghiệm"})
    assert r.status_code == 201, r.text
    vt = r.json()["vi_tri_id"]
    # Gửi duyệt khi chưa có tiêu chí: bị chặn.
    assert client.post(f"/vi-tri/{vt}/trang-thai", json={"trang_thai": "cho_duyet"}, headers=cv).status_code == 422
    tc = [
        {"loai_tieu_chi": "ky_nang", "ky_nang_id": _ky_nang(client, cv, "Python"), "bat_buoc": True, "trong_so": "0.25"},
        {"loai_tieu_chi": "ky_nang", "ky_nang_id": _ky_nang(client, cv, "Django"), "bat_buoc": False, "trong_so": "0.15"},
        {"loai_tieu_chi": "kinh_nghiem", "muc_yeu_cau": "3", "bat_buoc": True, "trong_so": "0.3"},
        {"loai_tieu_chi": "hoc_van", "bac_id": client.get("/danh-muc/bac-hoc", headers=cv).json()[3]["bac_id"],
         "trong_so": "0.2"},
        {"loai_tieu_chi": "ngoai_ngu", "ngon_ngu_id": next(n["ngon_ngu_id"] for n in
         client.get("/danh-muc/ngon-ngu", headers=cv).json() if n["ma_ngon_ngu"] == "en"), "trong_so": "0.1"},
    ]
    r = client.put(f"/vi-tri/{vt}/tieu-chi", json=tc, headers=cv)
    assert r.status_code == 200 and len(r.json()["tieu_chi"]) == 5, r.text
    assert client.get(f"/vi-tri/{vt}", headers=cv).json()["chuyen_duoc"] == ["cho_duyet"]
    assert client.post(f"/vi-tri/{vt}/trang-thai", json={"trang_thai": "cho_duyet"}, headers=cv).status_code == 200
    assert client.get(f"/vi-tri/{vt}", headers=truong).json()["chuyen_duoc"] == ["bi_tu_choi", "dang_dang"]
    # Chuyên viên không tự duyệt được tin của mình.
    assert client.post(f"/vi-tri/{vt}/duyet", json={"dong_y": True}, headers=cv).status_code == 403
    r = client.post(f"/vi-tri/{vt}/duyet", json={"dong_y": True}, headers=truong)
    assert r.status_code == 200 and r.json()["trang_thai"] == "dang_dang", r.text
    return vt, cv, truong


def test_vong_nghiep_vu_tu_dang_tin_den_bang_xep_hang(client, cv_mau):
    vt, cv, truong = _tao_tin_dang_dang(client)
    uv, _ = dang_ky(client)
    # Ứng viên thấy tin đang đăng và tiêu chí của nó.
    assert any(x["vi_tri_id"] == vt for x in client.get("/vi-tri", headers=uv).json())
    assert len(client.get(f"/vi-tri/{vt}", headers=uv).json()["tieu_chi"]) == 5
    # Tải CV, nộp đơn, nộp lại lần hai bị chặn.
    r = client.post("/ho-so-cv", headers=uv, files={"tep": ("cv.docx", cv_mau, "application/octet-stream")})
    assert r.status_code == 201 and r.json()["dinh_dang"] == "docx", r.text
    cv_id = r.json()["cv_id"]
    assert client.post("/ho-so-cv", headers=uv, files={"tep": ("lai.docx", cv_mau)}).status_code == 409
    d = client.post("/don", json={"vi_tri_id": vt, "cv_id": cv_id}, headers=uv)
    assert d.status_code == 201 and d.json()["trang_thai"] == "moi_nop", d.text
    don_id = d.json()["don_id"]
    assert client.post("/don", json={"vi_tri_id": vt, "cv_id": cv_id}, headers=uv).status_code == 409
    # Ứng viên không xem được bảng xếp hạng; chuyên viên thì xem được.
    assert client.get(f"/vi-tri/{vt}/xep-hang", headers=uv).status_code == 403
    bxh = client.get(f"/vi-tri/{vt}/xep-hang", headers=cv).json()
    assert [x["don_id"] for x in bxh["dong"]] == [don_id] and bxh["cot_chinh"] == "cong_thuc"
    # Chuyên viên tải được CV, có ghi nhật ký; chuyển trạng thái sai sơ đồ bị chặn.
    t = client.get(f"/ho-so-cv/{cv_id}/tep", headers=cv)
    assert t.status_code == 200 and t.content == cv_mau
    r = client.post(f"/don/{don_id}/trang-thai", json={"trang_thai": "trung_tuyen"}, headers=cv)
    assert r.status_code == 409 and r.json()["loi"]["ma"] == "chuyen_trang_thai_sai"
    # Ứng viên thấy đơn của mình (không có điểm), rút được.
    cua_toi = client.get("/don/cua-toi", headers=uv).json()
    assert [x["don_id"] for x in cua_toi] == [don_id] and "diem_tong" not in cua_toi[0]
    assert client.post(f"/don/{don_id}/rut", headers=uv).json()["trang_thai"] == "rut_ho_so"
    assert client.post(f"/don/{don_id}/rut", headers=uv).status_code == 409


def test_ung_vien_khong_nop_bang_cv_cua_nguoi_khac(client, cv_mau):
    vt, _, _ = _tao_tin_dang_dang(client)
    a, _ = dang_ky(client)
    b, _ = dang_ky(client)
    cv_a = client.post("/ho-so-cv", headers=a, files={"tep": ("a.docx", cv_mau)}).json()["cv_id"]
    r = client.post("/don", json={"vi_tri_id": vt, "cv_id": cv_a}, headers=b)
    assert r.status_code == 422
    assert client.get(f"/ho-so-cv/{cv_a}/tep", headers=b).status_code == 404


def test_tep_khong_hop_le(client):
    uv, _ = dang_ky(client)
    assert client.post("/ho-so-cv", headers=uv, files={"tep": ("cv.doc", b"\xd0\xcf\x11\xe0" + b"0" * 100)}).status_code == 415
    assert client.post("/ho-so-cv", headers=uv, files={"tep": ("cv.pdf", b"khong phai pdf")}).status_code == 415
    to = b"%PDF-1.4\n" + b"0" * (5 * 1024 * 1024)
    assert client.post("/ho-so-cv", headers=uv, files={"tep": ("to.pdf", to)}).status_code == 413


def test_chuyen_vien_ngoai_pham_vi_khong_thay_tin(client, quan_tri):
    """Tin phòng Kinh doanh: chuyên viên CNTT không thấy, không sửa được tiêu chí."""
    cv = dang_nhap(client, "cvtuyendung@congty.vn")
    with quan_tri.begin() as kn:
        vt = kn.execute(sa.text("""
            INSERT INTO tuyen_dung.vi_tri_tuyen_dung (ma_vi_tri, tieu_de, phong_ban_id, mo_ta_cong_viec, nguoi_tao_id)
            SELECT :ma, 'Nhân viên kinh doanh', pb.phong_ban_id, 'Bán hàng',
                   (SELECT nguoi_dung_id FROM core.nguoi_dung WHERE email = 'quantri@congty.vn')
              FROM core.phong_ban pb WHERE pb.ma_phong_ban = 'KINH_DOANH' RETURNING vi_tri_id"""),
            {"ma": f"KD-{uuid.uuid4().hex[:6]}"}).scalar_one()
    assert client.get(f"/vi-tri/{vt}", headers=cv).status_code == 404
    assert client.put(f"/vi-tri/{vt}/tieu-chi", json=[], headers=cv).status_code == 404


def test_commit_hong_thi_khong_tra_200(ung_dung, client):
    """Ràng buộc DEFERRABLE nổ lúc COMMIT. Dependency giao dịch phải commit TRƯỚC khi gửi
    response (scope="function"); nếu không, client nhận 200 cho một thao tác đã bị huỷ."""
    vt, cv, _ = _tao_tin_dang_dang(client)
    thu = APIRouter()

    @thu.post("/_thu/sai-tong-trong-so/{vi_tri_id}")
    def _sai(vi_tri_id: uuid.UUID, pl: PhienLamViec = Csdl(TUYEN_DUNG)) -> dict:
        pl.ket_noi.execute(sa.text("UPDATE tuyen_dung.tieu_chi_sang_loc SET trong_so = trong_so / 2 "
                                   "WHERE vi_tri_id = :id"), {"id": vi_tri_id})
        return {"ok": True}

    ung_dung.include_router(thu)
    r = client.post(f"/_thu/sai-tong-trong-so/{vt}", headers=cv)
    assert r.status_code == 422, r.text
    assert "100" in r.json()["loi"]["thong_diep"]
    tong = sum(float(t["trong_so"]) for t in client.get(f"/vi-tri/{vt}", headers=cv).json()["tieu_chi"])
    assert abs(tong - 1) < 1e-9, "giao dịch hỏng phải được rollback"
