"""Thư và đường dẫn có mã (kế hoạch cải tiến đợt 2, giai đoạn 2): xác minh email, quên mật khẩu, ứng tuyển nhanh, kích
hoạt hồ sơ nhập hộ, thư kết quả chỉ khi người bấm chọn gửi.

SMTP được thay bằng một hộp thư giả; mã lấy từ đường dẫn trong thư rồi bấm qua API như người nhận thật. Phân quyền ở
tầng database (tiến trình gửi thư không đọc người dùng, mã chỉ lưu băm…) có phép thử 27 trong ``kiem_thu_rls.sql``.
"""
from __future__ import annotations

import re
import uuid

import pytest
import sqlalchemy as sa

from sang_loc import gui_thu
from sang_loc.cau_hinh import cau_hinh
from sang_loc.gui_thu import mau

from .conftest import dang_ky, dang_nhap, tep_docx
from .test_luong_nghiep_vu import _tao_tin_dang_dang


@pytest.fixture
def hop_thu():
    """Gửi hết thư đến hạn vào một danh sách; trả hàm ``gui()`` → danh sách thư (EmailMessage)."""
    da_gui = []
    ch = cau_hinh().model_copy(update={"smtp_host": "smtp-gia", "dia_chi_giao_dien": "http://giao-dien",
                                       "ten_cong_ty": "Công ty Thử"})

    def gui():
        gui_thu.mot_vong(ch, gui=lambda _ch, m: da_gui.append(m))
        return da_gui
    return gui


def _thu(ds, email: str, tieu_de: str):
    kq = [m for m in ds if m["To"] == email and tieu_de in m["Subject"]]
    assert kq, f"không có thư '{tieu_de}' tới {email}: {[(m['To'], m['Subject']) for m in ds if m['To'] == email]}"
    return kq[-1]


def _ma(m) -> str:
    van_ban = m.get_body(("plain",)).get_content()
    return re.search(r"\?ma=([A-Za-z0-9_-]+)", van_ban).group(1)


def test_mau_thu_du_moi_loai():
    ch = cau_hinh().model_copy(update={"dia_chi_giao_dien": "https://cv.congty.vn/", "ten_cong_ty": "ABC"})
    du_lieu = {"ho_ten": "Nguyễn Văn A", "tieu_de": "Kỹ sư dữ liệu", "ma_vi_tri": "CNTT-1", "kenh": "topcv"}
    for loai in ("xac_minh_email", "dat_lai_mat_khau", "kich_hoat_nhap_ho", "ung_tuyen_nhanh",
                 "email_da_co_tai_khoan", "da_nhan_ho_so", "ket_qua_chua_phu_hop", "ket_qua_trung_tuyen",
                 "moi_nhan_vien", "nhac_phong_van"):
        t = mau.dung(loai, du_lieu, ch, "MA" if loai in mau.DUONG_DAN_MA else None)
        assert "Nguyễn Văn A" in t.van_ban() and "<p>" in t.html()
        if loai in mau.DUONG_DAN_MA:
            assert f"https://cv.congty.vn{mau.DUONG_DAN_MA[loai]}?ma=MA" in t.van_ban()
    nhap_ho = mau.dung("kich_hoat_nhap_ho", du_lieu, ch, "MA").van_ban()
    assert "TopCV" in nhap_ho and "không dùng họ tên, tuổi, giới tính" in nhap_ho and "xoá dữ liệu" in nhap_ho
    with pytest.raises(ValueError):
        mau.dung("xac_minh_email", du_lieu, ch)          # thư có đường dẫn mà thiếu mã
    m = mau.thanh_email(mau.dung("da_nhan_ho_so", du_lieu, ch), "a@email.vn", ch)
    assert m["To"] == "a@email.vn" and m.get_body(("html",)) is not None


def test_dang_ky_xac_minh_email(client, hop_thu):
    tieu_de, email = dang_ky(client)
    assert client.get("/xac-thuc/toi", headers=tieu_de).json()["email_da_xac_minh"] is False
    ma = _ma(_thu(hop_thu(), email, "Xác minh email"))
    assert client.post("/xac-thuc/xac-minh-email", json={"ma": ma}).status_code == 200
    assert client.post("/xac-thuc/xac-minh-email", json={"ma": ma}).status_code == 410     # dùng một lần
    assert client.get("/xac-thuc/toi", headers=tieu_de).json()["email_da_xac_minh"] is True
    # Đã xác minh thì không gửi lại thư nữa.
    assert client.post("/xac-thuc/gui-lai-xac-minh", headers=tieu_de).json()["da_gui"] is False


def test_quen_mat_khau(client, hop_thu):
    _, email = dang_ky(client)
    r = client.post("/xac-thuc/dang-nhap", json={"email": email, "mat_khau": "MatKhauRatDai@2026"})
    refresh_cu = r.json()["refresh_token"]
    tra_loi = client.post("/xac-thuc/quen-mat-khau", json={"email": email.upper()})
    la = client.post("/xac-thuc/quen-mat-khau", json={"email": f"khong.co.{uuid.uuid4().hex[:6]}@email.vn"})
    assert tra_loi.status_code == la.status_code == 202 and tra_loi.json() == la.json()     # không dò được email
    ma = _ma(_thu(hop_thu(), email, "Đặt mật khẩu"))
    xem = client.get(f"/xac-thuc/ma/{ma}").json()
    assert xem["muc_dich"] == "dat_lai_mat_khau" and xem["email"].startswith(email[0]) and "***@" in xem["email"]
    r = client.post("/xac-thuc/dat-mat-khau", json={"ma": ma, "mat_khau": "MatKhauMoi@2026x"})
    assert r.status_code == 200 and r.json()["vai_tro"] == "dis_ung_vien", r.text
    assert client.post("/xac-thuc/lam-moi", json={"refresh_token": refresh_cu}).status_code == 401   # phiên cũ bị thu hồi
    assert client.post("/xac-thuc/dang-nhap", json={"email": email, "mat_khau": "MatKhauMoi@2026x"}).status_code == 200
    assert client.post("/xac-thuc/dat-mat-khau", json={"ma": ma, "mat_khau": "MatKhauKhac@2026"}).status_code == 422
    assert client.get(f"/xac-thuc/ma/{ma}").status_code == 410


def _ung_tuyen_nhanh(client, ma_tin, email, ten="Đỗ Nộp Nhanh"):
    return client.post(f"/cong-khai/viec-lam/{ma_tin}/ung-tuyen-nhanh",
                       data={"ho_ten": ten, "email": email, "nguon": "linkedin", "dong_y_xu_ly_dlcn": "true"},
                       files={"tep": ("cv.docx", tep_docx(f"{ten}\nKINH NGHIỆM\nPython 3 năm\nKỸ NĂNG\nPython, SQL"
                                                          f"\n{uuid.uuid4()}"), "application/octet-stream")})


def test_ung_tuyen_nhanh(client, hop_thu, quan_tri):
    vt, cv, _ = _tao_tin_dang_dang(client)
    ma_tin = client.get(f"/vi-tri/{vt}", headers=cv).json()["ma_vi_tri"]
    moi = f"nhanh.{uuid.uuid4().hex[:8]}@email.vn"
    _, da_co = dang_ky(client)
    r1, r2 = _ung_tuyen_nhanh(client, ma_tin, moi), _ung_tuyen_nhanh(client, ma_tin, da_co, "Kẻ Dò Email")
    assert r1.status_code == r2.status_code == 202
    assert r1.json()["thong_diep"].replace(moi, "X") == r2.json()["thong_diep"].replace(da_co, "X")
    with quan_tri.connect() as k:
        assert k.execute(sa.text("SELECT count(*) FROM core.nguoi_dung WHERE ho_ten = 'Kẻ Dò Email'")).scalar() == 0
        # Chưa bấm đường dẫn thì chưa có đơn nào lọt vào bảng xếp hạng.
        assert k.execute(sa.text("""SELECT count(*) FROM tuyen_dung.don_ung_tuyen d JOIN core.ung_vien uv USING (ung_vien_id)
                                    JOIN core.nguoi_dung nd USING (nguoi_dung_id) WHERE nd.email = :e"""),
                         {"e": moi}).scalar() == 0
    ds = hop_thu()
    assert "đã có tài khoản" in _thu(ds, da_co, "đã có tài khoản").get_body(("plain",)).get_content()
    ma = _ma(_thu(ds, moi, "Xác nhận nộp hồ sơ"))
    xem = client.get(f"/xac-thuc/ma/{ma}").json()
    assert xem["muc_dich"] == "ung_tuyen_nhanh" and xem["tieu_de_tin"] and xem["can_dong_y"] is False
    r = client.post("/xac-thuc/dat-mat-khau", json={"ma": ma, "mat_khau": "MatKhauNhanh@2026"})
    assert r.status_code == 200 and r.json()["don_id"], r.text
    don = client.get(f"/don/{r.json()['don_id']}", headers=cv).json()["don"]
    assert don["nguon_ung_tuyen"] == "linkedin" and not don["nhap_ho"]
    _thu(hop_thu(), moi, "Đã nhận hồ sơ")
    # Giới hạn 5 lần / giờ / IP (2 lần ở trên đã tính).
    kq = [_ung_tuyen_nhanh(client, ma_tin, "khong-phai-email").status_code for _ in range(4)]
    assert kq == [422, 422, 422, 429], kq


def test_thu_ket_qua_chi_khi_nguoi_bam(client, hop_thu, quan_tri, cv_mau):
    vt, cv, truong = _tao_tin_dang_dang(client)
    uv, email = dang_ky(client)
    cv_id = client.post("/ho-so-cv", headers=uv, files={"tep": ("cv.docx", cv_mau, "application/octet-stream")}).json()["cv_id"]
    don_id = client.post("/don", headers=uv, json={"vi_tri_id": vt, "cv_id": cv_id}).json()["don_id"]
    with quan_tri.begin() as k:   # bỏ qua bước chấm của worker (có phép thử riêng)
        k.execute(sa.text("UPDATE tuyen_dung.don_ung_tuyen SET trang_thai = 'da_cham_diem' WHERE don_id = :id"),
                  {"id": don_id})
    assert client.post(f"/don/{don_id}/trang-thai", headers=cv,
                       json={"trang_thai": "vao_vong_phong_van", "gui_thu": True}).status_code == 422
    r = client.post(f"/don/{don_id}/trang-thai", headers=cv, json={"trang_thai": "khong_trung_tuyen", "gui_thu": True})
    assert r.status_code == 200 and r.json()["da_xep_thu"] is True, r.text
    noi_dung = _thu(hop_thu(), email, "Kết quả hồ sơ").get_body(("plain",)).get_content()
    assert "chưa phù hợp" in noi_dung
    assert not re.search(r"\d+\s*/\s*100|điểm số|thứ hạng|xếp hạng", noi_dung, re.I)   # ứng viên không thấy điểm
    # Không chọn gửi thì không có thư: đơn thứ hai, cùng ứng viên.
    vt2, _, _ = _tao_tin_dang_dang(client)
    don2 = client.post("/don", headers=uv, json={"vi_tri_id": vt2, "cv_id": cv_id}).json()["don_id"]
    with quan_tri.begin() as k:
        k.execute(sa.text("UPDATE tuyen_dung.don_ung_tuyen SET trang_thai = 'da_cham_diem' WHERE don_id = :id"),
                  {"id": don2})
    assert client.post(f"/don/{don2}/trang-thai", headers=cv, json={"trang_thai": "khong_trung_tuyen"}).status_code == 200
    with quan_tri.connect() as k:
        assert k.execute(sa.text("SELECT count(*) FROM core.thu_cho_gui WHERE loai_thu = 'ket_qua_chua_phu_hop' "
                                 "AND du_lieu ->> 'don_id' = :d"), {"d": don2}).scalar() == 0


def test_kich_hoat_ho_so_nhap_ho(client, hop_thu, quan_tri):
    vt, cv, _ = _tao_tin_dang_dang(client)
    email = f"nhap.ho.{uuid.uuid4().hex[:8]}@email.vn"
    lo = client.post(f"/vi-tri/{vt}/lo-nhap", headers=cv, json={"nguon": "topcv", "so_tep": 1}).json()["lo_id"]
    dong = client.post(f"/lo-nhap/{lo}/tep", headers=cv, data={"thu_tu": "1"},
                       files={"tep": ("cv.docx", tep_docx(f"Hoàng Nhập Hộ\n{email}\n{uuid.uuid4()}"),
                                      "application/octet-stream")}).json()["dong_id"]
    with quan_tri.begin() as k:   # thay worker đọc liên hệ (có phép thử riêng ở test_nhap_cv.py)
        k.execute(sa.text("UPDATE tuyen_dung.dong_lo_nhap SET trang_thai = 'da_doc', ho_ten_doc_duoc = 'Hoàng Nhập Hộ', "
                          "email_doc_duoc = :e WHERE dong_id = :d"), {"e": email, "d": dong})
    kq = client.post(f"/lo-nhap/{lo}/xac-nhan", headers=cv, json={"dong": [{"dong_id": dong}]}).json()["ket_qua"][0]
    assert kq["trang_thai"] == "da_nhap" and kq["tai_khoan_moi"] is True, kq
    m = _thu(hop_thu(), email, "đã nhận CV của bạn")
    assert "TopCV" in m.get_body(("plain",)).get_content()
    ma = _ma(m)
    assert client.get(f"/xac-thuc/ma/{ma}").json()["can_dong_y"] is True
    r = client.post("/xac-thuc/dat-mat-khau", json={"ma": ma, "mat_khau": "MatKhauNhapHo@2026"})
    assert r.status_code == 422, r.text                       # chưa đồng ý xử lý dữ liệu
    r = client.post("/xac-thuc/dat-mat-khau", json={"ma": ma, "mat_khau": "MatKhauNhapHo@2026", "dong_y_xu_ly_dlcn": True})
    assert r.status_code == 200, r.text
    uv = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert [d["vi_tri_id"] for d in client.get("/don/cua-toi", headers=uv).json()] == [vt]
    assert client.post("/xac-thuc/dang-nhap", json={"email": email, "mat_khau": "MatKhauNhapHo@2026"}).status_code == 200


def test_gui_loi_thi_thu_lai(client, quan_tri):
    _, email = dang_ky(client)
    ch = cau_hinh().model_copy(update={"smtp_host": "smtp-gia"})
    loi = []

    def gui(_ch, m):
        if m["To"] == email:
            loi.append(m)
            raise ConnectionRefusedError("SMTP không trả lời")
    gui_thu.mot_vong(ch, gui=gui)
    with quan_tri.connect() as k:
        t = k.execute(sa.text("SELECT trang_thai, so_lan_thu, loi_gan_nhat, gui_sau > now() AS cho FROM core.thu_cho_gui "
                              "WHERE email_nhan = :e"), {"e": email}).mappings().one()
    assert loi and (t["trang_thai"], t["so_lan_thu"], t["cho"]) == ("cho_gui", 1, True)
    assert "SMTP không trả lời" in t["loi_gan_nhat"]
    with quan_tri.begin() as k:   # lần thứ 5 vẫn lỗi → loi, không thử nữa
        k.execute(sa.text("UPDATE core.thu_cho_gui SET so_lan_thu = 4, gui_sau = now() WHERE email_nhan = :e"),
                  {"e": email})
    gui_thu.mot_vong(ch, gui=gui)
    with quan_tri.connect() as k:
        assert k.execute(sa.text("SELECT trang_thai FROM core.thu_cho_gui WHERE email_nhan = :e"),
                         {"e": email}).scalar() == "loi"
