#!/usr/bin/env python3
"""Bước 8a' — sau OCR: tìm ảnh CV trùng nội dung và đề xuất gộp các trang của cùng một CV.

Đọc ``b8_ocr.jsonl`` (văn bản **đã che**) và ảnh gốc (chỉ để lấy cỡ ảnh, hash hình và thứ tự tải
lên). **Không in nội dung CV** — màn hình và file ra chỉ có tên ảnh, điểm số, lý do.

- **Trùng**: hai ảnh có văn bản giống nhau (Jaccard trên bộ ba từ ≥ ``NGUONG_TRUNG``) là cùng một
  trang đăng hai lần → giữ ảnh có độ phân giải cao hơn.
- **Trang tiếp theo**: ảnh không có dấu hiệu trang đầu (không có dấu che họ tên / liên hệ, không có
  mục mở đầu kiểu "mục tiêu", "giới thiệu", "objective"…) được gắn vào ảnh tải lên **ngay trước** nó
  nếu hai ảnh cùng cỡ và cùng mẫu (hash hình gần nhau). Không đủ chắc thì đánh dấu ``can_kiem``.

Ghi ``data/cv_that/b8_de_xuat_gop.csv`` để người dùng mở ảnh xem và sửa cột ``cv_id``. Sau khi
duyệt, ``--ap-dung`` ghi ``gop_trang.csv`` (mọi ảnh, kể cả CV một trang, để ``cv_id`` ổn định) và
``trung.csv`` (ảnh trùng, ``b8_danh_gia.doc_cv_that`` bỏ qua); thêm ``--chuyen`` để chuyển ảnh
trùng vào ``_trung_lap/``.

    .venv/bin/python tools/du_lieu_local/b8_trung_gop.py            # đề xuất
    .venv/bin/python tools/du_lieu_local/b8_trung_gop.py --ap-dung [--chuyen]
"""

from __future__ import annotations

import argparse
import csv
import re
import shutil
import sys
from pathlib import Path
from collections import Counter

from b2_tu_dien import GOC, doc_jsonl
from b8_ocr import FILE_OCR, THU_MUC_ANH, THU_MUC_RA

# CV đã có mã (và có nhãn ở b8_gan_tay.csv / b8_nhan_claude.json) phải giữ nguyên mã.
FILE_TRICH_THAT = THU_MUC_RA / "b8_trich_xuat.jsonl"

FILE_DE_XUAT = THU_MUC_RA / "b8_de_xuat_gop.csv"
FILE_GOP = THU_MUC_RA / "gop_trang.csv"
FILE_TRUNG = THU_MUC_RA / "trung.csv"
NGUONG_TRUNG = 0.5
TIEN_TO = "that"
HASH_CUNG_MAU = 40          # trên 256 bit; cặp ảnh khác mẫu thường lệch > 60
_DAU_CHE = re.compile(r"\[(?:HỌ TÊN|EMAIL|SĐT|ĐỊA CHỈ|ĐÃ CHE)\]")
_MO_DAU = re.compile(r"mục\s*tiêu|muc\s*tieu|giới\s*thiệu|gioi\s*thieu|thông\s*tin\s*cá\s*nhân|"
                     r"objective|summary|profile|about\s*me|contact|liên\s*hệ|lien\s*he", re.I)


def chuan(van_ban: str) -> set[tuple[str, ...]]:
    t = re.findall(r"\w+", _DAU_CHE.sub(" ", van_ban.lower()))
    return {tuple(t[i:i + 3]) for i in range(len(t) - 2)}


def jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


def dhash(anh, n: int = 16) -> int:
    from PIL import Image

    p = Image.open(anh).convert("L").resize((n + 1, n), Image.LANCZOS).get_flattened_data()
    return sum(1 << (r * n + c) for r in range(n) for c in range(n) if p[r * (n + 1) + c] > p[r * (n + 1) + c + 1])


def thu_tu_tai(ten: str) -> int:
    """Ảnh tải từ Facebook: số thứ hai trong tên tăng theo thứ tự tải lên."""
    phan = ten.split("_")
    return int(phan[1]) if len(phan) > 2 and phan[1].isdigit() else 0


def de_xuat() -> int:
    from PIL import Image

    ma_cu = {a: d["cv_id"] for d in doc_jsonl(FILE_TRICH_THAT) for a in d["anh"]} if FILE_TRICH_THAT.exists() else {}
    ds = [d for d in doc_jsonl(FILE_OCR) if (THU_MUC_ANH / d["anh"]).exists()]
    cv = [d for d in ds if not d["khong_phai_cv"] and d["van_ban"].strip()]
    co = {d["anh"]: Image.open(THU_MUC_ANH / d["anh"]).size for d in cv}
    hh = {d["anh"]: dhash(THU_MUC_ANH / d["anh"]) for d in cv}
    sh = {d["anh"]: chuan(d["van_ban"]) for d in cv}

    # 1. Trùng nội dung: gom theo cụm, giữ ảnh lớn nhất.
    cha = {d["anh"]: d["anh"] for d in cv}

    def goc(x):
        while cha[x] != x:
            x = cha[x]
        return x
    ten = sorted(sh)
    diem_cao = []
    for i, a in enumerate(ten):
        for b in ten[i + 1:]:
            j = jaccard(sh[a], sh[b])
            if j >= 0.2:
                diem_cao.append(j)
            if j >= NGUONG_TRUNG:
                cha[goc(b)] = goc(a)
    cum = {}
    for a in ten:
        cum.setdefault(goc(a), []).append(a)
    trung = {}
    for v in cum.values():
        giu = max(v, key=lambda a: (a in ma_cu, co[a][0] * co[a][1], a))
        for a in v:
            if a != giu:
                trung[a] = giu
    print(f"{len(ds)} ảnh đã OCR · không phải CV {sum(d['khong_phai_cv'] for d in ds)} · trống "
          f"{sum(not d['khong_phai_cv'] and not d['van_ban'].strip() for d in ds)} · CV {len(cv)}")
    print(f"Trùng nội dung (Jaccard ≥ {NGUONG_TRUNG}): {len(trung)} ảnh thừa trong "
          f"{sum(len(v) > 1 for v in cum.values())} cụm. Phân bố Jaccard ≥ 0,2: "
          + str(sorted(Counter(round(j, 1) for j in diem_cao).items())))

    # 2. Gộp trang: duyệt theo thứ tự tải lên, bỏ ảnh trùng.
    con = sorted((d for d in cv if d["anh"] not in trung), key=lambda d: (thu_tu_tai(d["anh"]), d["anh"]))
    dong, truoc = [], None
    so_cv = max((int(m.split("-")[1]) for m in ma_cu.values()), default=0)
    for d in con:
        a = d["anh"]
        if a in ma_cu:
            dong.append({"anh": a, "cv_id": ma_cu[a], "ly_do": "giữ mã cũ (đã có nhãn)", "can_kiem": "",
                         "co_anh": f"{co[a][0]}x{co[a][1]}", "so_ky_tu": len(d["van_ban"])})
            truoc = {"anh": a, "cv_id": ma_cu[a]}
            continue
        dau = bool(_DAU_CHE.search(d["van_ban"]) or _MO_DAU.search(d["van_ban"][:600]))
        cung_mau = truoc is not None and bin(hh[a] ^ hh[truoc["anh"]]).count("1") <= HASH_CUNG_MAU
        cung_co = truoc is not None and co[a] == co[truoc["anh"]]
        if not dau and truoc is not None:
            cv_id, ly_do = truoc["cv_id"], "không có dấu hiệu trang đầu; ghép vào ảnh tải ngay trước"
            kiem = not (cung_mau and cung_co)
            if kiem:
                ly_do += " (khác cỡ hoặc khác mẫu — xem lại)"
        else:
            so_cv += 1
            cv_id, ly_do, kiem = f"{TIEN_TO}-{so_cv:03d}", "trang đầu" if dau else "ảnh đầu tiên", False
            # Trang đầu nhưng cùng mẫu, cùng cỡ với ảnh trước và ngay sau nó: có thể vẫn là trang sau.
            if dau and cung_mau and cung_co:
                kiem, ly_do = True, "trang đầu nhưng cùng mẫu, cùng cỡ với ảnh trước — có thể là trang sau, xem lại"
        r = {"anh": a, "cv_id": cv_id, "ly_do": ly_do, "can_kiem": "x" if kiem else "",
             "co_anh": f"{co[a][0]}x{co[a][1]}", "so_ky_tu": len(d["van_ban"])}
        dong.append(r)
        truoc = {"anh": a, "cv_id": cv_id}
    for a, giu in sorted(trung.items()):
        j = jaccard(sh[a], sh[giu])
        dong.append({"anh": a, "cv_id": "", "ly_do": f"TRÙNG với {giu}", "can_kiem": "x" if j < 0.8 else "",
                     "co_anh": f"{co[a][0]}x{co[a][1]}", "so_ky_tu": len(next(d for d in cv if d["anh"] == a)["van_ban"])})
    with FILE_DE_XUAT.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(dong[0]))
        w.writeheader()
        w.writerows(dong)
    so_trang = Counter(r["cv_id"] for r in dong if r["cv_id"])
    print(f"Đề xuất: {len(so_trang)} CV — " + ", ".join(
        f"{k} trang: {v}" for k, v in sorted(Counter(so_trang.values()).items()))
          + f"; cần xem lại {sum(r['can_kiem'] == 'x' for r in dong)} ảnh")
    print(f"→ {FILE_DE_XUAT.relative_to(GOC)}  (mở ảnh, sửa cột cv_id; xoá chữ ở can_kiem khi đã xem)")
    return 0


def ap_dung(chuyen: bool) -> int:
    with FILE_DE_XUAT.open(encoding="utf-8-sig") as f:
        dong = list(csv.DictReader(f))
    if any(r["can_kiem"].strip() for r in dong):
        print(f"Còn {sum(bool(r['can_kiem'].strip()) for r in dong)} ảnh chưa xem (cột can_kiem). Dừng.")
        return 1
    gop = [r for r in dong if r["cv_id"].strip()]
    trung = [(r["anh"], r["ly_do"].removeprefix("TRÙNG với ").strip()) for r in dong if not r["cv_id"].strip()]
    with FILE_GOP.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["anh", "cv_id"])
        w.writerows((r["anh"], r["cv_id"].strip()) for r in gop)
    with FILE_TRUNG.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["anh", "giu_anh"])
        w.writerows(trung)
    print(f"→ {FILE_GOP.relative_to(GOC)} ({len(gop)} ảnh, {len({r['cv_id'] for r in gop})} CV), "
          f"{FILE_TRUNG.relative_to(GOC)} ({len(trung)} ảnh trùng)")
    if chuyen:
        (THU_MUC_ANH / "_trung_lap").mkdir(exist_ok=True)
        for a, _ in trung:
            if (THU_MUC_ANH / a).exists():
                shutil.move(THU_MUC_ANH / a, THU_MUC_ANH / "_trung_lap" / a)
        print(f"Đã chuyển {len(trung)} ảnh trùng vào {THU_MUC_ANH / '_trung_lap'}")
    return 0


def main() -> int:
    global THU_MUC_ANH, FILE_OCR, FILE_TRICH_THAT, FILE_DE_XUAT, FILE_GOP, FILE_TRUNG, TIEN_TO
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ap-dung", action="store_true")
    ap.add_argument("--chuyen", action="store_true", help="với --ap-dung: chuyển ảnh trùng vào _trung_lap/")
    # Vòng 4: --thu-muc /mnt/e/cv_that/cv_eng --ra data/cv_that_v4 --tien-to v4 (mã v4-001…, không lẫn mã that-…).
    ap.add_argument("--thu-muc", type=Path, default=THU_MUC_ANH)
    ap.add_argument("--ra", type=Path, default=THU_MUC_RA)
    ap.add_argument("--tien-to", default=TIEN_TO)
    a = ap.parse_args()
    THU_MUC_ANH, TIEN_TO = a.thu_muc, a.tien_to
    FILE_OCR, FILE_TRICH_THAT, FILE_DE_XUAT, FILE_GOP, FILE_TRUNG = (
        a.ra.resolve() / f.name for f in (FILE_OCR, FILE_TRICH_THAT, FILE_DE_XUAT, FILE_GOP, FILE_TRUNG))
    sys.stdout.reconfigure(line_buffering=True)
    return ap_dung(a.chuyen) if a.ap_dung else de_xuat()


if __name__ == "__main__":
    sys.exit(main())
