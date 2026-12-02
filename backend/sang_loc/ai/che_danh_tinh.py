"""Che danh tính trên văn bản CV trước khi sinh vector ngữ nghĩa.

Chép NGUYÊN VĂN từ ``tools/du_lieu_local/b8_ocr.py`` (``che`` và các luật đi kèm). Đặc trưng
``cos_cv_tin`` của mô hình vòng 3 học trên vector của CV **đã che** bằng đúng hàm này, nên lúc
chấm thật cũng phải che y như vậy (phép thử ``tests/test_khop_huan_luyen.py``). Che ở đây là để
tên, tuổi, địa chỉ không lọt vào vector; văn bản đã che không được lưu xuống database.
"""
from __future__ import annotations

import re

# Không cho mô hình lối thoát "không phải CV": lần thử đầu nó trả lối thoát sau 2 giây cho cả
# ảnh có chữ. Nhận diện CV bằng code — có ít nhất 2 tiêu đề mục quen thuộc.
_MUC_CV = re.compile(r"kinh\s*nghi[eệ]m|h[oọ]c\s*v[aấ]n|k[iỹ]\s*n[aă]ng|m[uụ]c\s*ti[eê]u|"
                     r"experience|education|skills?\b|objective|ch[uứ]ng\s*ch[iỉ]|certificat|"
                     r"d[uự]\s*[aá]n|projects?\b|ho[aạ]t\s*đ[oộ]ng|s[oở]\s*th[ií]ch", re.I)


def la_cv(van_ban: str) -> bool:
    return len({m.group().lower()[:4] for m in _MUC_CV.finditer(van_ban)}) >= 2

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_SDT = re.compile(r"(?<!\d)(?:\+84|0)(?:[\s.\-]?\d){9}(?!\d)")
_NGAY = re.compile(r"(?<!\d)(\d{1,2})\s*[/.\-]\s*(\d{1,2})\s*[/.\-]\s*((?:19|20)\d{2})(?!\d)")
_DONG_RIENG = re.compile(
    r"^(?P<nhan>\s*[-•*]?\s*(?:họ\s*(?:và|&)?\s*tên|full\s*name|name|địa\s*chỉ|address|"
    r"ngày\s*(?:tháng\s*năm\s*)?sinh|n[ăa]m\s*sinh|sinh\s*n[ăa]m|date\s*of\s*birth|dob|birthday|giới\s*tính|"
    r"gender|sex|facebook|linkedin|github|zalo|skype|website|quê\s*quán|nơi\s*ở|location|📍|"
    r"cccd|cmnd|hôn\s*nhân|tình\s*trạng\s*hôn\s*nhân|người\s*liên\s*hệ|liên\s*hệ|contact|"
    r"người\s*tham\s*chiếu|người\s*giới\s*thiệu|reference|referee)\s*[:：\-]?)(?P<gia_tri>.*)$",
    re.I | re.M)
# Tuổi ghi thẳng ("28 tuổi", "20 years old", "aged 25", dòng "Tuổi: 25" / "Age: 25"). CV tổng hợp
# tiếng Anh vòng 2 có viết; "Age" không đưa vào ``_DONG_RIENG`` vì sẽ che nhầm dòng "Agent…".
_TUOI = re.compile(r"(?<!\d)\d{2}[\s-]*(?:tuổi|years?[\s-]*old)\b|\baged\s+\d{2}\b|"
                   r"(?im:^\s*(?:tuổi|age)\s*[:：]\s*\d{2}\b)", re.I)
_URL = re.compile(r"(?:https?://|www\.)\S+|(?:facebook|fb|linkedin|github)\.com/\S+", re.I)
_DAU_MAU = re.compile(
    r"nguyễn\s+văn\s+a\b|trần\s+văn\s+b\b|\babc(?:xyz)?@|example\.com|email@|youremail|"
    r"0123\s*\.?\s*456\s*\.?\s*789|0987\s*654\s*321|lorem\s+ipsum|họ\s+tên\s+của\s+bạn|"
    r"tên\s+công\s+ty\s+[a-z]\b|công\s+ty\s+abc|company\s+name|your\s+name",
    re.I)


_TU_HOA = r"[A-ZÀ-Ỹ][a-zà-ỹ]+"
_TEN = rf"{_TU_HOA}(?:\s+{_TU_HOA}){{1,4}}"
_TEN_TRONG_CAU = (
    re.compile(rf"(?:tên\s+là|tên\s+tôi\s+là|tôi\s+là|toi\s+ten\s+la|toi\s+tên\s+là|my\s+name\s+is)\s+({_TEN})"),
    re.compile(rf"({_TEN})\s*[,–\-]?\s*[Ss]inh\s+(?:năm|nam|ngày)"),
    re.compile(rf"(?:CV|hồ\s+sơ)\s+của\s+({_TEN})"),
    re.compile(rf"(?:họ\s*(?:và|&)?\s*tên|tên|full\s*name)\s*[:：\-]\s*({_TEN})", re.I),
    # Văn xuôi tiếng Anh: "Mai Hồng Nhung is a recent graduate…" (CV tổng hợp vòng 2: 10/317 lộ tên thế này).
    # ``giong_ten_nguoi`` loại chức danh. Đã thử thêm "tên đầu văn bản + dấu phẩy": che nhầm "Hà Nội,",
    # "Gò Vấp," trên 11 trang CV thật ("Hà", "Hồ" cũng là họ) — bỏ.
    re.compile(rf"({_TEN})\s+(?:is|was|has|brings|holds)\s"),
)


def la_dong_ten(dong: str) -> bool:
    """Dòng chỉ gồm 2–5 chữ viết hoa đầu, không số, không dấu câu — kiểu tên ở đầu CV."""
    tu = dong.strip().split()
    return (2 <= len(tu) <= 5 and not re.search(r"[\d@:/,.()]", dong)
            and all(t[:1].isupper() for t in tu))


def tim_ten(van_ban: str) -> set[str]:
    """Các chuỗi họ tên: dòng tên trong 5 dòng đầu, "Họ tên: …", "tên là …", "…, sinh năm"."""
    ten = set()
    dong = [d.strip() for d in van_ban.split("\n") if d.strip()][:5]
    ten.update(d for d in dong if la_dong_ten(d) and not d.isupper() or (la_dong_ten(d) and len(d.split()) >= 3))
    for mau in _TEN_TRONG_CAU:
        ten.update(m.group(1) for m in mau.finditer(van_ban))
    return {t for t in ten if len(t) >= 5 and giong_ten_nguoi(t)}


_HO_KHONG_DAU = set(
    "nguyen tran le pham hoang huynh phan vu vo dang bui do ho ngo duong ly dinh dao trinh mai "
    "luu to truong lam cao ha ta chu quach thai kieu la tang luc diep".split())


def giong_ten_nguoi(chuoi: str) -> bool:
    """Có dấu tiếng Việt, hoặc bắt đầu bằng một họ phổ biến viết không dấu. Loại chức danh
    tiếng Anh viết hoa chữ đầu ("Frontend Developer") — lần đầu bị che nhầm khắp CV."""
    tu = chuoi.split()
    return bool(re.search(r"[À-ỹĐđ]", chuoi)) or (bool(tu) and tu[0].lower() in _HO_KHONG_DAU)


# Họ phổ biến: dòng in hoa bắt đầu bằng một họ này thì coi là họ tên (OCR hay giữ tên in hoa
# ở đầu CV, luật la_dong_ten chỉ bắt kiểu viết hoa chữ đầu).
_HO = ("NGUYỄN TRẦN LÊ PHẠM HOÀNG HUỲNH PHAN VŨ VÕ ĐẶNG BÙI ĐỖ HỒ NGÔ DƯƠNG LÝ ĐINH ĐÀO "
       "TRỊNH MAI LƯU TÔ TRƯƠNG LÂM CAO HÀ TẠ CHU QUÁCH THÁI KIỀU LA TĂNG LỤC DIỆP").split()
_DONG_HO_IN_HOA = re.compile(r"^\s*(?:" + "|".join(_HO) + r")(?:\s+[A-ZÀ-Ỹ]+){1,4}\s*$", re.M)
# Chỉ khớp ở đầu từ: lần đầu thiếu điều kiện này nên "ấp" trong "cấp" bị che ("nhà cung c[ĐỊA CHỈ]").
# Từ khoá phải đứng trước một tên riêng hoặc con số: che "Phường Bến Nghé", "Quận 1", "đường
# Lê Lợi", giữ "xã hội", "con đường sự nghiệp".
_DIA_CHI = re.compile(r"(?<![\wÀ-ỹ])(?:[Pp]hường|[Qq]uận|[Hh]uyện|[Tt]hị xã|[Xx]ã|TP\.|[Tt]p\.|[Tt]hành phố|[Ss]ố nhà|"
                      r"[Đđ]ường|[Nn]gõ|[Hh]ẻm|[Ấấ]p|[Tt]hôn|P\.|Q\.)\s*(?=[A-ZÀ-Ỹ0-9])[^\n]*"
                      r"|\b[A-Z][a-z]+(?: [A-Z][a-z]+)* (?:District|Ward)\b[^\n]*")


# Dòng in hoa 2–5 từ, có dấu tiếng Việt, không số: nhiều khả năng là họ tên mang họ hiếm.
# Tên công nghệ, công ty thường không dấu nên ít bị che nhầm; tiêu đề mục loại riêng.
_TIEU_DE_IN_HOA = re.compile(
    r"KINH|HỌC|KỸ|KĨ|MỤC|DỰ|CHỨNG|HOẠT|SỞ|THÔNG|NGOẠI|GIẢI|THÀNH|TÓM|GIỚI|LIÊN|CÁ\s|ĐIỂM|NGƯỜI|THAM|"
    r"CÔNG\s+VIỆC|TRÌNH\s+ĐỘ|NĂNG\s+LỰC|ĐỊNH\s+HƯỚNG|THÔNG\s+TIN")


def _dong_ten_in_hoa(m: re.Match) -> str:
    d = m.group(0)
    if _TIEU_DE_IN_HOA.search(d) or not re.search(r"[À-Ỹ]", d):
        return d
    return "[HỌ TÊN]"


def che(van_ban: str) -> str:
    van_ban = _DONG_HO_IN_HOA.sub("[HỌ TÊN]", van_ban)
    van_ban = re.sub(r"^[A-ZÀ-Ỹ]{2,}(?:[ \t]+[A-ZÀ-Ỹ]{1,}){1,4}[ \t]*$", _dong_ten_in_hoa, van_ban, flags=re.M)
    ten = tim_ten(van_ban)
    s = van_ban
    for t in sorted(ten, key=len, reverse=True):
        # Che cả bản viết hoa / viết thường, khoảng trắng tuỳ ý.
        s = re.sub(r"\s+".join(map(re.escape, t.split())), "[HỌ TÊN]", s, flags=re.I)
    s = _EMAIL.sub("[EMAIL]", s)
    s = _SDT.sub("[SĐT]", s)
    s = _URL.sub("[URL]", s)
    s = _NGAY.sub("[NGÀY]", s)
    # Chỉ sau "sinh năm / sinh ngày / năm sinh / sinh:" hoặc "born / birth" — "sinh" trơn từng che nhầm
    # năm học của "Công nghệ Sinh học | 2014 – 2018", "Sinh viên năm 3 (2021 – 2025)".
    s = re.sub(r"((?:sinh\s*(?:năm|nam|ngày|ngay|:)|n[ăa]m\s*sinh|born|birth)[^\n]{0,25}?)(?:19|20)\d{2}",
               r"\1[NĂM]", s, flags=re.I)
    s = _TUOI.sub("[TUỔI]", s)
    s = _DIA_CHI.sub("[ĐỊA CHỈ]", s)
    s = _DONG_RIENG.sub(lambda m: m.group("nhan") + (" [ĐÃ CHE]" if m.group("gia_tri").strip() else ""), s)
    return s
