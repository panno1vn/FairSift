#!/usr/bin/env python3
"""Bước 2d — nạp từ điển kỹ năng đã duyệt tay vào ``danh_muc.ky_nang`` / ``tu_dong_nghia``.

Đọc ``data/thu_local/b2_tu_dien_duyet.csv`` (đầu ra 2c, cột ``giu`` đã điền).
Chỉ dòng ``giu = c`` được nạp. Có thể sửa ``ten_chuan`` / ``nhom`` / ``tu_dong_nghia``
ngay trong CSV trước khi nạp.

Cách nạp — chạy lại nhiều lần vẫn ra cùng kết quả:

- Tìm kỹ năng đích theo khoá ``lower(core.bo_dau(...))``, đúng như chỉ mục
  ``ky_nang_ten_chuan_uq``: trùng tên chuẩn có sẵn → dùng kỹ năng đó; trùng một từ
  đồng nghĩa có sẵn → gộp vào kỹ năng của từ đồng nghĩa ấy; không thì tạo mới.
- Kỹ năng **tạo mới** mang ``da_duyet = false`` (kỹ năng AI đề xuất, chưa dùng để
  chấm điểm) — trừ khi chạy với ``--danh-dau-da-duyet``. Kỹ năng **có sẵn** (từ
  ``db/seed.py`` hoặc quản trị viên nhập) không bị sửa tên, nhóm hay ``da_duyet``.
- Từ đồng nghĩa mới mang ``nguon = 'ai_de_xuat'``. Chuỗi đã là tên chuẩn hoặc từ
  đồng nghĩa của kỹ năng **khác** thì bỏ qua và báo xung đột — chỉ mục
  ``tu_dong_nghia_uq`` buộc một chuỗi chỉ trỏ tới một kỹ năng.
- Nhóm kỹ năng có trong ``db/seed.py`` mà database chưa có (database dựng từ seed cũ) thì
  thêm trước, cùng giao dịch. Dòng CSV có nhóm mà database vẫn không có thì dừng — trước đây
  kỹ năng nhận ``nhom_id = NULL`` mà không báo gì.
- Cả lượt nạp trong một giao dịch: lỗi ở đâu thì không ghi gì.

    python3 tools/du_lieu_local/b2_nap_tu_dien.py --kiem-tra   # chỉ kiểm CSV, không cần database
    .venv/bin/python tools/du_lieu_local/b2_nap_tu_dien.py --thu   # chạy thật rồi ROLLBACK
    .venv/bin/python tools/du_lieu_local/b2_nap_tu_dien.py         # nạp

Kết nối như ``db/seed.py``: biến môi trường của libpq (``PGHOST``, ``PGUSER``…), tên
database lấy từ ``DB`` (mặc định ``sang_loc_cv``), ghi bằng ``SET ROLE dis_owner``.
"""

from __future__ import annotations

import argparse
import csv
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

from b2_tu_dien import FILE_CSV, GOC, doc_seed, khoa

TACH_TDN = " | "   # cách 2c nối các từ đồng nghĩa trong một ô


# ------------------------------------------------------------- đọc CSV ----

def doc_csv(p: Path) -> list[dict]:
    with p.open(encoding="utf-8-sig", newline="") as f:
        dong = list(csv.DictReader(f))
    for i, r in enumerate(dong, start=2):     # dòng 1 là tiêu đề
        r["_dong"] = i
        r["_giu"] = r.get("giu", "").strip().lower()[:1]
        r["ten_chuan"] = r["ten_chuan"].strip()
        r["nhom"] = r["nhom"].strip()
        r["_tdn"] = [t.strip() for t in r.get("tu_dong_nghia", "").split("|") if t.strip()]
    return dong


def kiem_csv(dong: list[dict], ma_nhom: set[str]) -> tuple[list[str], list[str]]:
    """Kiểm các dòng sẽ nạp (``giu = c``; chưa duyệt thì kiểm luôn để thấy lỗi sớm).

    Trả về (lỗi, cảnh báo). Lỗi chặn việc nạp; cảnh báo thì không.
    So bằng ``khoa()`` — chặt hơn ``bo_dau`` của database (bỏ cả dấu cách quanh
    ``/ - . & +``), nên qua được ở đây thì không vướng chỉ mục duy nhất.
    """
    loi, canh_bao = [], []
    giu_sai = [r for r in dong if r["_giu"] not in ("", "c", "k")]
    for r in giu_sai:
        loi.append(f"dòng {r['_dong']}: giu = {r['giu']!r}, chỉ nhận c / k")

    xet = [r for r in dong if r["_giu"] != "k"]
    chu = {}                                   # khoá chuỗi → (dòng, tên chuẩn)
    for r in xet:
        if not r["ten_chuan"]:
            loi.append(f"dòng {r['_dong']}: ten_chuan trống")
            continue
        if r["nhom"] and r["nhom"] not in ma_nhom:
            loi.append(f"dòng {r['_dong']} ({r['ten_chuan']}): nhóm lạ {r['nhom']!r}")
        if not r["nhom"]:
            canh_bao.append(f"dòng {r['_dong']} ({r['ten_chuan']}): không có nhóm → nhom_id NULL")
        for s in [r["ten_chuan"], *r["_tdn"]]:
            k = khoa(s)
            if k in chu and chu[k][1] != r["ten_chuan"]:
                loi.append(f"'{s}' (dòng {r['_dong']}, {r['ten_chuan']}) trùng với "
                           f"dòng {chu[k][0]} ({chu[k][1]})")
            chu.setdefault(k, (r["_dong"], r["ten_chuan"]))
    return loi, canh_bao


# ------------------------------------------------------------- database ----

def nap(dong: list[dict], thu: bool, danh_dau_da_duyet: bool,
        nhom_seed: list[tuple[str, str, int]]) -> Counter:
    # Import ở đây: --kiem-tra không cần SQLAlchemy.
    import sqlalchemy as sa
    from sqlalchemy.orm import Session

    sys.path.insert(0, str(GOC / "db"))
    from models import KyNang, NhomKyNang, TuDongNghia  # noqa: E402

    db = os.environ.get("DB", "sang_loc_cv")
    may = sa.create_engine(f"postgresql+psycopg:///{db}", future=True)
    dem = Counter()
    k_db = lambda cot: sa.func.lower(sa.func.core.bo_dau(cot))  # noqa: E731

    with Session(may) as s:
        s.execute(sa.text("SET ROLE dis_owner"))
        nhom = {n.ma_nhom: n.nhom_id for n in s.scalars(sa.select(NhomKyNang))}
        for ma, ten, thu_tu in nhom_seed:
            if ma not in nhom:
                n = NhomKyNang(ma_nhom=ma, ten_nhom=ten, thu_tu_hien_thi=thu_tu)
                s.add(n)
                s.flush()
                nhom[ma] = n.nhom_id
                dem["nhóm kỹ năng thêm theo seed"] += 1
        thieu = sorted({r["nhom"] for r in dong if r["_giu"] == "c" and r["nhom"] and r["nhom"] not in nhom})
        if thieu:
            s.rollback()
            raise SystemExit(f"Nhóm trong CSV mà database và seed.py đều không có: {', '.join(thieu)} — dừng.")

        def tim_ky_nang(chuoi: str) -> tuple[KyNang | None, str]:
            """Kỹ năng mà chuỗi đã trỏ tới: theo tên chuẩn, rồi theo từ đồng nghĩa."""
            kn = s.scalar(sa.select(KyNang).where(k_db(KyNang.ten_chuan) == k_db(sa.literal(chuoi))))
            if kn:
                return kn, "ten_chuan"
            kn = s.scalar(sa.select(KyNang).join(TuDongNghia).where(
                k_db(TuDongNghia.tu_dong_nghia) == k_db(sa.literal(chuoi))))
            return kn, ("tu_dong_nghia" if kn else "")

        for r in dong:
            if r["_giu"] != "c":
                continue
            kn, qua = tim_ky_nang(r["ten_chuan"])
            if kn is None:
                kn = KyNang(ten_chuan=r["ten_chuan"], nhom_id=nhom.get(r["nhom"]),
                            da_duyet=danh_dau_da_duyet)
                s.add(kn)
                s.flush()
                dem["kỹ năng tạo mới"] += 1
            else:
                dem["kỹ năng đã có"] += 1
                if qua == "tu_dong_nghia":
                    print(f"  gộp: '{r['ten_chuan']}' đã là từ đồng nghĩa của '{kn.ten_chuan}'")
                    dem["gộp vào kỹ năng khác"] += 1
                    # Tên chuẩn của dòng CSV giờ là một cách viết, đã có trong DB.
                ma_cu = next((m for m, i in nhom.items() if i == kn.nhom_id), "")
                if r["nhom"] and ma_cu != r["nhom"]:
                    print(f"  nhóm khác: '{kn.ten_chuan}' trong DB là {ma_cu or 'NULL'}, "
                          f"CSV ghi {r['nhom']} — giữ như DB")
                    dem["nhóm khác, giữ DB"] += 1

            for tdn in r["_tdn"]:
                dich, _ = tim_ky_nang(tdn)
                if dich is None:
                    s.add(TuDongNghia(ky_nang_id=kn.ky_nang_id, tu_dong_nghia=tdn,
                                      nguon="ai_de_xuat"))
                    s.flush()      # để lần tìm sau thấy ngay chuỗi vừa thêm
                    dem["từ đồng nghĩa thêm"] += 1
                elif dich.ky_nang_id == kn.ky_nang_id:
                    dem["từ đồng nghĩa đã có"] += 1
                else:
                    print(f"  xung đột: '{tdn}' (của '{r['ten_chuan']}') đã trỏ tới "
                          f"'{dich.ten_chuan}' — bỏ qua")
                    dem["từ đồng nghĩa xung đột, bỏ qua"] += 1

        if thu:
            s.rollback()
            print("--thu: đã ROLLBACK, database không đổi.")
        else:
            s.commit()
    return dem


# ----------------------------------------------------------------- main ----

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--csv", type=Path, default=FILE_CSV)
    ap.add_argument("--kiem-tra", action="store_true",
                    help="chỉ kiểm CSV, không kết nối database")
    ap.add_argument("--thu", action="store_true", help="nạp trong giao dịch rồi ROLLBACK")
    ap.add_argument("--danh-dau-da-duyet", action="store_true",
                    help="kỹ năng tạo mới mang da_duyet = true (mặc định false)")
    a = ap.parse_args()

    nhom, _, _ = doc_seed()
    dong = doc_csv(a.csv)
    giu = Counter(r["_giu"] for r in dong)
    print(f"{a.csv.name}: {len(dong)} dòng — giữ {giu['c']}, bỏ {giu['k']}, chưa duyệt {giu['']}")

    loi, canh_bao = kiem_csv(dong, {m for m, _, _ in nhom})
    for x in canh_bao:
        print(f"  cảnh báo: {x}")
    for x in loi:
        print(f"  LỖI: {x}")
    so_tdn = sum(len(r["_tdn"]) for r in dong if r["_giu"] == "c")
    print(f"Sẽ nạp: {giu['c']} kỹ năng, {so_tdn} từ đồng nghĩa; {len(loi)} lỗi, "
          f"{len(canh_bao)} cảnh báo")
    if a.kiem_tra:
        return 1 if loi else 0
    if loi:
        print("Dừng: sửa lỗi trong CSV trước khi nạp.")
        return 1
    if giu[""]:
        print(f"Dừng: còn {giu['']} dòng chưa duyệt (cột 'giu' trống).")
        return 1

    dem = nap(dong, a.thu, a.danh_dau_da_duyet, nhom)
    for ten, n in dem.items():
        print(f"  {ten}: {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
