"""Nhập CV hàng loạt (kế hoạch cải tiến đợt 2, giai đoạn 1b): lô → tải từng tệp → worker đọc liên hệ → chuyên viên
xác nhận → hồ sơ chờ kích hoạt + đơn ghi nguồn → worker chấm như đơn tự nộp.

Phân quyền ở tầng database (phạm vi phòng ban, worker không đọc lại họ tên…) có phép thử 26 trong
``db/tests/kiem_thu_rls.sql``; ở đây kiểm luồng qua API và worker thật.
"""
from __future__ import annotations

import uuid

import sqlalchemy as sa

from sang_loc.ai import lien_he

from .conftest import dang_nhap, tep_docx
from .test_luong_nghiep_vu import _tao_tin_dang_dang
from .test_worker import _chay_het, tai_nguyen  # noqa: F401 — fixture dùng chung


def _cv(ho_ten: str, email: str | None, them: str = "") -> bytes:
    lien_lac = f"Email: {email} | 0987 654 {uuid.uuid4().int % 1000:03d}\n" if email else ""
    return tep_docx(f"{ho_ten}\n{lien_lac}MỤC TIÊU\nLập trình viên Backend\nKINH NGHIỆM LÀM VIỆC\n"
                    f"Công ty ABC (01/2020 - nay): phát triển API bằng Python, Django, PostgreSQL {them}\n"
                    "HỌC VẤN\nĐại học Bách khoa — Cử nhân Công nghệ thông tin\nKỸ NĂNG\nPython, Django, PostgreSQL, Git\n")


def _tai(client, cv, lo_id, thu_tu, du_lieu, ten="cv.docx"):
    return client.post(f"/lo-nhap/{lo_id}/tep", headers=cv, data={"thu_tu": str(thu_tu)},
                       files={"tep": (ten, du_lieu, "application/octet-stream")})


def test_nhap_lo_tron_vong(client, quan_tri, tai_nguyen):  # noqa: F811
    vt, cv, truong = _tao_tin_dang_dang(client)
    ma = uuid.uuid4().hex[:8]
    email_a = f"nhap.a.{ma}@email.vn"

    r = client.post(f"/vi-tri/{vt}/lo-nhap", headers=cv, json={"nguon": "vietnamworks", "so_tep": 3})
    assert r.status_code == 201, r.text
    lo = r.json()["lo_id"]
    # Trưởng bộ phận không tạo lô (chỉ chuyên viên nhập hộ).
    assert client.post(f"/vi-tri/{vt}/lo-nhap", headers=truong, json={"nguon": "email", "so_tep": 1}).status_code == 403

    cv_a = _cv("Trần Thị Nhập Một", email_a)
    assert _tai(client, cv, lo, 1, cv_a).status_code == 201
    assert _tai(client, cv, lo, 2, _cv("Trần Thị Nhập Một", email_a.upper(), "Docker")).status_code == 201
    assert _tai(client, cv, lo, 3, _cv("Lê Văn Không Email", None)).status_code == 201
    # Trùng nội dung trong lô, gửi lại đúng thứ tự cũ, vượt số tệp đã khai, định dạng lạ: đều bị từ chối.
    assert _tai(client, cv, lo, 3, cv_a).json()["loi"]["ma"] == "trung_tep"
    assert _tai(client, cv, lo, 2, _cv("X Y", None, "khác")).json()["loi"]["ma"] == "da_tai"
    assert _tai(client, cv, lo, 4, _cv("X Y", None, "khác nữa")).status_code == 422
    assert _tai(client, cv, lo, 3, b"chi la van ban thuong", "cv.txt").status_code == 415

    _chay_het(tai_nguyen)
    dong = client.get(f"/lo-nhap/{lo}", headers=cv).json()["dong"]
    assert [d["trang_thai"] for d in dong] == ["da_doc", "da_doc", "da_doc"], dong
    assert dong[0]["ho_ten_doc_duoc"] == "Trần Thị Nhập Một" and dong[0]["email_doc_duoc"] == email_a
    assert dong[2]["email_doc_duoc"] is None

    kq = client.post(f"/lo-nhap/{lo}/xac-nhan", headers=cv,
                     json={"dong": [{"dong_id": d["dong_id"]} for d in dong]}).json()["ket_qua"]
    assert [k["trang_thai"] for k in kq] == ["da_nhap", "da_co_don", "loi"], kq
    assert kq[1]["ung_vien_id"] == kq[0]["ung_vien_id"]           # cùng email (khác hoa / thường) → gộp
    assert "email" in kq[2]["loi"]
    # Chuyên viên điền email còn thiếu rồi xác nhận lại dòng đó.
    email_c = f"nhap.c.{ma}@email.vn"
    kq = client.post(f"/lo-nhap/{lo}/xac-nhan", headers=cv,
                     json={"dong": [{"dong_id": dong[2]["dong_id"], "email": email_c}]}).json()["ket_qua"]
    assert kq[0]["trang_thai"] == "da_nhap", kq
    assert client.post(f"/lo-nhap/{lo}/xac-nhan", headers=cv,
                       json={"dong": [{"dong_id": dong[2]["dong_id"], "email": "khong-phai-email"}]}
                       ).json()["ket_qua"][0]["trang_thai"] == "loi"

    # Tài khoản nhập hộ: chờ kích hoạt, chưa có mật khẩu → không đăng nhập được, email không đăng ký lại được.
    with quan_tri.connect() as k:
        tk = k.execute(sa.text("SELECT trang_thai, mat_khau_hash, nguon_tai_khoan, nguoi_tao_id FROM core.nguoi_dung "
                               "WHERE email = :e"), {"e": email_a}).mappings().one()
    assert (tk["trang_thai"], tk["mat_khau_hash"], tk["nguon_tai_khoan"]) == ("cho_kich_hoat", None, "chuyen_vien_nhap")
    assert client.post("/xac-thuc/dang-nhap", json={"email": email_a, "mat_khau": "BatKy@12345"}).status_code == 401
    r = client.post("/xac-thuc/dang-ky", json={"ho_ten": "Kẻ Mạo Danh", "email": email_a,
                                               "mat_khau": "MatKhauRatDai@2026", "dong_y_xu_ly_dlcn": True})
    assert r.status_code == 409, r.text

    # Worker chấm hai hồ sơ nhập hộ như đơn tự nộp; bảng xếp hạng ghi nguồn và đánh dấu nhập hộ.
    _chay_het(tai_nguyen)
    bang = client.get(f"/vi-tri/{vt}/xep-hang", headers=cv).json()
    nhap = [d for d in bang["dong"] if d["nhap_ho"]]
    assert len(nhap) == 2 and all(d["nguon_ung_tuyen"] == "vietnamworks" for d in nhap), bang["dong"]
    assert all(d["diem_tong"] is not None for d in nhap)
    ds = client.get(f"/vi-tri/{vt}/lo-nhap", headers=cv).json()
    assert (ds[0]["da_nhap"], ds[0]["da_co_don"], ds[0]["cho_xac_nhan"]) == (2, 1, 0), ds


def test_bo_qua_va_quyen(client):
    vt, cv, truong = _tao_tin_dang_dang(client)
    lo = client.post(f"/vi-tri/{vt}/lo-nhap", headers=cv, json={"nguon": "email", "so_tep": 1}).json()["lo_id"]
    # Ứng viên không thấy lô; trưởng bộ phận xem được nhưng không tải tệp lên.
    uv = dang_nhap(client, "ha.pham@email.vn")
    assert client.get(f"/lo-nhap/{lo}", headers=uv).status_code == 403
    assert client.get(f"/lo-nhap/{lo}", headers=truong).status_code == 200
    assert _tai(client, truong, lo, 1, _cv("A B", None)).status_code == 403
    r = _tai(client, cv, lo, 1, _cv("Ngô Văn Bỏ Qua", None))
    # Chưa đọc xong thì chưa bỏ qua được.
    assert client.post(f"/lo-nhap/{lo}/dong/{r.json()['dong_id']}/bo-qua", headers=cv,
                       json={"ly_do": "CV gửi nhầm"}).status_code == 409
    assert client.post(f"/vi-tri/{uuid.uuid4()}/lo-nhap", headers=cv,
                       json={"nguon": "email", "so_tep": 1}).status_code == 404


def test_doc_lien_he():
    lh = lien_he.doc("Thông tin liên hệ\n✉ lan.anh@email.vn\n☎ +84 912 345 678\nKỹ năng\nPython, SQL\n"
                     "Hoạt Động\nTình nguyện\nVũ Thị Lan Anh\nKỹ sư dữ liệu\nNgười tham chiếu\nTrần Văn Sếp\n")
    assert lh == lien_he.LienHe("Vũ Thị Lan Anh", "lan.anh@email.vn", "0912345678")
    assert lien_he.doc_ho_ten("CURRICULUM VITAE\nNGUYỄN HOÀNG LONG\nBackend Developer") == "Nguyễn Hoàng Long"
    assert lien_he.doc_ho_ten("Họ và tên: Lương Gia Bảo\nNgày sinh: 01/01/2000") == "Lương Gia Bảo"
    # Tiêu đề mục, địa danh, dòng có dấu phẩy, phần người tham chiếu: không phải họ tên ứng viên.
    assert lien_he.doc_ho_ten("Tóm Tắt\nHà Nội\nHoàng Mai, Hà Nội\nĐại Học Bách Khoa\nNgười tham chiếu\n"
                              "Nguyễn Văn Sếp\n") is None
    assert lien_he.doc_email("Email: youremail@example.com") is None


def test_don_tep_lo_nhap_qua_han(client, quan_tri):
    """0017: dòng lô nhập để quá hạn chưa xác nhận → tự bỏ qua; tệp không thành CV bị worker xoá, liên hệ đọc được gỡ."""
    from sang_loc.luu_tru import kho_tep
    from sang_loc.worker import don_dep

    vt, cv, _ = _tao_tin_dang_dang(client)
    lo = client.post(f"/vi-tri/{vt}/lo-nhap", headers=cv, json={"nguon": "email", "so_tep": 1}).json()["lo_id"]
    dong_id = _tai(client, cv, lo, 1, _cv("Phan Văn Bỏ Dở", None, uuid.uuid4().hex)).json()["dong_id"]
    with quan_tri.begin() as k:   # worker đọc xong từ 40 ngày trước, không ai xác nhận
        khoa = k.execute(sa.text("""UPDATE tuyen_dung.dong_lo_nhap SET trang_thai = 'da_doc', ho_ten_doc_duoc = 'Phan Văn Bỏ Dở',
                                        ngay_tao = now() - interval '40 days' WHERE dong_id = :d RETURNING khoa_luu_tru"""),
                         {"d": dong_id}).scalar_one()
    assert kho_tep()._duong_dan(khoa).exists()
    kq = don_dep.chay()
    assert kq["so_dong_lo_qua_han"] >= 1 and kq["so_tep_lo_nhap_da_xoa"] >= 1, kq
    assert not kho_tep()._duong_dan(khoa).exists()
    d = client.get(f"/lo-nhap/{lo}", headers=cv).json()["dong"][0]
    assert d["trang_thai"] == "bo_qua" and "chưa xác nhận" in d["loi"] and d["ngay_xoa_tep"] and d["ho_ten_doc_duoc"] is None
    assert client.post(f"/lo-nhap/{lo}/xac-nhan", headers=cv, json={"dong": [{"dong_id": dong_id, "email": "a@b.vn"}]}
                       ).json()["ket_qua"][0]["trang_thai"] == "loi"
    assert don_dep.xoa_tep()["so_tep_lo_nhap_da_xoa"] == 0
