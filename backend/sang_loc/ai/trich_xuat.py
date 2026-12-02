"""Bộ trích xuất từ điển + biểu thức chính quy — bản dùng khi hệ thống vận hành.

Chép NGUYÊN VĂN từ ``tools/du_lieu_local/b5_trich_xuat.py`` (bản đã dùng để dựng đặc trưng
huấn luyện mô hình vòng 3), chỉ khác một chỗ: ngày "hiện tại" (``nay``, ``present``) lấy theo
ngày chạy thay vì cố định 10/2026. ``tests/test_khop_huan_luyen.py`` chạy cả hai bản trên toàn
bộ CV tổng hợp và đòi kết quả trùng từng trường — sửa một bên mà quên bên kia là phép thử đỏ.

Không có mô hình thống kê nào ở đây, không gọi dịch vụ ngoài (CLAUDE.md, phần AI).
"""
from __future__ import annotations

import datetime as dt
import json
import re
import unicodedata
from dataclasses import dataclass, field


# --------------------------------------------------------------- chuẩn hoá ----

def bo_dau_giu_do_dai(s: str) -> str:
    """Bỏ dấu, viết thường, **giữ nguyên độ dài** (mỗi ký tự NFC → một ký tự) để vị trí
    khớp trên chuỗi bỏ dấu dùng được cho chuỗi gốc."""
    ra = []
    for c in unicodedata.normalize("NFC", s):
        if c in "đĐ":
            ra.append("d")
            continue
        g = unicodedata.normalize("NFD", c)[0]
        ra.append(g.lower() if len(g.lower()) == 1 else g)
    return "".join(ra)


def _mau(chuoi: str) -> str:
    """Chuỗi từ điển → regex: khoảng trắng co giãn, bỏ dấu cách quanh ``/ - . & +``."""
    k = re.sub(r"\s+", " ", bo_dau_giu_do_dai(chuoi)).strip()
    k = re.sub(r"\s*([/\-.&+])\s*", r"\1", k)
    mau = ""
    for c in k:
        if c == " ":
            mau += r"\s+"
        elif c in "/-.&+":
            mau += r"\s*" + re.escape(c) + r"\s*"
        else:
            mau += re.escape(c)
    return rf"(?<!\w){mau}(?!\w)"


# ------------------------------------------------------------- bộ trích ----

@dataclass
class KetQua:
    ky_nang: list[str] = field(default_factory=list)
    vi_tri_ky_nang: dict[str, str] = field(default_factory=dict)  # tên chuẩn → chuỗi gặp
    so_nam_kinh_nghiem: float | None = None
    cach_tinh_nam: str = ""
    bac_hoc: str | None = None
    ngoai_ngu: list[dict] = field(default_factory=list)
    email: str | None = None
    dien_thoai: str | None = None

    def dict(self) -> dict:
        return self.__dict__.copy()


_EMAIL_URL = re.compile(r"\S+@\S+|https?://\S+|www\.\S+")
# Cụm trên chuỗi bỏ dấu che đi trước khi khớp: "từ Học viện" bỏ dấu thành "tu hoc vien",
# khớp nhầm "Tự học".
_CHE_KHONG_DAU = re.compile(r"(?<!\w)hoc\s+vien(?!\w)")


class BoTrichXuat:
    """Trích thông tin có cấu trúc từ văn bản CV.

    Khớp kỹ năng: chuỗi có chữ tiếng Việt so **bỏ dấu** (CV gõ thiếu dấu vẫn bắt được);
    chuỗi ASCII ≤ 3 ký tự ("Go", "R", "SAN", "AI") so **đúng hoa thường và còn dấu**, vì
    bỏ dấu thì "SAN" khớp "sản", "Go" khớp "go" trong câu tiếng Anh. Các khớp chồng lên
    nhau thì giữ khớp dài nhất ("Kiểm thử tự động" thắng "Kiểm thử").
    """

    def __init__(self, tu_dien: list[tuple[str, str]], hom_nay: dt.date | None = None):
        hom_nay = hom_nay or dt.date.today()
        self.nam_nay, self.thang_nay = hom_nay.year, hom_nay.month
        self.mau = []
        for chuoi, ten in tu_dien:
            chuoi = chuoi.strip()
            if not chuoi:
                continue
            ngan = chuoi.isascii() and len(chuoi.replace(" ", "")) <= 3
            if ngan:
                rx = re.compile(rf"(?<!\w){re.escape(chuoi)}(?!\w)")
            else:
                rx = re.compile(_mau(chuoi))
            self.mau.append((rx, ten, ngan))

    # ---- kỹ năng
    def ky_nang(self, van_ban: str) -> tuple[list[str], dict[str, str]]:
        # Xoá email, đường dẫn (giữ độ dài): "...@outlook.com" không phải kỹ năng Outlook.
        goc = _EMAIL_URL.sub(lambda m: " " * len(m.group()),
                             unicodedata.normalize("NFC", van_ban))
        khong_dau = _CHE_KHONG_DAU.sub(lambda m: " " * len(m.group()), bo_dau_giu_do_dai(goc))
        khop = []
        for rx, ten, ngan in self.mau:
            for m in rx.finditer(goc if ngan else khong_dau):
                khop.append((m.end() - m.start(), m.start(), m.end(), ten))
        da_lay, ten_ra, vi_tri = [], [], {}
        for _, a, b, ten in sorted(khop, key=lambda x: (-x[0], x[1])):
            if any(a < y and x < b for x, y in da_lay):
                continue
            da_lay.append((a, b))
            if ten not in vi_tri:
                ten_ra.append(ten)
                vi_tri[ten] = goc[a:b]
        return ten_ra, vi_tri

    # ---- số năm kinh nghiệm
    _SO = r"(?<!\d)(\d{1,2}(?:[.,]5)?)(?![\d.,]*\d)"
    _DON_VI = r"(?:năm|nam|n|years?|yrs?)\b"
    _CHU_KN = r"(?:kinh\s*nghi[eệ]m|KN\b|experience)"
    _KHONG_KN = re.compile(r"(?:chưa|chua|không|khong)\s+có\s+kinh\s*nghi[eệ]m|"
                           r"chua\s+co\s+kinh\s*nghiem|no\s+(?:work\s+)?experience", re.I)
    # "4 năm kinh nghiệm", "hơn 3 năm KN", "5+ years of experience"
    _SO_TRUOC = re.compile(rf"{_SO}\s*\+?\s*{_DON_VI}\s*(?:of\s+)?{_CHU_KN}", re.I)
    # "Kinh nghiệm: 7 nam", "Số năm kinh nghiệm: 3", "KN: hơn 3 năm"
    _SO_SAU = re.compile(rf"{_CHU_KN}[^\d\n.]{{0,25}}?{_SO}\s*\+?\s*(?:{_DON_VI})?", re.I)
    # Mốc thời gian: năm, có thể kèm tháng đứng trước — "2020", "06/2021", "6.2021", "T6/2021",
    # "tháng 6/2021", "Jan 2020", "January, 2020". Nhóm: (tháng số | tên tháng tiếng Anh, năm).
    _THANG_EN = {t: i for i, t in enumerate(
        ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}
    _MOC_THANG = (r"(?:(?:t|th[áa]ng|thang)\s*)?(?:(\d{1,2})\s*[/.\-]\s*|"
                  r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?,?\s*)?((?:19|20)\d{2})(?!\d)")
    _KET_THUC = (r"nay|hi[eệ]n\s*t[aạ]i|hien\s*tai|now|present|current(?:ly)?|today|ongoing")
    _KHOANG = re.compile(
        rf"(?<![\d/.]){_MOC_THANG}\s*(?:[–\-—~]|đến|den|tới|toi|to|until)\s*(?:năm\s*|nam\s*)?"
        rf"(?:{_MOC_THANG}|({_KET_THUC}))", re.I)
    _HOC = re.compile(r"đại\s*học|dai\s*hoc|\bĐH\b|cao\s*đẳng|cao\s*dang|học\s*vấn|hoc\s*van|"
                      r"học\s*viện|education|university|college|bachelor|\bgpa\b|"
                      r"tốt\s*nghiệp|tot\s*nghiep|sinh\s*năm|sinh\s*nam|năm\s*sinh", re.I)
    _VIEC = re.compile(r"công\s*ty|cong\s*ty|cty|tập\s*đoàn|ngân\s*hàng|startup|làm\s*việc|"
                       r"lam\s*viec|vị\s*trí|chức\s*danh|developer|engineer|thực\s*tập|nhân\s*viên|"
                       r"company|\bco\.?,?\s*ltd|\bjsc\b|\bcorp|\binc\b|intern|manager|analyst|"
                       r"specialist|officer|assistant|executive|consultant|staff", re.I)

    @classmethod
    def _thang(cls, so: str | None, chu: str | None) -> int | None:
        if so and 1 <= int(so) <= 12:
            return int(so)
        return cls._THANG_EN[chu[:3].lower()] if chu else None

    def so_nam(self, van_ban: str) -> tuple[float | None, str]:
        for rx in (self._SO_TRUOC, self._SO_SAU):
            m = rx.search(van_ban)
            if m:
                return float(m.group(1).replace(",", ".")), "ghi_ro"
        # Không ghi rõ thì cộng các khoảng năm làm việc (gộp khoảng chồng nhau). Xét
        # theo câu: câu nói về học vấn mà không nói về công việc thì bỏ, để
        # "2016 – 2020 Đại học …" không bị tính là kinh nghiệm.
        khoang = []
        for cau in re.split(r"[.;\n]+(?!\d)", van_ban):
            if self._HOC.search(cau) and not self._VIEC.search(cau):
                continue
            for m in self._KHOANG.finditer(cau):
                ta, a = self._thang(m.group(1), m.group(2)), int(m.group(3))
                if m.group(7):
                    tb, b = self.thang_nay, self.nam_nay
                else:
                    tb, b = self._thang(m.group(4), m.group(5)), int(m.group(6))
                if not a <= b <= self.nam_nay:
                    continue
                # Đếm theo tháng. Có tháng ở cả hai đầu thì tính trọn cả hai đầu ("01/2020 – 12/2020"
                # = 12 tháng); chỉ có năm thì giữ cách cũ, b − a năm.
                if ta and tb:
                    khoang.append((a * 12 + ta - 1, b * 12 + tb))
                else:
                    khoang.append((a * 12, b * 12))
        if not khoang:
            if self._KHONG_KN.search(van_ban):
                return 0.0, "chua_co"
            return None, ""
        khoang.sort()
        tong, (a0, b0) = 0, khoang[0]
        for a, b in khoang[1:]:
            if a <= b0:
                b0 = max(b0, b)
            else:
                tong += b0 - a0
                a0, b0 = a, b
        tong += b0 - a0
        return round(tong / 12, 1), "cong_khoang"

    # ---- bậc học vấn
    _BAC = [
        ("tien_si", r"tiến\s*sĩ|tien\s*si|ph\.?d"),
        ("thac_si", r"thạc\s*sĩ|thac\s*si|master|mba|cao\s*học|cao\s*hoc"),
        ("cao_dang", r"cao\s*đẳng|cao\s*dang|college"),
        ("dai_hoc", r"cử\s*nhân|cu\s*nhan|kỹ\s*sư|ky\s*su|bachelor|đại\s*học|dai\s*hoc|\bĐH\b|university"),
        ("trung_cap", r"trung\s*cấp|trung\s*cap"),
    ]

    def bac_hoc(self, van_ban: str) -> str | None:
        # Thứ tự ưu tiên ở _BAC: "Cao đẳng" đứng trước "Đại học" vì tên trường hay chứa
        # chữ "Đại học" kể cả khi bằng là cao đẳng.
        for ma, mau in self._BAC:
            if re.search(mau, van_ban, re.I):
                return ma
        return None

    # ---- ngoại ngữ
    _CHUNG_CHI = [
        ("TOEIC", re.compile(r"TOEIC\D{0,12}?(\d{3})", re.I)),
        ("IELTS", re.compile(r"IELTS\D{0,12}?(\d(?:[.,]\d)?)\b", re.I)),
        ("JLPT", re.compile(r"\b(?:JLPT\s*)?(N[1-5])\b")),
    ]

    def ngoai_ngu(self, van_ban: str) -> list[dict]:
        ra = []
        for ten, rx in self._CHUNG_CHI:
            for m in rx.finditer(van_ban):
                if ten == "JLPT":
                    ra.append({"chung_chi": f"JLPT {m.group(1).upper()}"})
                else:
                    ra.append({"chung_chi": ten, "diem": float(m.group(1).replace(",", "."))})
        # Bỏ trùng, giữ thứ tự gặp.
        thay, kq = set(), []
        for x in ra:
            k = json.dumps(x, sort_keys=True)
            if k not in thay:
                thay.add(k)
                kq.append(x)
        return kq

    _EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
    _SDT = re.compile(r"(?<!\d)(?:\+84|0)(?:[\s.\-]?\d){9}(?!\d)")

    def trich(self, van_ban: str) -> KetQua:
        kn, vt = self.ky_nang(van_ban)
        nam, cach = self.so_nam(van_ban)
        email = self._EMAIL.search(van_ban)
        sdt = self._SDT.search(van_ban)
        return KetQua(
            ky_nang=kn, vi_tri_ky_nang=vt, so_nam_kinh_nghiem=nam, cach_tinh_nam=cach,
            bac_hoc=self.bac_hoc(van_ban), ngoai_ngu=self.ngoai_ngu(van_ban),
            email=email.group() if email else None,
            dien_thoai=re.sub(r"\D", "", sdt.group()).replace("84", "0", 1)
            if sdt and sdt.group().startswith("+84") else
            (re.sub(r"\D", "", sdt.group()) if sdt else None),
        )
