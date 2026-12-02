"""Nhập CV từ hộp thư tuyển dụng (migration 0018): thư có mã tin → lô nhập nguồn email → worker đọc liên hệ → chuyên
viên xác nhận như lô tự tải lên. Hộp thư IMAP thay bằng ``HopThuGia`` (cùng ba hàm ``uid_thu`` / ``doc`` / ``chuyen``);
phần ``imaplib`` thử tay với Gmail thật (nhật ký mục 47). Phân quyền ở database: phép thử 37 của ``kiem_thu_rls.sql``.
"""
from __future__ import annotations

import base64
import uuid
from email.message import EmailMessage

import sqlalchemy as sa

from sang_loc.cau_hinh import cau_hinh
from sang_loc.luu_tru import kho_tep
from sang_loc.worker import doc_hop_thu
from sang_loc.worker.doc_hop_thu import tach_thu

from .conftest import tep_docx
from .test_luong_nghiep_vu import _tao_tin_dang_dang
from .test_nhap_cv import _cv
from .test_worker import _chay_het, tai_nguyen  # noqa: F401 — fixture dùng chung

# PNG 1×1 — kiểu logo trong chữ ký thư.
LOGO = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")


def _thu(tieu_de: str, *dinh_kem: tuple[str, bytes], logo: bool = False) -> bytes:
    m = EmailMessage()
    m["From"] = "ung.vien@email.vn"
    m["To"] = "tuyendung@congty.vn"
    m["Subject"] = tieu_de
    m["Date"] = "Fri, 27 Nov 2026 20:05:00 +0700"
    m.set_content("Em gửi CV ứng tuyển, mong anh chị xem xét.")
    if logo:
        m.add_related(LOGO, maintype="image", subtype="png", cid="<logo>")
    for ten, du_lieu in dinh_kem:
        m.add_attachment(du_lieu, maintype="application", subtype="octet-stream", filename=ten)
    return m.as_bytes()


class HopThuGia:
    def __init__(self, *thu: bytes):
        self.thu = {str(i + 1).encode(): t for i, t in enumerate(thu)}
        self.da_chuyen: dict[bytes, str] = {}

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def uid_thu(self, toi_da):
        return [u for u in self.thu if u not in self.da_chuyen][:toi_da]

    def doc(self, uid):
        return self.thu[uid]

    def chuyen(self, uid, thu_muc):
        self.da_chuyen[uid] = thu_muc


def test_tach_thu():
    docx = tep_docx("Nguyễn Văn A\nKỹ năng: Python")
    pdf = b"%PDF-1.4\n" + b"x" * 500
    t = tach_thu(_thu("Ứng tuyển [cntt-2026-1a2b] - Backend", ("CV.docx", docx), ("cv-ban-sao.docx", docx),
                      ("thu-gioi-thieu.txt", "chào".encode()), ("CV.pdf", pdf), logo=True))
    assert t.ma_vi_tri == "CNTT-2026-1A2B"
    assert [(x.ten, x.dinh_dang) for x in t.tep] == [("CV.docx", "docx"), ("CV.pdf", "pdf")]   # bỏ trùng, txt, logo
    assert t.so_tep_bo == 1 and t.ngay.utcoffset().total_seconds() == 7 * 3600
    assert tach_thu(_thu("Ứng tuyển Backend", ("CV.pdf", pdf))).ma_vi_tri is None
    assert tach_thu(_thu("[GẤP] Ứng tuyển [ be_01 ] KD-2026-0001", ("CV.pdf", pdf))).cac_ma == ["BE_01", "KD-2026-0001"]
    assert tach_thu(_thu("XCNTT-2026-1A2B9", ("CV.pdf", pdf))).ma_vi_tri is None   # dính chữ hai đầu → không phải mã
    # Ảnh CV chụp (đính kèm, đủ lớn) vẫn nhận.
    anh = b"\xff\xd8\xff\xe0" + bytes(40 * 1024)
    assert [x.dinh_dang for x in tach_thu(_thu("KD-2026-0001", ("cv.jpg", anh))).tep] == ["jpg"]


def test_hop_thu_thanh_lo_nhap(client, quan_tri, tai_nguyen):  # noqa: F811
    vt, cv, _ = _tao_tin_dang_dang(client)
    with quan_tri.connect() as k:
        ma, nguoi_tao = k.execute(sa.text("SELECT ma_vi_tri, nguoi_tao_id FROM tuyen_dung.vi_tri_tuyen_dung "
                                          "WHERE vi_tri_id = :id"), {"id": vt}).one()
    so = uuid.uuid4().hex[:6]
    cv_a = _cv("Đỗ Thị Hộp Thư", f"hop.thu.a.{so}@email.vn")
    cv_b = _cv("Phan Văn Gửi Mail", f"hop.thu.b.{so}@email.vn")
    hop = HopThuGia(
        _thu(f"[{ma}] Ứng tuyển", ("CV_DoThiHopThu.docx", cv_a), ("CV_PhanVanGuiMail.docx", cv_b), logo=True),
        _thu("Hỏi về lịch phỏng vấn"),                                       # không mã tin
        _thu("[CNTT-2026-0000] Ứng tuyển", ("CV.docx", cv_a)),               # mã không khớp tin nào
        _thu(f"[URGENT] {ma.lower()} gửi lại CV", ("CV_DoThiHopThu.docx", cv_a)),  # gửi lại tệp đã nhận
        _thu(f"[{ma}] CV", ("thu.txt", b"khong phai CV")),                  # không có tệp CV
    )
    dem = doc_hop_thu.chay(cau_hinh(), hop)
    assert dem == {"da_nhap": 2, "khong_nhap": 3, "loi": 0}, dem
    ch = cau_hinh()
    assert hop.da_chuyen == {b"1": ch.imap_thu_muc_da_nhap, b"2": ch.imap_thu_muc_khong_nhap,
                             b"3": ch.imap_thu_muc_khong_nhap, b"4": ch.imap_thu_muc_da_nhap,
                             b"5": ch.imap_thu_muc_khong_nhap}

    ds = client.get(f"/vi-tri/{vt}/lo-nhap", headers=cv).json()
    assert len(ds) == 1 and ds[0]["nguon_ung_tuyen"] == "email" and ds[0]["so_dong"] == 2, ds
    with quan_tri.connect() as k:
        lo = k.execute(sa.text("SELECT nguoi_nhap_id FROM tuyen_dung.lo_nhap_cv WHERE lo_id = :id"),
                       {"id": ds[0]["lo_id"]}).one()
        tb = k.execute(sa.text("SELECT lien_ket FROM core.thong_bao WHERE nguoi_dung_id = :nd "
                               "AND tieu_de LIKE 'CV mới từ hộp thư%' ORDER BY ngay_gui DESC LIMIT 1"),
                       {"nd": nguoi_tao}).scalar()
        # Thư gửi lại không để tệp mồ côi trong kho: mọi tệp trong kho của lô đều có dòng.
        khoa = k.execute(sa.text("SELECT khoa_luu_tru FROM tuyen_dung.dong_lo_nhap WHERE lo_id = :id"),
                         {"id": ds[0]["lo_id"]}).scalars().all()
    assert lo.nguoi_nhap_id == nguoi_tao and tb == f"/tin/{vt}/nhap-cv"
    assert all(kho_tep().doc(x) for x in khoa)

    # Từ đây đúng luồng lô nhập tay.
    _chay_het(tai_nguyen)
    dong = client.get(f"/lo-nhap/{ds[0]['lo_id']}", headers=cv).json()["dong"]
    assert [(d["trang_thai"], d["ho_ten_doc_duoc"]) for d in dong] == [
        ("da_doc", "Đỗ Thị Hộp Thư"), ("da_doc", "Phan Văn Gửi Mail")], dong
    kq = client.post(f"/lo-nhap/{ds[0]['lo_id']}/xac-nhan", headers=cv,
                     json={"dong": [{"dong_id": d["dong_id"]} for d in dong]}).json()["ket_qua"]
    assert [k["trang_thai"] for k in kq] == ["da_nhap", "da_nhap"], kq
    bang = client.get(f"/vi-tri/{vt}/xep-hang", headers=cv).json()
    assert sorted(d["nguon_ung_tuyen"] for d in bang["dong"] if d["nhap_ho"]) == ["email", "email"]


def test_thu_loi_lien_tiep_thi_chuyen_khong_nhap(monkeypatch):
    """Thư làm hỏng bước nhập (lỗi bất ngờ) ở lại hộp thư để thử lại, quá 3 lượt thì sang thư mục không nhập."""
    def hong(*_):
        raise RuntimeError("hỏng")
    monkeypatch.setattr(doc_hop_thu, "nhap_thu", hong)
    hop = HopThuGia(_thu("[CNTT-2026-0001] CV", ("cv.pdf", b"%PDF-1.4 abc")))
    for lan in range(1, doc_hop_thu.SO_LAN_LOI_TOI_DA):
        assert doc_hop_thu.chay(cau_hinh(), hop)["loi"] == 1 and not hop.da_chuyen, lan
    dem = doc_hop_thu.chay(cau_hinh(), hop)
    assert dem == {"da_nhap": 0, "khong_nhap": 1, "loi": 1}
    assert hop.da_chuyen == {b"1": cau_hinh().imap_thu_muc_khong_nhap}


def test_khong_cau_hinh_thi_khong_doc(monkeypatch):
    monkeypatch.setattr(doc_hop_thu, "chay", lambda *a, **k: (_ for _ in ()).throw(AssertionError("không được gọi")))
    assert cau_hinh().imap_host == ""
    doc_hop_thu.chay_neu_den_han()
