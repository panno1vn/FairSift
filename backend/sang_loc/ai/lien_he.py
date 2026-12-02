"""Đọc họ tên, email, số điện thoại trên CV — chỉ cho lô nhập CV hàng loạt (chuyên viên nhập hộ, giai đoạn 1b).

KHÔNG phải một phần của bước chấm: kết quả ghi vào ``tuyen_dung.dong_lo_nhap`` để chuyên viên xem, sửa rồi mới xác
nhận (``ho_so.nhap_cv_ho``); không đi vào đặc trưng hay view khuyết danh. Dựng trên các luật nhận diện tên của
``che_danh_tinh`` — chỉ gọi, không sửa tệp đó (nó là bản chép của bộ huấn luyện, xem ``test_khop_huan_luyen.py``).

Đọc sai thì chuyên viên sửa trên màn hình kết quả lô; đọc thiếu email thì dòng chưa nhập được cho tới khi chuyên viên
điền. Nên thà để trống còn hơn đoán bừa một dòng tiêu đề làm họ tên.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .che_danh_tinh import _DAU_MAU, _EMAIL, _HO, _HO_KHONG_DAU, _SDT, _TEN_TRONG_CAU, giong_ten_nguoi


@dataclass(frozen=True)
class LienHe:
    ho_ten: str | None
    email: str | None
    so_dien_thoai: str | None


_EMAIL_HOP_LE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")          # như domain core.d_email
_NHAN_TEN = re.compile(r"(?:họ\s*(?:và|&)?\s*tên|full\s*name)\s*[:：\-]\s*([^\n|,;•]{4,60})", re.I)
# Dòng đầu CV hay gặp mà không phải tên người.
_KHONG_PHAI_TEN = re.compile(
    r"curriculum|vitae|resume|\bcv\b|sơ\s*yếu|lý\s*lịch|hồ\s*sơ|thông\s*tin|liên\s*hệ|mục\s*tiêu|kinh\s*nghiệm|"
    r"học\s*vấn|kỹ\s*năng|kĩ\s*năng|chứng\s*chỉ|dự\s*án|giới\s*thiệu|profile|contact|summary|objective|experience|"
    r"education|skills|kỹ\s*sư|kĩ\s*sư|lập\s*trình|chuyên\s*viên|nhân\s*viên|trưởng|quản\s*lý|thực\s*tập|"
    r"developer|engineer|analyst|manager|designer|intern|tester|specialist|tóm\s*tắt|hoạt\s*động|giải\s*thưởng|"
    r"sở\s*thích|ngôn\s*ngữ|ngoại\s*ngữ|định\s*hướng|trường|đại\s*học|cao\s*đẳng|học\s*viện|công\s*ty|tập\s*đoàn|"
    r"phường|quận|huyện|thành\s*phố|tỉnh|"
    # Địa danh mở đầu bằng chữ trùng một họ phổ biến.
    r"hà\s*(?:nội|đông|giang|nam|tĩnh)|hồ\s*chí\s*minh|hoàng\s*mai|phan\s*thiết|lâm\s*đồng|đồng\s*nai|"
    r"đồng\s*tháp|mai\s*dịch|cao\s*bằng|lê\s*chân|ngô\s*quyền",
    re.I)
_THAM_CHIEU = re.compile(r"tham\s*chiếu|người\s*giới\s*thiệu|người\s*liên\s*hệ|reference|referee", re.I)
# Họ ít gặp hơn mà danh sách của che_danh_tinh chưa có (không sửa tệp đó — bản chép của bộ huấn luyện). Không
# đưa vào các chữ hay đứng đầu dòng với nghĩa khác: "Từ", "Văn", "Châu", "Giang", "Vi".
_HO_THEM = ("lương đoàn phùng kim nghiêm âu hứa khúc mạc thân tôn triệu vương đàm doãn khổng lại mã ninh phí "
            "thạch tiêu bạch bế cù cung giáp hàn hầu kha khương lạc lò mẫn nông ông sầm tống").split()
_HO_THEM_KHONG_DAU = ("luong doan phung kim nghiem au hua khuc mac than ton trieu vuong dam doan khong lai ma ninh "
                      "phi thach tieu bach be cu cung giap han hau kha khuong lac lo man nong ong sam tong").split()
_HO_CO_DAU = {h.lower() for h in _HO} | set(_HO_THEM)


def _chuan_ten(chuoi: str) -> str:
    ten = " ".join(chuoi.split()).strip(" .-–:")
    return ten.title() if ten.isupper() else ten


def _giong_ho_ten(chuoi: str) -> bool:
    tu = chuoi.split()
    if not 2 <= len(tu) <= 5 or re.search(r"[\d@:/()\[\],;]", chuoi) or _KHONG_PHAI_TEN.search(chuoi):
        return False
    if not all(t[:1].isupper() for t in tu):
        return False
    return giong_ten_nguoi(chuoi)


def _mo_dau_bang_ho(chuoi: str) -> bool:
    dau = chuoi.split()[0].lower()
    return dau in _HO_CO_DAU or dau in _HO_KHONG_DAU or dau in _HO_THEM_KHONG_DAU


def _cac_dong(van_ban: str) -> list[str]:
    """Từng dòng đã chuẩn hoá, kèm phần trước dấu "|" / "–" ("Nguyễn Văn A | Kỹ sư dữ liệu")."""
    ra = []
    for d in (d.strip() for d in van_ban.split("\n")):
        if not d:
            continue
        ra.append(_chuan_ten(d))
        dau = re.split(r"\s[|–—-]\s", d)[0].strip()
        if dau != d:
            ra.append(_chuan_ten(dau))
    return ra


def doc_ho_ten(van_ban: str) -> str | None:
    """Thứ tự tin cậy:
    1. dòng có nhãn "Họ tên: …";
    2. dòng SỚM NHẤT trông như họ tên, mở đầu bằng một họ phổ biến — không chỉ ở đầu CV: mẫu hai cột đặt cột liên
       hệ / kỹ năng trước, họ tên rơi vào giữa văn bản; bỏ qua vùng ngay sau "Người tham chiếu" / "Reference";
    3. tên trong câu ("Tôi là …").
    Bước 2 – 3 đều đòi mở đầu bằng một họ phổ biến: thử trên 213 trang CV thật đã che tên, bỏ điều kiện này thì
    tiêu đề mục viết hoa đầu từ ("Tóm Tắt", "Hoạt Động"), tên trường, địa danh bị nhận là họ tên. Họ hiếm thì để
    trống cho chuyên viên điền. Không tìm được thì trả None."""
    m = _NHAN_TEN.search(van_ban)
    if m and _giong_ho_ten(_chuan_ten(m.group(1))):
        return _chuan_ten(m.group(1))
    con_tham_chieu = 0
    for u in _cac_dong(van_ban):
        if _THAM_CHIEU.search(u):
            con_tham_chieu = 4
            continue
        if con_tham_chieu:
            con_tham_chieu -= 1
            continue
        if _giong_ho_ten(u) and _mo_dau_bang_ho(u):
            return u
    for mau in _TEN_TRONG_CAU:
        for m in mau.finditer(van_ban):
            u = _chuan_ten(m.group(1))
            if _giong_ho_ten(u) and _mo_dau_bang_ho(u):
                return u
    return None


def doc_email(van_ban: str) -> str | None:
    for m in _EMAIL.finditer(van_ban):
        e = m.group().strip(".")
        if _EMAIL_HOP_LE.match(e) and not _DAU_MAU.search(e):
            return e
    return None


def doc_so_dien_thoai(van_ban: str) -> str | None:
    """Như ``BoTrichXuat.trich``: chỉ giữ chữ số, "+84" → "0"."""
    for m in _SDT.finditer(van_ban):
        if _DAU_MAU.search(m.group()):
            continue
        so = re.sub(r"\D", "", m.group())
        return "0" + so[2:] if so.startswith("84") else so
    return None


def doc(van_ban: str) -> LienHe:
    return LienHe(doc_ho_ten(van_ban), doc_email(van_ban), doc_so_dien_thoai(van_ban))
