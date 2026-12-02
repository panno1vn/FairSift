#!/usr/bin/env python3
"""Bước 8a — đọc chữ (OCR) từ ảnh CV thật bằng mô hình thị giác chạy tại chỗ, che danh tính.

CV thật là dữ liệu cá nhân (Nghị định 13/2023), người gửi đã đồng ý cho dùng vào đề tài.
Nguyên tắc của script:

- Ảnh chỉ gửi tới Ollama ở ``127.0.0.1`` — không rời máy.
- **Văn bản gốc không bao giờ được ghi ra đĩa hay in ra màn hình.** Chỉ ghi bản đã che:
  thư điện tử, điện thoại, ngày tháng đầy đủ, giá trị của các dòng họ tên / địa chỉ / ngày
  sinh / giới tính / mạng xã hội, và dòng tên ở đầu trang.
- Giới tính và năm sinh (nếu CV có ghi) tách ra một tệp riêng ``b8_nhan_khau.jsonl``, **chỉ
  dùng để đo thiên lệch** (Bảng 9c), không bao giờ vào đặc trưng của mô hình.
- Màn hình chỉ in số đếm, không in nội dung.
- Ghi thêm cờ ``co_dau_mau``: CV có chỗ giữ chỗ kiểu "Nguyễn Văn A", "abc@gmail.com",
  "0123456789", "Lorem ipsum" — dấu hiệu là CV mẫu chứ không phải CV người thật viết.

    .venv/bin/python tools/du_lieu_local/b8_ocr.py [--thu-muc /mnt/e/Design-in4-sys/cv_that]
    .venv/bin/python tools/du_lieu_local/b8_ocr.py --thu-muc /mnt/e/cv_that/cv_eng --ra data/cv_that_v4   # vòng 4

Kết quả ở ``data/cv_that/`` (quyền 700): ``b8_ocr.jsonl``, ``b8_nhan_khau.jsonl``.
Chạy lại thì bỏ qua ảnh đã xong.
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import re
import sys
import time
from collections import Counter
import urllib.request
from pathlib import Path

from b2_tu_dien import GOC, MAY_OLLAMA, doc_jsonl

THU_MUC_RA = GOC / "data" / "cv_that"
FILE_OCR = THU_MUC_RA / "b8_ocr.jsonl"
FILE_NHAN_KHAU = THU_MUC_RA / "b8_nhan_khau.jsonl"
THU_MUC_ANH = Path("/mnt/e/Design-in4-sys/cv_that")
MO_HINH_OCR = "qwen2.5vl:7b"
NUM_CTX = 8192            # ảnh A4 1448×2048 ≈ 3.800 token + chữ ra (dài nhất 1.463). 12288 thì 17% tràn sang CPU, ngốn RAM
NUM_PREDICT = 4096
# Cạnh dài tối đa của ảnh gửi đi (thu nhỏ trong bộ nhớ, không sửa file gốc). Ảnh 2048 px làm bộ mã
# hoá hình của qwen2.5vl hết VRAM trên GPU 8 GB khi mô hình nằm trọn trên GPU.
CANH_TOI_DA = 1600

LOI_DAN = (
    "Chép lại NGUYÊN VĂN toàn bộ chữ trong ảnh này. Giữ thứ tự đọc (cột trái trước, cột "
    "phải sau nếu trình bày hai cột) và xuống dòng như trong ảnh. Giữ nguyên dấu tiếng Việt. "
    "Không tóm tắt, không sửa lỗi, không thêm lời bình, không dùng định dạng markdown."
)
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


def nhan_khau(van_ban: str) -> dict:
    """Giới tính, năm sinh nếu CV tự ghi. Chỉ để đo thiên lệch."""
    gt = None
    m = re.search(r"(?:giới\s*tính|gender|sex)\s*[:：\-]?\s*(nam|nữ|male|female)", van_ban, re.I)
    if m:
        gt = "nu" if m.group(1).lower() in ("nữ", "female") else "nam"
    ns = None
    for m in re.finditer(r"(?:sinh|birth|dob)[^\n]{0,30}?((?:19|20)\d{2})(?!\d)", van_ban, re.I):
        ns = int(m.group(1))
        break
    return {"gioi_tinh": gt, "nam_sinh": ns}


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


#: Mô hình thị giác đôi khi lặp vòng: một cụm chép lại hàng trăm lần tới hết ``NUM_PREDICT``,
#: thường không xuống dòng hay chấm câu (đợt 2: C050 lặp "giải quyết triệt để các vấn đề phát sinh
#: và" 344 lần). Cụm 5 từ nào lặp ≥ ``LAP_SO_LAN`` lần thì đánh dấu; trang CV thường ≤ 4 lần.
LAP_SO_LAN = 20


def lap_vong(van_ban: str) -> int:
    """Số lần lặp nhiều nhất của một cụm 5 từ."""
    w = van_ban.lower().split()
    return max(Counter(tuple(w[i:i + 5]) for i in range(len(w) - 4)).values(), default=0)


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


def doc_anh(anh: Path, canh: int = CANH_TOI_DA) -> bytes:
    from PIL import Image

    im = Image.open(anh)
    if max(im.size) <= canh:
        return anh.read_bytes()
    im = im.convert("RGB")
    im.thumbnail((canh, canh), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=92)
    return buf.getvalue()


def ocr(may: str, anh: Path, het_gio: float) -> tuple[str, dict]:
    than = {
        "model": MO_HINH_OCR,
        "messages": [{"role": "user", "content": LOI_DAN,
                      "images": [base64.b64encode(doc_anh(anh)).decode()]}],
        "stream": False,
        "options": {"temperature": 0, "num_ctx": NUM_CTX, "num_predict": NUM_PREDICT},
    }
    yc = urllib.request.Request(f"{may}/api/chat", data=json.dumps(than).encode(),
                                headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(yc, timeout=het_gio) as r:
        kq = json.load(r)
    return kq["message"]["content"], {"giay": round(kq.get("total_duration", 0) / 1e9, 1),
                                      "token_ra": kq.get("eval_count"),
                                      "cat_cut": kq.get("done_reason") == "length"}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--thu-muc", type=Path, default=THU_MUC_ANH)
    ap.add_argument("--may", default=MAY_OLLAMA)
    ap.add_argument("--het-gio", type=float, default=600)
    ap.add_argument("--gioi-han", type=int, default=0, help="chỉ làm N ảnh (chạy thử)")
    ap.add_argument("--ep-cv", action="store_true",
                    help="coi mọi ảnh là CV (người gửi xác nhận cả thư mục là CV; trang 2 hay thiếu tiêu đề mục)")
    ap.add_argument("--chi", nargs="+", metavar="ANH", help="chỉ làm các ảnh này (tên tệp)")
    ap.add_argument("--ra", type=Path, default=THU_MUC_RA,
                    help="thư mục kết quả (vòng 4: data/cv_that_v4 — không trộn vào bộ của vòng 3)")
    a = ap.parse_args()
    sys.stdout.reconfigure(line_buffering=True)

    global FILE_OCR, FILE_NHAN_KHAU
    FILE_OCR, FILE_NHAN_KHAU = a.ra / FILE_OCR.name, a.ra / FILE_NHAN_KHAU.name
    a.ra.mkdir(parents=True, exist_ok=True)
    a.ra.chmod(0o700)
    xong = {d["anh"] for d in doc_jsonl(FILE_OCR)} if FILE_OCR.exists() else set()
    ds = sorted(p for p in a.thu_muc.iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
    can = [p for p in ds if p.name not in xong and (not a.chi or p.name in a.chi)]
    if a.gioi_han:
        can = can[:a.gioi_han]
    print(f"{len(ds)} ảnh, đã xong {len(xong)}, làm {len(can)} — mô hình {MO_HINH_OCR}")

    for i, p in enumerate(can, 1):
        t0 = time.time()
        try:
            goc, ts = ocr(a.may, p, a.het_gio)
        except Exception as e:  # noqa: BLE001 — ghi lỗi, làm ảnh khác, chạy lại sau
            print(f"  [{i}/{len(can)}] lỗi: {type(e).__name__}")
            continue
        khong_phai = not a.ep_cv and not la_cv(goc)
        lap = lap_vong(goc)
        ban_ghi = {
            "anh": p.name, "mo_hinh": MO_HINH_OCR, **ts,
            "khong_phai_cv": khong_phai,
            # Trang có thư điện tử / điện thoại thì coi là trang đầu của một CV.
            "trang_dau": bool(_EMAIL.search(goc) or _SDT.search(goc)),
            "co_dau_mau": bool(_DAU_MAU.search(goc)),
            "so_ky_tu": len(goc),
            "lap_vong": lap >= LAP_SO_LAN,
            "van_ban": "" if khong_phai else che(goc),
        }
        nk = {"anh": p.name, **nhan_khau(goc)}
        del goc
        for f, r in ((FILE_OCR, ban_ghi), (FILE_NHAN_KHAU, nk)):
            with f.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
            f.chmod(0o600)
        print(f"  [{i}/{len(can)}] {ts['giay']:.0f} s, {ban_ghi['so_ky_tu']} ký tự"
              + (", CẮT CỤT" if ts["cat_cut"] else "") + (", không phải CV" if khong_phai else "")
              + (f", LẶP VÒNG ({lap} lần một dòng) — xem lại tay" if lap >= LAP_SO_LAN else ""))

    ds_kq = list(doc_jsonl(FILE_OCR))
    nk = list(doc_jsonl(FILE_NHAN_KHAU))
    print(f"\nTổng: {len(ds_kq)} ảnh · không phải CV {sum(d['khong_phai_cv'] for d in ds_kq)} · "
          f"trang đầu (có email/SĐT) {sum(d['trang_dau'] for d in ds_kq)} · "
          f"có dấu hiệu CV mẫu {sum(d['co_dau_mau'] for d in ds_kq)} · "
          f"bị cắt cụt {sum(d['cat_cut'] for d in ds_kq)} · "
          f"lặp vòng {sum(lap_vong(d['van_ban']) >= LAP_SO_LAN for d in ds_kq)}")
    print(f"Nhân khẩu tự ghi: giới tính {sum(d['gioi_tinh'] is not None for d in nk)}, "
          f"năm sinh {sum(d['nam_sinh'] is not None for d in nk)} / {len(nk)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
