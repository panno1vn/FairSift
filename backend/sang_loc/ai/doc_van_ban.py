"""Đọc chữ từ tệp CV: PDF có lớp chữ, DOCX đọc thẳng; ảnh và PDF scan đi qua OCR Tesseract chạy tại chỗ.

Tesseract (``tesseract-5-vie``, Bảng 5 của báo cáo) gọi bằng tiến trình con, ảnh truyền qua stdin —
không ghi tệp tạm, không gửi đi đâu. Máy chưa cài Tesseract thì CV dạng ảnh báo lỗi rõ ràng và hồ sơ
rơi vào hàng chờ kiểm tra tay; CV PDF / DOCX vẫn chạy bình thường.
"""
from __future__ import annotations

import io
import subprocess
import unicodedata
from dataclasses import dataclass

#: PDF có trung bình ít hơn ngần này ký tự mỗi trang thì coi là bản scan, phải OCR.
KY_TU_TOI_THIEU_MOI_TRANG = 80
TRANG_OCR_TOI_DA = 6
DPI_OCR = 300


class LoiDocVanBan(Exception):
    """Không đọc được chữ. ``tam_thoi`` = thử lại có thể được (hết thời gian OCR…)."""

    def __init__(self, thong_diep: str, tam_thoi: bool = False):
        super().__init__(thong_diep)
        self.tam_thoi = tam_thoi


@dataclass
class VanBan:
    noi_dung: str
    nguon: str          # pdf_chu | docx | ocr
    so_trang: int


def _chuan_hoa(s: str) -> str:
    # PDFium trả "\r\n" giữa các dòng và "\x02" ở chỗ ngắt từ có gạch nối mềm.
    s = unicodedata.normalize("NFC", s).replace("\x00", "").replace("\x02", "")
    dong = [d.rstrip() for d in s.splitlines()]
    return "\n".join(dong).strip()


def ocr(anh: bytes, lenh: str = "tesseract", ngon_ngu: str = "vie+eng", het_gio: float = 120) -> str:
    try:
        kq = subprocess.run([lenh, "stdin", "stdout", "-l", ngon_ngu, "--psm", "3"], input=anh,
                            capture_output=True, timeout=het_gio, check=False)
    except FileNotFoundError:
        raise LoiDocVanBan(f"Máy chưa cài Tesseract ('{lenh}'), không đọc được CV dạng ảnh") from None
    except subprocess.TimeoutExpired:
        raise LoiDocVanBan("OCR chạy quá thời gian", tam_thoi=True) from None
    if kq.returncode != 0:
        loi = kq.stderr.decode("utf-8", "replace").strip().splitlines()[-1:] or ["không rõ"]
        raise LoiDocVanBan(f"Tesseract báo lỗi: {loi[0][:200]}")
    return kq.stdout.decode("utf-8", "replace")


def _pdf(du_lieu: bytes, lenh: str, ngon_ngu: str) -> VanBan:
    # Lớp chữ đọc bằng PDFium (bộ đọc PDF của Chrome), không dùng pypdf: với PDF xuất từ trình duyệt, Canva,
    # các trang tạo CV, pypdf chèn dấu cách quanh mọi chữ có dấu ("Kinh nghi ệ m", "Đ ạ i h ọ c") — bộ trích
    # không nhận ra mục nào của CV, không đọc được bậc học. PDFium giữ nguyên chữ (tools/trinh_dien/kiem_doc.py).
    import pypdfium2 as pdfium

    try:
        pdf = pdfium.PdfDocument(du_lieu)
    except pdfium.PdfiumError as e:
        if "password" in str(e).lower():
            raise LoiDocVanBan("PDF có mật khẩu, không đọc được") from None
        raise LoiDocVanBan(f"PDF hỏng: {str(e)[:200]}") from None
    try:
        trang = []
        for i in range(len(pdf)):
            tp = pdf[i].get_textpage()
            trang.append(tp.get_text_range())
            tp.close()
        chu = "\n".join(trang)
        if trang and len(chu.strip()) / len(trang) >= KY_TU_TOI_THIEU_MOI_TRANG:
            return VanBan(_chuan_hoa(chu), "pdf_chu", len(trang))
        # Bản scan: dựng ảnh từng trang rồi OCR.
        phan = []
        for i in range(min(len(pdf), TRANG_OCR_TOI_DA)):
            anh = pdf[i].render(scale=DPI_OCR / 72).to_pil()
            b = io.BytesIO()
            anh.save(b, format="PNG")
            phan.append(ocr(b.getvalue(), lenh, ngon_ngu))
        return VanBan(_chuan_hoa("\n".join(phan)), "ocr", len(pdf))
    finally:
        pdf.close()


def _docx(du_lieu: bytes) -> VanBan:
    import docx
    from docx.oxml.ns import qn

    try:
        d = docx.Document(io.BytesIO(du_lieu))
    except Exception as e:   # noqa: BLE001 — python-docx ném nhiều kiểu lỗi khác nhau với tệp hỏng
        raise LoiDocVanBan(f"DOCX hỏng: {str(e)[:200]}") from None
    # Đi theo đúng thứ tự trong thân tài liệu: đoạn văn và bảng xen nhau (CV hay trình bày bằng bảng).
    dong = []
    for khoi in d.element.body.iterchildren():
        if khoi.tag == qn("w:p"):
            dong.append("".join(t.text or "" for t in khoi.iter(qn("w:t"))))
        elif khoi.tag == qn("w:tbl"):
            for hang in khoi.iter(qn("w:tr")):
                o = ["".join(t.text or "" for t in c.iter(qn("w:t"))) for c in hang.iter(qn("w:tc"))]
                dong.append(" | ".join(x for x in o if x.strip()))
    return VanBan(_chuan_hoa("\n".join(dong)), "docx", 1)


def doc(du_lieu: bytes, dinh_dang: str, lenh_tesseract: str = "tesseract", ngon_ngu: str = "vie+eng") -> VanBan:
    if dinh_dang == "pdf":
        return _pdf(du_lieu, lenh_tesseract, ngon_ngu)
    if dinh_dang == "docx":
        return _docx(du_lieu)
    if dinh_dang in ("png", "jpg"):
        return VanBan(_chuan_hoa(ocr(du_lieu, lenh_tesseract, ngon_ngu)), "ocr", 1)
    raise LoiDocVanBan(f"Định dạng {dinh_dang} chưa hỗ trợ")
