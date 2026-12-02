#!/usr/bin/env python3
"""Cho từng tệp CV trình diễn chạy qua đúng bộ đọc + bộ trích của worker, so với điều người viết CV định nói.

    .venv/bin/python tools/trinh_dien/kiem_doc.py            # từ điển lấy từ database sang_loc_cv_thu

Ảnh (OCR) bị bỏ qua nếu máy không có Tesseract — chúng được kiểm khi worker thật xử lý (nap.py in ra).
Mục đích: CV đẹp mà hệ thống đọc sai thì trình diễn hỏng; lệch thì sửa CV hoặc mẫu trước khi nạp.
"""
from __future__ import annotations

import os
import re
from datetime import date
import shutil
import subprocess
import sys
from pathlib import Path

THU_MUC = Path(__file__).resolve().parent
GOC = THU_MUC.parents[1]
sys.path.insert(0, str(THU_MUC))
sys.path.insert(0, str(GOC / "backend"))

from sang_loc.ai import doc_van_ban  # noqa: E402
from sang_loc.ai.che_danh_tinh import la_cv  # noqa: E402
from sang_loc.ai.trich_xuat import BoTrichXuat  # noqa: E402
from ung_vien import UNG_VIEN  # noqa: E402


def tu_dien(db: str) -> list[tuple[str, str]]:
    sql = """SELECT ten_chuan || E'\\t' || ten_chuan FROM danh_muc.ky_nang WHERE da_duyet AND dang_hoat_dong
             UNION ALL
             SELECT t.tu_dong_nghia || E'\\t' || k.ten_chuan FROM danh_muc.tu_dong_nghia t
               JOIN danh_muc.ky_nang k USING (ky_nang_id) WHERE k.da_duyet AND k.dang_hoat_dong"""
    ra = subprocess.run(["psql", "-X", "-d", db, "-Atc", sql], capture_output=True, text=True, check=True)
    return [tuple(d.split("\t", 1)) for d in ra.stdout.splitlines() if "\t" in d]


_THANG = {t: i for i, t in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov",
                                       "dec"), 1)}


def _moc(s: str) -> int:
    """'03/2021', 'Jun 2023', 'nay', 'Present' → số tháng tính từ năm 0 (cách đếm của bộ trích)."""
    if s.lower() in ("nay", "present"):
        h = date.today()
        return h.year * 12 + h.month
    m = re.match(r"(\d{1,2})/(\d{4})", s) or re.match(r"([A-Za-z]{3})\w* (\d{4})", s)
    thang = int(m.group(1)) if m.group(1).isdigit() else _THANG[m.group(1)[:3].lower()]
    return int(m.group(2)) * 12 + thang


def nam_mong_doi(uv: dict) -> float | None:
    """Số năm người viết CV định nói: con số ghi rõ ở phần giới thiệu, không có thì cộng các mốc (gộp chồng lấn)."""
    m = re.search(r"(\d+)\s*(?:năm|years?)\s*(?:of\s+)?(?:kinh nghiệm|experience)", uv["gioi_thieu"])
    if m:
        return float(m.group(1))
    if re.search(r"chưa có kinh nghiệm", uv["gioi_thieu"]):
        return 0.0
    khoang = sorted((_moc(k["tu"]) - 1, _moc(k["den"])) for k in uv["kinh_nghiem"] if k.get("tu"))
    if not khoang:
        return None
    tong, (a0, b0) = 0, khoang[0]
    for a, b in khoang[1:]:
        if a <= b0:
            b0 = max(b0, b)
        else:
            tong, (a0, b0) = tong + b0 - a0, (a, b)
    return round((tong + b0 - a0) / 12, 1)


def main() -> int:
    bo = BoTrichXuat(tu_dien(os.environ.get("DB", "sang_loc_cv_thu")))
    co_ocr = shutil.which("tesseract") is not None
    loi, so_chu = 0, []
    print(f"{'tệp':40s} {'nguồn':7s} {'trang':>5s} {'chữ':>5s} {'năm':>5s} {'mong':>5s} {'bậc':9s} {'ngoại ngữ':14s} kỹ năng")
    for uv in UNG_VIEN:
        tep = THU_MUC / "tep_cv" / uv["tep"]
        duoi = tep.suffix.lower().lstrip(".")
        try:
            vb = doc_van_ban.doc(tep.read_bytes(), duoi)
        except doc_van_ban.LoiDocVanBan as e:
            if not co_ocr:
                print(f"{uv['tep']:40s} (cần OCR — máy không có Tesseract, kiểm khi worker xử lý)")
                continue
            raise e
        kq = bo.trich(vb.noi_dung)
        mong = nam_mong_doi(uv)
        nn = ", ".join(f"{x['chung_chi']} {x.get('diem', '')}".strip() for x in kq.ngoai_ngu) or "—"
        canh = []
        if not la_cv(vb.noi_dung):
            canh.append("không nhận ra là CV")
        if (mong is None) != (kq.so_nam_kinh_nghiem is None) or (
                mong is not None and abs(mong - kq.so_nam_kinh_nghiem) > 0.15):
            canh.append("số năm lệch")
        chu = len(vb.noi_dung.split())
        so_chu.append(chu)
        print(f"{uv['tep']:40s} {vb.nguon:7s} {vb.so_trang:5d} {chu:5d} "
              f"{kq.so_nam_kinh_nghiem if kq.so_nam_kinh_nghiem is not None else '—':>5} "
              f"{mong if mong is not None else '—':>5} {kq.bac_hoc or '—':9s} {nn:14s} {len(kq.ky_nang)} kỹ năng"
              + (f"   ⚠ {'; '.join(canh)}" if canh else ""))
        loi += bool(canh)
    so_chu.sort()
    if so_chu:
        n = len(so_chu)
        print(f"\nSố chữ: ngắn nhất {so_chu[0]}, p10 {so_chu[n // 10]}, trung vị {so_chu[n // 2]}, "
              f"p90 {so_chu[9 * n // 10]}, dài nhất {so_chu[-1]}  (CV thật: 272 / 457 / 742)")
    print(f"{loi} CV có cảnh báo")
    return 1 if loi else 0


if __name__ == "__main__":
    sys.exit(main())
