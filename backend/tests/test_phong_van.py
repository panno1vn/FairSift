"""Lịch phỏng vấn, phiếu đánh giá, quyết định, thông báo, báo cáo (kế hoạch cải tiến đợt 2, giai đoạn 3).

Máy trạng thái lịch: bảng ``trang_thai.CHUYEN_LICH`` và trigger ``kiem_tra_trang_thai_lich()`` phải cho đúng cùng một tập
mũi tên (như phép thử 440 cặp của đơn). Luồng đầy đủ đi qua API; chỉ hai chỗ dùng superuser: bỏ qua bước chấm của
worker, và lùi giờ phỏng vấn về quá khứ để viết được phiếu.
"""
from __future__ import annotations

import datetime as dt
import itertools
import random
import re

import sqlalchemy as sa

from sang_loc.csdl import giao_dich
from sang_loc.trang_thai import duoc_chuyen_lich

from .conftest import QUAN_TRI_URL, dang_ky, tep_docx
from .test_luong_nghiep_vu import _tao_tin_dang_dang
from .test_thu import _thu, hop_thu  # noqa: F401 — hop_thu là fixture

TRANG_THAI_LICH = ("da_len_lich", "cho_xac_nhan", "da_xac_nhan", "doi_lich", "hoan_thanh", "ung_vien_vang", "da_huy")


def _sau(ngay: float) -> str:
    return (dt.datetime.now(dt.UTC) + dt.timedelta(days=ngay)).isoformat()


def _gio_ngau_nhien() -> dt.datetime:
    """Giờ phỏng vấn xa và ngẫu nhiên: database thử giữ lịch của các lần chạy trước, cùng hai người phỏng vấn mẫu —
    giờ cố định sẽ trùng lịch cũ."""
    return (dt.datetime.now(dt.UTC) + dt.timedelta(days=random.randint(30, 3000), minutes=random.randint(0, 1440))
            ).replace(second=0, microsecond=0)


def _don_vao_phong_van(client, quan_tri, vt, uv=None):
    if uv is None:
        uv, _ = dang_ky(client)
    cv_id = client.post("/ho-so-cv", headers=uv, files={"tep": ("cv.docx", tep_docx("CV thử phỏng vấn"))}).json()["cv_id"]
    don_id = client.post("/don", headers=uv, json={"vi_tri_id": vt, "cv_id": cv_id}).json()["don_id"]
    with quan_tri.begin() as k:   # bỏ qua bước chấm của worker (có phép thử riêng)
        k.execute(sa.text("UPDATE tuyen_dung.don_ung_tuyen SET trang_thai = 'da_cham_diem' WHERE don_id = :id"),
                  {"id": don_id})
    return uv, don_id


def _id(quan_tri, email: str) -> str:
    with quan_tri.connect() as k:
        return str(k.execute(sa.text("SELECT nguoi_dung_id FROM core.nguoi_dung WHERE email = :e"), {"e": email}).scalar_one())


def test_bang_lich_python_trung_trigger(client, quan_tri):
    vt, cv, _ = _tao_tin_dang_dang(client)
    uv, don_id = _don_vao_phong_van(client, quan_tri, vt)
    id_cv, id_truong = _id(quan_tri, "cvtuyendung@congty.vn"), _id(quan_tri, "truongbp.cntt@congty.vn")
    with quan_tri.begin() as k:
        email = k.execute(sa.text("SELECT nd.email FROM tuyen_dung.don_ung_tuyen d JOIN core.ung_vien uv USING (ung_vien_id) "
                                  "JOIN core.nguoi_dung nd USING (nguoi_dung_id) WHERE d.don_id = :d"), {"d": don_id}).scalar()
        # Lịch đã qua giờ, có một phiếu: mũi tên "xong" / "vắng" chỉ còn phụ thuộc vào vai trò.
        lich = k.execute(sa.text("""
            INSERT INTO tuyen_dung.lich_phong_van (don_id, thoi_gian_bat_dau, hinh_thuc, dia_diem_hoac_link, nguoi_tao_id)
            VALUES (:d, now() - interval '1 day', 'truc_tiep', 'P1', :cv) RETURNING lich_id"""),
            {"d": don_id, "cv": id_cv}).scalar_one()
        k.execute(sa.text("INSERT INTO tuyen_dung.nguoi_phong_van (lich_id, nguoi_dung_id) VALUES (:l, :n)"),
                  {"l": lich, "n": id_truong})
        k.execute(sa.text("""INSERT INTO tuyen_dung.danh_gia_phong_van (lich_id, nguoi_danh_gia_id, diem_chuyen_mon,
                                 diem_thai_do, nhan_xet, de_xuat) VALUES (:l, :n, 7, 7, 'Phiếu cho phép thử', 'tuyen')"""),
                  {"l": lich, "n": id_truong})
        id_uv = k.execute(sa.text("SELECT nguoi_dung_id FROM core.nguoi_dung WHERE email = :e"), {"e": email}).scalar()
    nguoi = {"dis_ung_vien": id_uv, "dis_tuyen_dung": id_cv, "dis_truong_bo_phan": id_truong}
    lech = []
    for role, (tu, den) in itertools.product(nguoi, itertools.permutations(TRANG_THAI_LICH, 2)):
        with quan_tri.begin() as k:
            k.execute(sa.text("UPDATE tuyen_dung.lich_phong_van SET trang_thai = CAST(:t AS tuyen_dung.e_trang_thai_lich) "
                              "WHERE lich_id = :l"), {"t": tu, "l": lich})
        try:
            with giao_dich(role, nguoi[role]) as kn:
                so = kn.execute(sa.text("UPDATE tuyen_dung.lich_phong_van SET trang_thai = "
                                        "CAST(:t AS tuyen_dung.e_trang_thai_lich) WHERE lich_id = :l"),
                                {"t": den, "l": lich}).rowcount
            db_cho = so == 1
        except sa.exc.DBAPIError as e:
            # 23514: trigger chặn mũi tên; 42501: role không có quyền UPDATE (trưởng bộ phận chỉ đọc lịch).
            assert getattr(e.orig, "sqlstate", None) in ("23514", "42501"), e
            db_cho = False
        if db_cho != duoc_chuyen_lich(role, tu, den):
            lech.append((role, tu, den, db_cho))
    assert not lech, f"{len(lech)} mũi tên lịch lệch giữa Python và database: {lech[:6]}"


def test_luong_phong_van_den_quyet_dinh(client, quan_tri, hop_thu):   # noqa: F811
    vt, cv, truong = _tao_tin_dang_dang(client)
    uv, don_id = _don_vao_phong_van(client, quan_tri, vt)
    email_uv = client.get("/xac-thuc/toi", headers=uv).json()["email"]
    assert client.post(f"/don/{don_id}/trang-thai", headers=cv, json={"trang_thai": "vao_vong_phong_van"}).status_code == 200

    chon = client.get(f"/vi-tri/{vt}/nguoi-phong-van", headers=cv).json()
    assert {c["email"] for c in chon} == {"cvtuyendung@congty.vn", "truongbp.cntt@congty.vn"}
    id_cv = next(c["nguoi_dung_id"] for c in chon if c["email"] == "cvtuyendung@congty.vn")
    id_truong = next(c["nguoi_dung_id"] for c in chon if c["email"] == "truongbp.cntt@congty.vn")
    gio = _gio_ngau_nhien()
    lich = {"thoi_gian_bat_dau": gio.isoformat(), "thoi_luong_phut": 45, "hinh_thuc": "truc_tuyen",
            "dia_diem_hoac_link": "https://meet.example/pv-1", "ghi_chu": "Chuẩn bị chia sẻ màn hình",
            "nguoi_phong_van": [{"nguoi_dung_id": id_cv, "vai_tro_phong_van": "chu_tri"},
                                {"nguoi_dung_id": id_truong}]}
    # Giờ đã qua, người ngoài phạm vi: bị chặn trước khi chạm database.
    assert client.post(f"/don/{don_id}/lich-phong-van", headers=cv,
                       json={**lich, "thoi_gian_bat_dau": _sau(-1)}).json()["loi"]["ma"] == "gio_da_qua"
    r = client.post(f"/don/{don_id}/lich-phong-van", headers=cv, json=lich)
    assert r.status_code == 201 and r.json()["trang_thai"] == "cho_xac_nhan" and r.json()["lan_moi"] == 1, r.text
    lich_id = r.json()["lich_id"]
    assert client.post(f"/don/{don_id}/lich-phong-van", headers=cv, json=lich).json()["loi"]["ma"] == "con_lich_mo"

    # Thư mời có tệp .ics; không có điểm.
    m = _thu(hop_thu(), email_uv, "Mời phỏng vấn")
    phan = {p.get_content_type(): p for p in m.walk()}
    ics = phan["text/calendar"].get_content()
    assert "METHOD:REQUEST" in ics and f"UID:{lich_id}@" in ics and "SEQUENCE:1" in ics and "meet.example" in ics
    van_ban = m.get_body(("plain",)).get_content()
    assert "Chuẩn bị chia sẻ màn hình" in van_ban
    assert not re.search(r"\d+\s*/\s*100|điểm số|thứ hạng|xếp hạng", van_ban, re.I)
    _thu(hop_thu(), "truongbp.cntt@congty.vn", "Phân công phỏng vấn")

    # Ứng viên: thấy lịch (không thấy người phỏng vấn), xin đổi → chuyên viên có thông báo.
    cua_toi = client.get("/lich-phong-van/cua-toi", headers=uv).json()
    assert len(cua_toi) == 1 and cua_toi[0]["chuyen_duoc"] == ["da_xac_nhan", "doi_lich"]
    assert "nguoi_phong_van" not in cua_toi[0] and "nguoi_tao_id" not in cua_toi[0]
    assert client.post(f"/lich-phong-van/{lich_id}/xin-doi", headers=uv, json={"loi_nhan": "Hôm đó tôi đi công tác"}
                       ).status_code == 200
    tb = client.get("/thong-bao", headers=cv).json()
    assert tb["chua_doc"] >= 1 and any("đi công tác" in t["noi_dung"] for t in tb["ds"])
    # Xếp lại giờ + gửi lại thư (SEQUENCE 2), ứng viên xác nhận.
    r = client.put(f"/lich-phong-van/{lich_id}", headers=cv,
                   json={**lich, "thoi_gian_bat_dau": (gio + dt.timedelta(days=1)).isoformat()})
    assert r.status_code == 200 and r.json()["trang_thai"] == "cho_xac_nhan" and r.json()["lan_moi"] == 2, r.text
    assert "SEQUENCE:2" in {p.get_content_type(): p for p in _thu(hop_thu(), email_uv, "Lịch phỏng vấn mới").walk()
                            }["text/calendar"].get_content()
    assert client.post(f"/lich-phong-van/{lich_id}/xac-nhan", headers=uv, json={}).status_code == 200

    # Chưa tới giờ: chưa viết phiếu được, chưa "xong" được.
    phieu = {"diem_chuyen_mon": 8, "diem_thai_do": 9, "diem_giao_tiep": 7, "nhan_xet": "Hiểu sâu về API, trả lời rõ",
             "de_xuat": "tuyen"}
    assert client.put(f"/lich-phong-van/{lich_id}/danh-gia", headers=truong, json=phieu).status_code == 422
    with quan_tri.begin() as k:
        k.execute(sa.text("UPDATE tuyen_dung.lich_phong_van SET thoi_gian_bat_dau = now() - interval '2 hours' "
                          "WHERE lich_id = :l"), {"l": lich_id})
    assert client.post(f"/lich-phong-van/{lich_id}/trang-thai", headers=cv,
                       json={"trang_thai": "hoan_thanh"}).status_code == 422          # chưa có phiếu
    assert client.put(f"/lich-phong-van/{lich_id}/danh-gia", headers=truong, json=phieu).status_code == 200
    assert client.post(f"/lich-phong-van/{lich_id}/trang-thai", headers=cv, json={"trang_thai": "hoan_thanh"}
                       ).status_code == 200
    assert client.post(f"/don/{don_id}/trang-thai", headers=cv, json={"trang_thai": "da_phong_van"}).status_code == 200

    # Trúng tuyển chỉ qua quyết định của trưởng bộ phận, có phiếu trước mặt.
    assert client.post(f"/don/{don_id}/trang-thai", headers=truong,
                       json={"trang_thai": "trung_tuyen"}).json()["loi"]["ma"] == "can_quyet_dinh"
    pv = client.get(f"/don/{don_id}/phong-van", headers=truong).json()
    assert pv["quyet_dinh_duoc"] is True and pv["lich"][0]["phieu"][0]["nguoi_danh_gia"] == "Lê Minh Trưởng"
    assert {n["ho_ten"] for n in pv["lich"][0]["nguoi_phong_van"]} == {"Trần Thị Tuyển", "Lê Minh Trưởng"}
    qd = {"ket_qua": "trung_tuyen", "ly_do": "Phiếu đánh giá tốt, phù hợp nhóm", "gui_thu": True}
    assert client.post(f"/don/{don_id}/quyet-dinh", headers=truong, json=qd).status_code == 422   # thiếu lương
    assert client.post(f"/don/{don_id}/quyet-dinh", headers=cv, json=qd).status_code == 403
    r = client.post(f"/don/{don_id}/quyet-dinh", headers=truong,
                    json={**qd, "muc_luong_de_xuat": 30000000, "ngay_du_kien_nhan_viec": "2026-11-16"})
    assert r.status_code == 201, r.text
    assert r.json()["trang_thai"] == "trung_tuyen" and float(r.json()["diem_phong_van"]) == 8.0 and r.json()["da_xep_thu"]
    assert client.post(f"/don/{don_id}/quyet-dinh", headers=truong,
                       json={**qd, "muc_luong_de_xuat": 1}).status_code == 409
    # Phiếu khoá sau quyết định.
    assert client.put(f"/lich-phong-van/{lich_id}/danh-gia", headers=truong, json=phieu).status_code == 422

    # Ứng viên: thấy ngày nhận việc, đồng ý nhận việc; thông báo kết quả; không có điểm ở đâu cả.
    d = next(x for x in client.get("/don/cua-toi", headers=uv).json() if x["don_id"] == don_id)
    assert d["ngay_du_kien_nhan_viec"] == "2026-11-16" and "diem_phong_van" not in d
    assert client.post(f"/don/{don_id}/nhan-viec", headers=uv).status_code == 200
    tb = client.get("/thong-bao", headers=uv).json()
    assert {"moi_phong_van", "ket_qua"} <= {t["loai_thong_bao"] for t in tb["ds"]}
    assert client.post("/thong-bao/da-doc-het", headers=uv).status_code == 200
    assert client.get("/thong-bao", headers=uv).json()["chua_doc"] == 0

    # Báo cáo: phễu đếm đúng; CSV có BOM cho Excel.
    p = next(x for x in client.get("/bao-cao/pheu", headers=cv).json() if x["vi_tri_id"] == vt)
    assert (p["so_ho_so"], p["so_vao_phong_van"], p["so_da_phong_van"], p["so_trung_tuyen"], p["so_duoc_moi"]) == (1, 1, 1, 1, 1)
    r = client.get("/bao-cao/pheu.csv", headers=cv)
    assert r.status_code == 200 and r.text.startswith("﻿Mã tin,") and "text/csv" in r.headers["content-type"]
    assert any(n["nguon_ung_tuyen"] == "trang_cong_ty" for n in client.get("/bao-cao/nguon", headers=truong).json())
    assert client.get("/bao-cao/pheu", headers=uv).status_code == 403


def test_trung_gio_nguoi_phong_van_va_huy(client, quan_tri, hop_thu):   # noqa: F811
    vt, cv, _ = _tao_tin_dang_dang(client)
    id_truong = _id(quan_tri, "truongbp.cntt@congty.vn")
    don = []
    for _ in range(2):
        uv, don_id = _don_vao_phong_van(client, quan_tri, vt)
        client.post(f"/don/{don_id}/trang-thai", headers=cv, json={"trang_thai": "vao_vong_phong_van"})
        don.append((uv, don_id))
    gio = _gio_ngau_nhien()
    lich = {"thoi_gian_bat_dau": gio.isoformat(), "thoi_luong_phut": 60, "hinh_thuc": "truc_tiep",
            "dia_diem_hoac_link": "Phòng họp 2", "nguoi_phong_van": [{"nguoi_dung_id": id_truong}]}
    l1 = client.post(f"/don/{don[0][1]}/lich-phong-van", headers=cv, json=lich).json()["lich_id"]
    r = client.post(f"/don/{don[1][1]}/lich-phong-van", headers=cv,
                    json={**lich, "thoi_gian_bat_dau": (gio + dt.timedelta(minutes=30)).isoformat()})
    assert r.status_code == 409 and r.json()["loi"]["ma"] == "trung_lich" and "Lê Minh Trưởng" in r.json()["loi"]["thong_diep"]
    # Huỷ buổi thứ nhất: trả giờ cho người phỏng vấn, ứng viên nhận thư huỷ (.ics METHOD:CANCEL).
    assert client.post(f"/lich-phong-van/{l1}/trang-thai", headers=cv, json={"trang_thai": "da_huy"}).status_code == 200
    email = client.get("/xac-thuc/toi", headers=don[0][0]).json()["email"]
    ics = {p.get_content_type(): p for p in _thu(hop_thu(), email, "Huỷ lịch phỏng vấn").walk()}["text/calendar"]
    assert "METHOD:CANCEL" in ics.get_content() and "SEQUENCE:2" in ics.get_content()
    r = client.post(f"/don/{don[1][1]}/lich-phong-van", headers=cv,
                    json={**lich, "thoi_gian_bat_dau": (gio + dt.timedelta(minutes=30)).isoformat()})
    assert r.status_code == 201, r.text
    # Đơn thứ nhất đặt lại được vòng 1 sau khi huỷ.
    r = client.post(f"/don/{don[0][1]}/lich-phong-van", headers=cv,
                    json={**lich, "thoi_gian_bat_dau": (gio + dt.timedelta(days=1)).isoformat(), "gui_thu_moi": False})
    assert r.status_code == 201 and r.json()["vong_phong_van"] == 1 and r.json()["trang_thai"] == "da_len_lich", r.text
    # Chưa có buổi nào xong: chưa sang "đã phỏng vấn" được.
    assert client.post(f"/don/{don[0][1]}/trang-thai", headers=cv,
                       json={"trang_thai": "da_phong_van"}).json()["loi"]["ma"] == "chua_phong_van"


def test_mau_thu_phong_van():
    from sang_loc.cau_hinh import cau_hinh
    from sang_loc.gui_thu import mau
    ch = cau_hinh().model_copy(update={"dia_chi_giao_dien": "https://cv.congty.vn", "ten_cong_ty": "Công ty A, B",
                                       "email_gui_tu": "tuyendung@congty.vn"})
    d = {"ho_ten": "Nguyễn Văn A", "tieu_de": "Kỹ sư dữ liệu", "lich_id": "L1", "don_id": "D1", "vong": 1, "lan_moi": 1,
         "bat_dau": "2026-10-20T02:30:00Z", "bat_dau_hien_thi": "09:30, thứ Ba 20/10/2026", "thoi_luong_phut": 60,
         "hinh_thuc": "truc_tiep", "dia_diem": "Phòng họp tầng 5, 18 Láng Hạ, Hà Nội — gặp lễ tân để nhận thẻ khách",
         "ung_vien": "Nguyễn Văn A", "vai_tro_phong_van": "chu_tri"}
    for loai, chu in (("moi_phong_van", "Mời phỏng vấn"), ("phan_cong_phong_van", "Phân công phỏng vấn"),
                      ("huy_phong_van", "Huỷ lịch phỏng vấn")):
        t = mau.dung(loai, d, ch, None, "a@email.vn")
        assert chu in t.tieu_de and "09:30, thứ Ba 20/10/2026" in t.van_ban() + t.html() and t.lich
        dong = t.lich.split("\r\n")
        assert all(len(x.encode()) <= 75 for x in dong), "dòng .ics dài hơn 75 octet"
        assert "DTSTART:20261020T023000Z" in dong and 'ORGANIZER;CN="Công ty A, B":mailto:tuyendung@congty.vn' in dong
    assert "chủ trì" in mau.dung("phan_cong_phong_van", d, ch, None, "b@congty.vn").van_ban()


def test_du_phong_roi_chot_va_bao_cao_xlsx(client, quan_tri):
    """Dự phòng (0017): đơn giữ ở "đã phỏng vấn", ứng viên không thấy gì; chốt sau thành trúng tuyển bằng chính endpoint
    quyết định; phễu đếm dự phòng; tệp Excel hai trang tính."""
    import io
    import zipfile

    vt, cv, truong = _tao_tin_dang_dang(client)
    uv, don_id = _don_vao_phong_van(client, quan_tri, vt)
    id_cv, id_truong = _id(quan_tri, "cvtuyendung@congty.vn"), _id(quan_tri, "truongbp.cntt@congty.vn")
    with quan_tri.begin() as k:   # phỏng vấn xong, có phiếu — luồng đầy đủ có phép thử riêng ở trên
        k.execute(sa.text("UPDATE tuyen_dung.don_ung_tuyen SET trang_thai = 'da_phong_van' WHERE don_id = :d"), {"d": don_id})
        lich = k.execute(sa.text("""
            INSERT INTO tuyen_dung.lich_phong_van (don_id, thoi_gian_bat_dau, hinh_thuc, dia_diem_hoac_link, nguoi_tao_id,
                                                   trang_thai)
            VALUES (:d, now() - interval '1 day', 'truc_tiep', 'P1', :cv, 'hoan_thanh') RETURNING lich_id"""),
            {"d": don_id, "cv": id_cv}).scalar_one()
        k.execute(sa.text("INSERT INTO tuyen_dung.nguoi_phong_van (lich_id, nguoi_dung_id) VALUES (:l, :n)"),
                  {"l": lich, "n": id_truong})
        k.execute(sa.text("""INSERT INTO tuyen_dung.danh_gia_phong_van (lich_id, nguoi_danh_gia_id, diem_chuyen_mon,
                                 diem_thai_do, nhan_xet, de_xuat) VALUES (:l, :n, 7, 8, 'Ổn, xếp sau một người', 'can_can_nhac')"""),
                  {"l": lich, "n": id_truong})

    r = client.post(f"/don/{don_id}/quyet-dinh", headers=truong,
                    json={"ket_qua": "du_phong", "ly_do": "Xếp sau người trúng tuyển, giữ dự phòng", "gui_thu": True})
    assert r.status_code == 201 and r.json()["trang_thai"] == "da_phong_van" and "da_xep_thu" not in r.json(), r.text
    assert client.post(f"/don/{don_id}/quyet-dinh", headers=truong,
                       json={"ket_qua": "du_phong", "ly_do": "Dự phòng lần hai"}).json()["loi"]["ma"] == "da_du_phong"
    pv = client.get(f"/don/{don_id}/phong-van", headers=truong).json()
    assert pv["quyet_dinh"]["ket_qua"] == "du_phong" and pv["quyet_dinh_duoc"] is True
    # Ứng viên: đơn vẫn "đã phỏng vấn", không có gì về dự phòng.
    d = next(x for x in client.get("/don/cua-toi", headers=uv).json() if x["don_id"] == don_id)
    assert d["trang_thai"] == "da_phong_van" and d.get("ngay_du_kien_nhan_viec") is None
    p = next(x for x in client.get("/bao-cao/pheu", headers=cv).json() if x["vi_tri_id"] == vt)
    assert (p["so_du_phong"], p["so_trung_tuyen"]) == (1, 0)

    # Chốt: chuyên viên không được; trưởng bộ phận chốt trúng tuyển → đơn trúng tuyển, ngày quyết định là lúc chốt.
    chot = {"ket_qua": "trung_tuyen", "ly_do": "Người trúng tuyển từ chối, gọi người dự phòng",
            "muc_luong_de_xuat": 20000000}
    assert client.post(f"/don/{don_id}/quyet-dinh", headers=cv, json=chot).status_code == 403
    r = client.post(f"/don/{don_id}/quyet-dinh", headers=truong, json=chot)
    assert r.status_code == 201 and r.json()["trang_thai"] == "trung_tuyen", r.text
    assert client.post(f"/don/{don_id}/quyet-dinh", headers=truong, json=chot).status_code == 409
    assert client.get(f"/don/{don_id}/phong-van", headers=truong).json()["quyet_dinh_duoc"] is False
    p = next(x for x in client.get("/bao-cao/pheu", headers=cv).json() if x["vi_tri_id"] == vt)
    assert (p["so_du_phong"], p["so_trung_tuyen"]) == (0, 1)
    with quan_tri.connect() as k:   # nhật ký giữ bản dự phòng cũ
        assert k.execute(sa.text("""SELECT count(*) FROM audit.nhat_ky_hoat_dong WHERE doi_tuong = 'tuyen_dung.quyet_dinh_tuyen_dung'
                                     AND hanh_dong = 'sua' AND du_lieu_cu ->> 'ket_qua' = 'du_phong'
                                     AND du_lieu_cu ->> 'don_id' = :d"""), {"d": don_id}).scalar() == 1

    # Excel: hai trang tính, ô số là số, có cột Dự phòng.
    r = client.get("/bao-cao/bao-cao.xlsx", headers=cv)
    assert r.status_code == 200 and "spreadsheetml" in r.headers["content-type"]
    z = zipfile.ZipFile(io.BytesIO(r.content))
    assert {"xl/worksheets/sheet1.xml", "xl/worksheets/sheet2.xml"} <= set(z.namelist())
    trang1 = z.read("xl/worksheets/sheet1.xml").decode()
    assert "Dự phòng" in trang1 and "<v>1</v>" in trang1
    assert "Phễu theo tin" in z.read("xl/workbook.xml").decode()
    assert client.get("/bao-cao/bao-cao.xlsx", headers=uv).status_code == 403


def test_loai_sau_phong_van_chi_qua_quyet_dinh(client, quan_tri):
    """0019 (rà soát nghiệp vụ, L3): đơn đã phỏng vấn chỉ sang không trúng tuyển bằng quyết định của trưởng bộ phận —
    chuyên viên không còn mũi tên này, trưởng bộ phận không đổi thẳng trạng thái được; loại ở vòng hồ sơ vẫn bấm được."""
    vt, cv, truong = _tao_tin_dang_dang(client)
    _, don_id = _don_vao_phong_van(client, quan_tri, vt)
    id_cv, id_truong = _id(quan_tri, "cvtuyendung@congty.vn"), _id(quan_tri, "truongbp.cntt@congty.vn")
    with quan_tri.begin() as k:   # phỏng vấn xong, có phiếu
        k.execute(sa.text("UPDATE tuyen_dung.don_ung_tuyen SET trang_thai = 'da_phong_van' WHERE don_id = :d"), {"d": don_id})
        lich = k.execute(sa.text("""
            INSERT INTO tuyen_dung.lich_phong_van (don_id, thoi_gian_bat_dau, hinh_thuc, dia_diem_hoac_link, nguoi_tao_id,
                                                   trang_thai)
            VALUES (:d, now() - interval '1 day', 'truc_tiep', 'P1', :cv, 'hoan_thanh') RETURNING lich_id"""),
            {"d": don_id, "cv": id_cv}).scalar_one()
        k.execute(sa.text("INSERT INTO tuyen_dung.nguoi_phong_van (lich_id, nguoi_dung_id) VALUES (:l, :n)"),
                  {"l": lich, "n": id_truong})
        k.execute(sa.text("""INSERT INTO tuyen_dung.danh_gia_phong_van (lich_id, nguoi_danh_gia_id, diem_chuyen_mon,
                                 diem_thai_do, nhan_xet, de_xuat) VALUES (:l, :n, 4, 6, 'Chưa vững phần cốt lõi', 'khong_tuyen')"""),
                  {"l": lich, "n": id_truong})

    ct = client.get(f"/don/{don_id}", headers=cv).json()
    assert ct["chuyen_duoc"] == [], ct["chuyen_duoc"]
    r = client.post(f"/don/{don_id}/trang-thai", headers=cv, json={"trang_thai": "khong_trung_tuyen"})
    assert r.status_code == 409 and r.json()["loi"]["ma"] == "chuyen_trang_thai_sai", r.text
    r = client.post(f"/don/{don_id}/trang-thai", headers=truong, json={"trang_thai": "khong_trung_tuyen"})
    assert r.status_code == 409 and r.json()["loi"]["ma"] == "can_quyet_dinh", r.text
    r = client.post(f"/don/{don_id}/quyet-dinh", headers=truong,
                    json={"ket_qua": "khong_trung_tuyen", "ly_do": "Phiếu phỏng vấn cho thấy chưa vững phần cốt lõi"})
    assert r.status_code == 201 and r.json()["trang_thai"] == "khong_trung_tuyen", r.text

    # Vòng hồ sơ: chuyên viên vẫn loại được, không cần quyết định.
    _, don2 = _don_vao_phong_van(client, quan_tri, vt)
    assert client.post(f"/don/{don2}/trang-thai", headers=cv, json={"trang_thai": "khong_trung_tuyen"}).status_code == 200
