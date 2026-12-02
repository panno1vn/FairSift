"""Bộ đọc tệp CV, không cần database.

``du_lieu/cv_chrome.pdf`` là CV hư cấu xuất từ Chromium (tools/trinh_dien) — đúng loại PDF mà trình duyệt, Canva
và các trang tạo CV sinh ra. pypdf đọc loại này thành "Kinh nghi ệ m", "Đ ạ i h ọ c": bộ trích không nhận ra mục
nào, không đọc được bậc học, và mọi CV PDF tiếng Việt bị chấm như CV trống. Phép thử này chặn lỗi đó quay lại.
"""
from pathlib import Path

from sang_loc.ai import doc_van_ban
from sang_loc.ai.che_danh_tinh import la_cv
from sang_loc.ai.trich_xuat import BoTrichXuat

MAU = Path(__file__).parent / "du_lieu" / "cv_chrome.pdf"


def test_pdf_tieng_viet_xuat_tu_trinh_duyet_doc_dung_chu_co_dau():
    vb = doc_van_ban.doc(MAU.read_bytes(), "pdf")
    assert vb.nguon == "pdf_chu"
    assert "Kinh nghiệm làm việc" in vb.noi_dung and "Học viện Công nghệ Bưu chính Viễn thông" in vb.noi_dung
    assert " ệ " not in vb.noi_dung and "\r" not in vb.noi_dung
    assert la_cv(vb.noi_dung)
    kq = BoTrichXuat([("Java", "Java"), ("Spring Boot", "Spring Boot"), ("PostgreSQL", "PostgreSQL")]).trich(vb.noi_dung)
    assert kq.bac_hoc == "dai_hoc" and kq.so_nam_kinh_nghiem == 5
    assert {"Java", "Spring Boot", "PostgreSQL"} <= set(kq.ky_nang)
    assert kq.ngoai_ngu == [{"chung_chi": "TOEIC", "diem": 720.0}]


def test_pdf_hong_bao_loi_ro_rang():
    import pytest

    with pytest.raises(doc_van_ban.LoiDocVanBan, match="PDF hỏng"):
        doc_van_ban.doc(b"%PDF-1.4\n khong phai pdf", "pdf")
