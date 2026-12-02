"""Đăng ký, đăng nhập, phiên xoay vòng, khoá tạm, đổi vai trò."""
from __future__ import annotations

import uuid

import sqlalchemy as sa

from .conftest import MAT_KHAU_MAU, dang_ky, dang_nhap


def test_tai_khoan_mau_bcrypt_dang_nhap_duoc(client):
    """Chuỗi băm trong db/seed.py từng là chuỗi giả — phép thử này chặn lỗi đó quay lại."""
    r = client.post("/xac-thuc/dang-nhap", json={"email": "cvtuyendung@congty.vn", "mat_khau": MAT_KHAU_MAU})
    assert r.status_code == 200, r.text
    assert r.json()["vai_tro"] == "dis_tuyen_dung"
    toi = client.get("/xac-thuc/toi", headers={"Authorization": f"Bearer {r.json()['access_token']}"})
    assert toi.status_code == 200 and toi.json()["email"] == "cvtuyendung@congty.vn"
    assert "cham_diem.xem" in toi.json()["quyen"]


def test_sai_mat_khau_va_email_la_tra_cung_mot_loi(client):
    a = client.post("/xac-thuc/dang-nhap", json={"email": "cvtuyendung@congty.vn", "mat_khau": "sai-roi-123"})
    b = client.post("/xac-thuc/dang-nhap", json={"email": f"{uuid.uuid4().hex}@email.vn", "mat_khau": "sai-roi-123"})
    assert a.status_code == b.status_code == 401
    assert a.json()["loi"]["ma"] == b.json()["loi"]["ma"] == "sai_thong_tin"


def test_dang_ky_roi_dang_nhap_bang_argon2(client):
    _, email = dang_ky(client)
    assert client.post("/xac-thuc/dang-ky", json={"ho_ten": "Trùng Email", "email": email,
                                                  "mat_khau": "MatKhauRatDai@2026",
                                                  "dong_y_xu_ly_dlcn": True}).status_code == 409
    h = dang_nhap(client, email, "MatKhauRatDai@2026")
    assert client.get("/xac-thuc/toi", headers=h).json()["vai_tro"] == "dis_ung_vien"


def test_khong_dong_y_xu_ly_du_lieu_thi_khong_dang_ky_duoc(client):
    r = client.post("/xac-thuc/dang-ky", json={"ho_ten": "Không Đồng Ý", "email": f"{uuid.uuid4().hex}@email.vn",
                                               "mat_khau": "MatKhauRatDai@2026", "dong_y_xu_ly_dlcn": False})
    assert r.status_code == 422


def test_lam_moi_xoay_vong_va_token_dung_lai_thu_hoi_moi_phien(client):
    _, email = dang_ky(client)
    r1 = client.post("/xac-thuc/dang-nhap", json={"email": email, "mat_khau": "MatKhauRatDai@2026"}).json()
    r2 = client.post("/xac-thuc/lam-moi", json={"refresh_token": r1["refresh_token"]})
    assert r2.status_code == 200 and r2.json()["refresh_token"] != r1["refresh_token"]
    # Dùng lại token cũ: bị từ chối, và token mới cũng bị thu hồi theo.
    assert client.post("/xac-thuc/lam-moi", json={"refresh_token": r1["refresh_token"]}).status_code == 401
    assert client.post("/xac-thuc/lam-moi", json={"refresh_token": r2.json()["refresh_token"]}).status_code == 401


def test_dang_xuat_thu_hoi_phien(client):
    _, email = dang_ky(client)
    r = client.post("/xac-thuc/dang-nhap", json={"email": email, "mat_khau": "MatKhauRatDai@2026"}).json()
    assert client.post("/xac-thuc/dang-xuat", json={"refresh_token": r["refresh_token"]}).status_code == 204
    assert client.post("/xac-thuc/lam-moi", json={"refresh_token": r["refresh_token"]}).status_code == 401


def test_sai_5_lan_thi_khoa_tam_ke_ca_khi_mat_khau_dung(client):
    _, email = dang_ky(client)
    for _ in range(5):
        client.post("/xac-thuc/dang-nhap", json={"email": email, "mat_khau": "sai-mat-khau-1"})
    r = client.post("/xac-thuc/dang-nhap", json={"email": email, "mat_khau": "MatKhauRatDai@2026"})
    assert r.status_code == 403 and r.json()["loi"]["ma"] == "tai_khoan_bi_khoa"


def test_token_gia_va_vai_tro_khong_co_bi_tu_choi(client):
    assert client.get("/xac-thuc/toi").status_code == 401
    assert client.get("/xac-thuc/toi", headers={"Authorization": "Bearer abc.def.ghi"}).status_code == 401
    h, _ = dang_ky(client)
    r = client.post("/xac-thuc/doi-vai-tro", json={"vai_tro": "dis_quan_tri"}, headers=h)
    assert r.status_code == 403


def test_dang_nhap_ghi_nhat_ky(client, quan_tri):
    _, email = dang_ky(client)
    client.post("/xac-thuc/dang-nhap", json={"email": email, "mat_khau": "sai-mat-khau-1"})
    with quan_tri.connect() as kn:
        n = kn.execute(sa.text("""
            SELECT count(*) FROM audit.nhat_ky_hoat_dong nk JOIN core.nguoi_dung nd ON nd.nguoi_dung_id = nk.nguoi_dung_id
             WHERE nd.email = :e AND nk.hanh_dong = 'dang_nhap_that_bai'"""), {"e": email}).scalar()
    assert n == 1


def test_qua_tien_to_api_cookie_chi_gui_toi_api_xac_thuc():
    """Giao diện web gọi /api/...: cookie refresh phải mang Path=/api/xac-thuc, nếu không trình duyệt
    không gửi lại khi làm mới phiên."""
    from fastapi.testclient import TestClient
    from sang_loc.api.ung_dung import app
    c = TestClient(app)
    r = c.post("/api/xac-thuc/dang-nhap", json={"email": "cvtuyendung@congty.vn", "mat_khau": MAT_KHAU_MAU})
    assert r.status_code == 200
    cookie = r.headers["set-cookie"]
    assert "Path=/api/xac-thuc" in cookie and "HttpOnly" in cookie and "SameSite=strict" in cookie.replace("Strict", "strict")
    # Làm mới chỉ bằng cookie (giao diện không giữ refresh token trong JavaScript).
    r2 = c.post("/api/xac-thuc/lam-moi")
    assert r2.status_code == 200, r2.text
    assert c.get("/xac-thuc/toi").status_code == 404          # không có tiền tố thì không có API


def test_ung_vien_tu_xoa_du_lieu(client, quan_tri):
    """0017: ứng viên tự yêu cầu xoá dữ liệu — đòi mật khẩu + chữ XOA, còn đơn chưa khép thì 409; xong thì ẩn danh, không
    đăng nhập lại được, tệp CV bị worker xoá ở lượt dọn tệp."""
    from sang_loc.luu_tru import kho_tep
    from sang_loc.worker import don_dep

    from .conftest import tep_docx
    from .test_luong_nghiep_vu import _tao_tin_dang_dang

    uv, email = dang_ky(client, "Ngô Thị Tự Xoá")
    cv_id = client.post("/ho-so-cv", headers=uv, files={"tep": ("cv.docx", tep_docx("CV tự xoá"))}).json()["cv_id"]
    vt, _, _ = _tao_tin_dang_dang(client)
    don_id = client.post("/don", headers=uv, json={"vi_tri_id": vt, "cv_id": cv_id}).json()["don_id"]
    url = "/xac-thuc/xoa-du-lieu"
    assert client.post(url, headers=uv, json={"mat_khau": "MatKhauRatDai@2026", "xac_nhan": "xoá"}).status_code == 422
    assert client.post(url, headers=uv, json={"mat_khau": "sai", "xac_nhan": "XOA"}).json()["loi"]["ma"] == "sai_mat_khau"
    assert client.post(url, headers=uv, json={"mat_khau": "MatKhauRatDai@2026", "xac_nhan": "XOA"}
                       ).json()["loi"]["ma"] == "con_don_chua_khep"
    assert client.post(url, headers=dang_nhap(client, "cvtuyendung@congty.vn"),
                       json={"mat_khau": MAT_KHAU_MAU, "xac_nhan": "XOA"}).status_code == 403

    assert client.post(f"/don/{don_id}/rut", headers=uv).status_code == 200
    r = client.post(url, headers=uv, json={"mat_khau": "MatKhauRatDai@2026", "xac_nhan": "XOA"})
    assert r.status_code == 200 and r.json() == {"da_xoa": True, "so_cv": 1}, r.text
    with quan_tri.connect() as k:
        khoa = k.execute(sa.text("SELECT khoa_luu_tru FROM ho_so.ho_so_cv WHERE cv_id = :c"), {"c": cv_id}).scalar_one()
        assert k.execute(sa.text("SELECT count(*) FROM core.nguoi_dung WHERE email = :e"), {"e": email}).scalar() == 0
        assert k.execute(sa.text("SELECT count(*) FROM audit.nhat_ky_hoat_dong WHERE du_lieu_moi::text LIKE :e "
                                 "OR du_lieu_cu::text LIKE :e"), {"e": f"%{email}%"}).scalar() == 0
        # Đơn đã khép giữ lại (ẩn danh) cho thống kê.
        assert k.execute(sa.text("SELECT trang_thai::text FROM tuyen_dung.don_ung_tuyen WHERE don_id = :d"),
                         {"d": don_id}).scalar() == "rut_ho_so"
    # (Thử đăng nhập SAU khi kiểm nhật ký: đăng nhập sai ghi email đã gõ — đúng thiết kế, không phải dữ liệu còn sót.)
    assert client.post("/xac-thuc/dang-nhap", json={"email": email, "mat_khau": "MatKhauRatDai@2026"}).status_code == 401
    assert kho_tep()._duong_dan(khoa).exists()
    assert don_dep.xoa_tep()["so_tep_da_xoa"] >= 1
    assert not kho_tep()._duong_dan(khoa).exists()
