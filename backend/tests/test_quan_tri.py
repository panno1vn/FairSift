"""Quản trị người dùng và kỹ năng đề xuất (giai đoạn 4 của kế hoạch đợt 2; UC-18, UC-19).

Mời nhân viên → thư mời → đặt mật khẩu → đăng nhập đúng vai trò, đúng phạm vi; đổi vai trò / khoá thu hồi phiên; quản trị
viên không tự gỡ quyền, tự khoá; chuyên viên đề xuất kỹ năng → quản trị viên duyệt / gộp. Phân quyền chi tiết: phép thử
phân quyền 31.
"""
from __future__ import annotations

import uuid

from .conftest import dang_ky, dang_nhap
from .test_luong_nghiep_vu import _phong_ban
from .test_thu import _ma, _thu, hop_thu  # noqa: F401 — fixture dùng chung


def test_moi_nhan_vien_kich_hoat_doi_vai_tro_khoa(client, hop_thu):
    qt = dang_nhap(client, "quantri@congty.vn")
    cv = dang_nhap(client, "cvtuyendung@congty.vn")
    cntt = _phong_ban(client, qt, "CNTT")
    email = f"nv.moi.{uuid.uuid4().hex[:8]}@congty.vn"
    # Chỉ quản trị viên.
    assert client.post("/quan-tri/nguoi-dung", headers=cv, json={
        "ho_ten": "X", "email": email, "vai_tro": [{"ma_vai_tro": "quan_tri"}]}).status_code == 403
    assert client.get("/quan-tri/nguoi-dung", headers=cv).status_code == 403
    r = client.post("/quan-tri/nguoi-dung", headers=qt, json={
        "ho_ten": "Lý Mới Vào", "email": email, "phong_ban_id": cntt,
        "vai_tro": [{"ma_vai_tro": "tuyen_dung", "pham_vi_phong_ban_id": cntt}]})
    assert r.status_code == 201, r.text
    nd = r.json()["nguoi_dung_id"]
    assert client.post("/quan-tri/nguoi-dung", headers=qt, json={
        "ho_ten": "Trùng", "email": email.upper(), "vai_tro": [{"ma_vai_tro": "tuyen_dung"}]}).status_code == 422
    dong = next(x for x in client.get("/quan-tri/nguoi-dung", params={"q": "ly moi vao"}, headers=qt).json()
                if x["nguoi_dung_id"] == nd)
    assert dong["trang_thai"] == "cho_kich_hoat" and dong["vai_tro"][0]["ten_pham_vi"] and not dong["la_ung_vien"]

    # Thư mời → trang đặt mật khẩu nhận ra nhân viên → đăng nhập với vai trò chuyên viên.
    m = _thu(hop_thu(), email, "Mời tham gia")
    assert "Chuyên viên tuyển dụng" in m.get_body(("plain",)).get_content()
    ma = _ma(m)
    xem = client.get(f"/xac-thuc/ma/{ma}").json()
    assert xem["muc_dich"] == "kich_hoat" and xem["la_nhan_vien"] is True
    r = client.post("/xac-thuc/dat-mat-khau", json={"ma": ma, "mat_khau": "MatKhauNhanVien@2026",
                                                     "dong_y_xu_ly_dlcn": True})
    assert r.status_code == 200 and r.json()["vai_tro"] == "dis_tuyen_dung", r.text
    nv = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert client.get("/vi-tri", headers=nv).status_code == 200
    dn = client.post("/xac-thuc/dang-nhap", json={"email": email, "mat_khau": "MatKhauNhanVien@2026"}).json()

    # Đổi vai trò → phiên cũ bị thu hồi; đăng nhập lại thấy vai trò mới.
    r = client.put(f"/quan-tri/nguoi-dung/{nd}/vai-tro", headers=qt, json=[
        {"ma_vai_tro": "truong_bo_phan", "pham_vi_phong_ban_id": cntt}])
    assert r.status_code == 200 and r.json()["so_vai_tro"] == 1, r.text
    assert client.post("/xac-thuc/lam-moi", json={"refresh_token": dn["refresh_token"]}).status_code == 401
    r = client.post("/xac-thuc/dang-nhap", json={"email": email, "mat_khau": "MatKhauNhanVien@2026"})
    assert r.json()["vai_tro"] == "dis_truong_bo_phan"
    # Vai trò ngoài ba vai trò nội bộ: chặn ngay ở API.
    assert client.put(f"/quan-tri/nguoi-dung/{nd}/vai-tro", headers=qt,
                      json=[{"ma_vai_tro": "dich_vu_ai"}]).status_code == 422
    # Tài khoản ứng viên không nhận vai trò nội bộ.
    _, email_uv = dang_ky(client)
    uv_id = next(x["nguoi_dung_id"] for x in client.get("/quan-tri/nguoi-dung", params={"q": email_uv, "nhom": "ung_vien"},
                                                         headers=qt).json())
    r = client.put(f"/quan-tri/nguoi-dung/{uv_id}/vai-tro", headers=qt, json=[{"ma_vai_tro": "tuyen_dung"}])
    assert r.status_code == 422 and "ứng viên" in r.json()["loi"]["thong_diep"]

    # Khoá → không đăng nhập được; mở khoá → được.
    assert client.post(f"/quan-tri/nguoi-dung/{nd}/khoa", headers=qt, json={"khoa": True}).json()["trang_thai"] == "da_khoa"
    assert client.post("/xac-thuc/dang-nhap", json={"email": email, "mat_khau": "MatKhauNhanVien@2026"}).status_code != 200
    assert client.post(f"/quan-tri/nguoi-dung/{nd}/gui-lai-thu", headers=qt).status_code == 422   # đang khoá
    r = client.post(f"/quan-tri/nguoi-dung/{nd}/khoa", headers=qt, json={"khoa": False})
    assert r.json()["trang_thai"] == "dang_hoat_dong"
    assert client.post("/xac-thuc/dang-nhap", json={"email": email, "mat_khau": "MatKhauNhanVien@2026"}).status_code == 200
    # Gửi lại thư cho tài khoản đang hoạt động = thư đặt lại mật khẩu.
    assert client.post(f"/quan-tri/nguoi-dung/{nd}/gui-lai-thu", headers=qt).json()["loai_thu"] == "dat_lai_mat_khau"
    # Dọn: tài khoản thử không còn vai trò nội bộ nào (không lọt vào danh sách người phỏng vấn của phép thử khác).
    assert client.put(f"/quan-tri/nguoi-dung/{nd}/vai-tro", headers=qt, json=[]).json()["so_vai_tro"] == 0
    assert client.post(f"/quan-tri/nguoi-dung/{nd}/khoa", headers=qt, json={"khoa": True}).status_code == 200

    # Quản trị viên không tự gỡ quyền, không tự khoá.
    toi = client.get("/xac-thuc/toi", headers=qt).json()["nguoi_dung_id"]
    assert client.put(f"/quan-tri/nguoi-dung/{toi}/vai-tro", headers=qt, json=[]).status_code == 422
    assert client.post(f"/quan-tri/nguoi-dung/{toi}/khoa", headers=qt, json={"khoa": True}).status_code == 422


def test_phong_ban(client):
    qt = dang_nhap(client, "quantri@congty.vn")
    ma = f"PB_{uuid.uuid4().hex[:6].upper()}"
    r = client.post("/quan-tri/phong-ban", headers=qt, json={"ma_phong_ban": ma, "ten_phong_ban": "Phòng Thử"})
    assert r.status_code == 201, r.text
    pb = r.json()["phong_ban_id"]
    assert client.patch(f"/quan-tri/phong-ban/{pb}", headers=qt, json={"dang_hoat_dong": False}).json()["dang_hoat_dong"] is False
    # Phòng ban đã ngừng không làm phạm vi vai trò mới được.
    nd = client.post("/quan-tri/nguoi-dung", headers=qt, json={
        "ho_ten": "Phạm Vi Ngừng", "email": f"pv.{uuid.uuid4().hex[:8]}@congty.vn",
        "vai_tro": [{"ma_vai_tro": "tuyen_dung", "pham_vi_phong_ban_id": pb}]})
    assert nd.status_code == 422, nd.text
    assert client.post("/quan-tri/phong-ban", headers=qt, json={"ma_phong_ban": "chu thuong", "ten_phong_ban": "X"}
                       ).status_code == 422


def test_de_xuat_va_duyet_ky_nang(client):
    qt = dang_nhap(client, "quantri@congty.vn")
    cv = dang_nhap(client, "cvtuyendung@congty.vn")
    uv, _ = dang_ky(client)
    duoi = uuid.uuid4().hex[:6]
    assert client.post("/danh-muc/ky-nang/de-xuat", headers=uv, json={"ten": "X"}).status_code == 403
    assert client.post("/danh-muc/ky-nang/de-xuat", headers=cv, json={"ten": "python"}).json()["trang_thai"] == "da_co"
    a = client.post("/danh-muc/ky-nang/de-xuat", headers=cv, json={"ten": f"Airflow {duoi}"}).json()
    b = client.post("/danh-muc/ky-nang/de-xuat", headers=cv, json={"ten": f"Py Spark {duoi}"}).json()
    assert a["trang_thai"] == b["trang_thai"] == "da_de_xuat"
    # Chưa duyệt: chưa tìm thấy trong danh mục (không khai tiêu chí được).
    assert not client.get("/danh-muc/ky-nang", params={"q": f"Airflow {duoi}"}, headers=cv).json()
    ds = {k["ky_nang_id"]: k for k in client.get("/quan-tri/ky-nang-de-xuat", headers=qt).json()}
    assert ds[a["ky_nang_id"]]["nguoi_de_xuat"] == "Trần Thị Tuyển"
    assert client.get("/quan-tri/ky-nang-de-xuat", headers=cv).status_code == 403

    assert client.post(f"/quan-tri/ky-nang/{a['ky_nang_id']}/duyet", headers=qt, json={"hanh_dong": "duyet"}).status_code == 200
    assert [k["ten_chuan"] for k in client.get("/danh-muc/ky-nang", params={"q": f"Airflow {duoi}"}, headers=cv).json()] \
        == [f"Airflow {duoi}"]
    # Gộp: thành từ đồng nghĩa — tìm theo tên đề xuất ra kỹ năng có sẵn.
    python = next(k["ky_nang_id"] for k in client.get("/danh-muc/ky-nang", params={"q": "Python"}, headers=cv).json()
                  if k["ten_chuan"] == "Python")
    assert client.post(f"/quan-tri/ky-nang/{b['ky_nang_id']}/duyet", headers=qt,
                       json={"hanh_dong": "gop", "vao_ky_nang_id": python}).status_code == 200
    assert [k["ten_chuan"] for k in client.get("/danh-muc/ky-nang", params={"q": f"Py Spark {duoi}"}, headers=cv).json()] \
        == ["Python"]
    assert client.post(f"/quan-tri/ky-nang/{b['ky_nang_id']}/duyet", headers=qt,
                       json={"hanh_dong": "duyet"}).status_code == 404         # đã xử lý
    # Đề xuất lại tên đã gộp → trả kỹ năng có sẵn.
    assert client.post("/danh-muc/ky-nang/de-xuat", headers=cv, json={"ten": f"py spark {duoi}"}).json()["ten_chuan"] == "Python"


def test_tham_so_chi_sua_tham_so_co_tac_dung(client):
    qt = dang_nhap(client, "quantri@congty.vn")
    assert client.get("/quan-tri/tham-so", headers=dang_nhap(client, "cvtuyendung@congty.vn")).status_code == 403
    r = client.get("/quan-tri/tham-so", headers=qt).json()
    tt = {t["ma_tham_so"]: t for t in r["tham_so"]}
    assert {m for m, t in tt.items() if t["trang_thai"] == "sua_duoc"} == {
        "ai.nguong_do_tin_cay", "cham_diem.nguong_hien_thi", "luu_tru.so_thang_luu_ho_so", "luu_tru.so_ngay_giu_tep_lo_nhap"}
    assert tt["cham_diem.ty_le_ky_nang_bat_buoc"]["trang_thai"] == "co_dinh" and tt["cham_diem.ty_le_ky_nang_bat_buoc"]["ly_do"]
    assert "doc" not in tt["tep.dinh_dang_cho_phep"]["gia_tri"]       # giá trị mã nguồn dùng, không phải dòng mẫu cũ
    # Dòng dữ liệu mẫu không ai đọc: hiện là không có tác dụng.
    assert tt["tep.thoi_han_duong_dan_phut"]["trang_thai"] == "khong_dung"
    assert "sap_het_han_30_ngay" in r["luu_tru"]
    for ma, gt in (("cham_diem.nguong_hien_thi", {"phu_hop": 80, "rat_phu_hop": 60}), ("ai.nguong_do_tin_cay", 0.2),
                   ("luu_tru.so_thang_luu_ho_so", 6.5), ("cham_diem.ty_le_ky_nang_bat_buoc", 0.5),
                   ("tep.thoi_han_duong_dan_phut", 30)):
        assert client.put(f"/quan-tri/tham-so/{ma}", headers=qt, json={"gia_tri": gt}).status_code == 422, ma
    assert client.put("/quan-tri/tham-so/ai.nguong_do_tin_cay", headers=qt, json={"gia_tri": 0.8}).status_code == 200
    t = next(x for x in client.get("/quan-tri/tham-so", headers=qt).json()["tham_so"] if x["ma_tham_so"] == "ai.nguong_do_tin_cay")
    assert t["gia_tri"] == 0.8 and t["nguoi_sua"]
    assert client.put("/quan-tri/tham-so/ai.nguong_do_tin_cay", headers=qt, json={"gia_tri": 0.75}).status_code == 200


def test_don_dep_ho_so_het_han_xoa_tep_that(client, quan_tri, cv_mau):
    import sqlalchemy as sa

    from sang_loc.luu_tru import kho_tep
    from sang_loc.worker import don_dep

    uv, email = dang_ky(client)
    cv_id = client.post("/ho-so-cv", headers=uv, files={"tep": ("cu.pdf", cv_mau)}).json()["cv_id"]
    with quan_tri.begin() as k:
        khoa = k.execute(sa.text("SELECT khoa_luu_tru FROM ho_so.ho_so_cv WHERE cv_id = :c"), {"c": cv_id}).scalar_one()
        # Hoạt động lần cuối 3 năm trước, không có đơn nào → quá hạn lưu 24 tháng.
        k.execute(sa.text("UPDATE core.nguoi_dung SET ngay_tao = now() - interval '3 years', "
                          "lan_dang_nhap_cuoi = now() - interval '3 years' WHERE email = :e"), {"e": email})
        k.execute(sa.text("UPDATE ho_so.ho_so_cv SET ngay_tai_len = now() - interval '3 years', "
                          "trang_thai_boc_tach = 'that_bai', loi_gan_nhat = 'thử' WHERE cv_id = :c"), {"c": cv_id})
    assert kho_tep()._duong_dan(khoa).exists()
    kq = don_dep.chay()
    assert kq["so_ung_vien"] >= 1 and kq["so_tep_da_xoa"] >= 1, kq
    assert not kho_tep()._duong_dan(khoa).exists()
    with quan_tri.connect() as k:
        r = k.execute(sa.text("SELECT nd.ho_ten, nd.trang_thai::text, cv.ngay_xoa_tep IS NOT NULL AS da_xoa "
                              "FROM ho_so.ho_so_cv cv JOIN core.ung_vien uv USING (ung_vien_id) "
                              "JOIN core.nguoi_dung nd USING (nguoi_dung_id) WHERE cv.cv_id = :c"), {"c": cv_id}).one()
    assert r.ho_ten == "Đã ẩn danh" and r.trang_thai == "da_khoa" and r.da_xoa
    assert client.post("/xac-thuc/dang-nhap", json={"email": email, "mat_khau": "MatKhauRatDai@2026"}).status_code != 200
    assert don_dep.chay()["so_tep_da_xoa"] == 0          # chạy lại không làm gì thêm


def test_danh_muc_ky_nang_sua_tay(client, quan_tri):
    """0017: quản trị viên thêm / đổi tên / chuyển nhóm / ngừng kỹ năng, thêm / xoá từ đồng nghĩa, quản lý nhóm. Một chuỗi
    chỉ thuộc một kỹ năng; mọi thay đổi vào nhật ký."""
    import sqlalchemy as sa

    qt = dang_nhap(client, "quantri@congty.vn")
    cv = dang_nhap(client, "cvtuyendung@congty.vn")
    duoi = uuid.uuid4().hex[:6]
    assert client.get("/quan-tri/ky-nang", headers=cv).status_code == 403
    assert client.post("/quan-tri/ky-nang", headers=cv, json={"ten_chuan": f"X {duoi}"}).status_code == 403

    nhom = client.post("/quan-tri/nhom-ky-nang", headers=qt,
                       json={"ma_nhom": f"thu_{duoi}", "ten_nhom": f"Nhóm thử {duoi}", "thu_tu_hien_thi": 90})
    assert nhom.status_code == 201, nhom.text
    nhom_id = nhom.json()["nhom_id"]
    k = client.post("/quan-tri/ky-nang", headers=qt, json={"ten_chuan": f"Dagster {duoi}", "nhom_id": nhom_id})
    assert k.status_code == 201 and k.json()["ten_nhom"] == f"Nhóm thử {duoi}", k.text
    kid = k.json()["ky_nang_id"]
    # Trùng tên chuẩn có sẵn (không phân biệt dấu / hoa thường) hoặc từ đồng nghĩa của kỹ năng khác → 409.
    assert client.post("/quan-tri/ky-nang", headers=qt, json={"ten_chuan": "PYTHON"}).json()["loi"]["ma"] == "trung_ten"
    r = client.post(f"/quan-tri/ky-nang/{kid}/tu-dong-nghia", headers=qt, json={"tu_dong_nghia": f"dagster-io {duoi}"})
    assert r.status_code == 201 and [t["tu_dong_nghia"] for t in r.json()["tu_dong_nghia"]] == [f"dagster-io {duoi}"]
    tdn_id = r.json()["tu_dong_nghia"][0]["tu_dong_nghia_id"]
    assert client.post(f"/quan-tri/ky-nang/{kid}/tu-dong-nghia", headers=qt,
                       json={"tu_dong_nghia": "python"}).json()["loi"]["ma"] == "trung_ten"
    assert client.post(f"/quan-tri/ky-nang/{kid}/tu-dong-nghia", headers=qt,
                       json={"tu_dong_nghia": f"DAGSTER {duoi}"}).json()["loi"]["ma"] == "trung_ten"   # tên chính nó
    assert client.post("/quan-tri/ky-nang", headers=qt,
                       json={"ten_chuan": f"Dagster-IO {duoi}"}).json()["loi"]["ma"] == "trung_ten"     # từ đồng nghĩa
    # Tìm theo từ đồng nghĩa, không dấu; chuyên viên thấy ngay ở màn hình tiêu chí.
    ds = client.get("/quan-tri/ky-nang", headers=qt, params={"q": f"dagster-io {duoi}"}).json()
    assert ds["tong"] == 1 and ds["ky_nang"][0]["ky_nang_id"] == kid and ds["ghi_chu"]
    assert [x["ten_chuan"] for x in client.get("/danh-muc/ky-nang", params={"q": f"Dagster {duoi}"}, headers=cv).json()] \
        == [f"Dagster {duoi}"]

    # Đổi tên, bỏ nhóm, ngừng dùng → biến khỏi danh mục của chuyên viên, vẫn thấy ở bộ lọc "ngừng".
    r = client.patch(f"/quan-tri/ky-nang/{kid}", headers=qt,
                     json={"ten_chuan": f"Dagster OSS {duoi}", "nhom_id": None, "dang_hoat_dong": False})
    assert r.status_code == 200 and r.json()["ten_nhom"] is None and not r.json()["dang_hoat_dong"], r.text
    assert not client.get("/danh-muc/ky-nang", params={"q": f"Dagster {duoi}"}, headers=cv).json()
    assert client.get("/quan-tri/ky-nang", headers=qt, params={"q": f"Dagster OSS {duoi}"}).json()["tong"] == 0
    assert client.get("/quan-tri/ky-nang", headers=qt,
                      params={"q": f"Dagster OSS {duoi}", "trang_thai": "ngung"}).json()["tong"] == 1
    assert client.delete(f"/quan-tri/tu-dong-nghia/{tdn_id}", headers=qt).json()["tu_dong_nghia"] == []
    assert client.delete(f"/quan-tri/tu-dong-nghia/{tdn_id}", headers=qt).status_code == 404

    # Nhóm: còn kỹ năng thì không xoá được.
    k2 = client.post("/quan-tri/ky-nang", headers=qt, json={"ten_chuan": f"Prefect {duoi}", "nhom_id": nhom_id}).json()
    assert client.delete(f"/quan-tri/nhom-ky-nang/{nhom_id}", headers=qt).json()["loi"]["ma"] == "nhom_con_ky_nang"
    assert client.patch(f"/quan-tri/ky-nang/{k2['ky_nang_id']}", headers=qt, json={"nhom_id": None}).status_code == 200
    assert client.patch(f"/quan-tri/nhom-ky-nang/{nhom_id}", headers=qt, json={"ten_nhom": "Đổi tên"}).json()["ten_nhom"] == "Đổi tên"
    assert client.delete(f"/quan-tri/nhom-ky-nang/{nhom_id}", headers=qt).status_code == 204
    with quan_tri.connect() as c:
        assert c.execute(sa.text("SELECT count(*) FROM audit.nhat_ky_hoat_dong WHERE doi_tuong = 'danh_muc.ky_nang' "
                                 "AND doi_tuong_id = :k"), {"k": kid}).scalar() >= 2
        assert c.execute(sa.text("SELECT count(*) FROM audit.nhat_ky_hoat_dong WHERE doi_tuong = 'danh_muc.tu_dong_nghia' "
                                 "AND doi_tuong_id = :t AND hanh_dong = 'xoa'"), {"t": tdn_id}).scalar() == 1


def test_tham_so_giu_tep_lo_nhap(client):
    qt = dang_nhap(client, "quantri@congty.vn")
    t = next(x for x in client.get("/quan-tri/tham-so", headers=qt).json()["tham_so"]
             if x["ma_tham_so"] == "luu_tru.so_ngay_giu_tep_lo_nhap")
    assert t["trang_thai"] == "sua_duoc" and t["gia_tri"] == 30
    assert client.put("/quan-tri/tham-so/luu_tru.so_ngay_giu_tep_lo_nhap", headers=qt, json={"gia_tri": 3}).status_code == 422
    assert client.put("/quan-tri/tham-so/luu_tru.so_ngay_giu_tep_lo_nhap", headers=qt, json={"gia_tri": 30}).status_code == 200
