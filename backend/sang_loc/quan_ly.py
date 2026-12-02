"""Lệnh quản trị chạy một lần (job triển khai), KHÔNG chạy trong API hay worker:

    python -m sang_loc.quan_ly dang-ky-mo-hinh mo_hinh/cham-diem-v3 [--dung-ngay]

Kết nối bằng ``SANG_LOC_CSDL_QUAN_TRI_URL`` (chủ lược đồ / superuser — chỉ job triển khai có), không phải
``dis_app``. ``--dung-ngay`` chuyển ``dang_su_dung`` sang gói này và tắt phiên bản ``cham_diem`` cũ trong
cùng một giao dịch (chỉ mục ``phien_ban_dang_dung_uq`` chặn hai bản cùng dùng). Đây là bước con người
quyết định của cổng thăng cấp — worker không tự bật mô hình mới.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import sqlalchemy as sa

from .ai.mo_hinh import nap_goi


def dang_ky_mo_hinh(url: str, thu_muc: Path, dung_ngay: bool) -> None:
    goi = nap_goi(thu_muc)       # kiểm sha256 và thứ tự đặc trưng trước khi đăng ký
    tham_so = {k: v for k, v in goi.meta.items() if k not in ("phan_vi_diem_tho",)}
    with sa.create_engine(url).begin() as kn:
        kn.execute(sa.text("""
            INSERT INTO danh_muc.phien_ban_mo_hinh (ma_phien_ban, loai_mo_hinh, nha_cung_cap, ten_mo_hinh, tham_so)
            VALUES (:ma, 'cham_diem', 'Nội bộ', :ten, CAST(:ts AS jsonb))
            ON CONFLICT (ma_phien_ban) DO UPDATE SET tham_so = EXCLUDED.tham_so
             WHERE danh_muc.phien_ban_mo_hinh.ten_mo_hinh = EXCLUDED.ten_mo_hinh"""),
            {"ma": goi.ma_phien_ban, "ten": goi.ten_mo_hinh, "ts": json.dumps(tham_so, ensure_ascii=False)})
        if dung_ngay:
            kn.execute(sa.text("""
                UPDATE danh_muc.phien_ban_mo_hinh SET dang_su_dung = false, ngay_ket_thuc = now()
                 WHERE loai_mo_hinh = 'cham_diem' AND dang_su_dung AND ma_phien_ban <> :ma"""), {"ma": goi.ma_phien_ban})
            kn.execute(sa.text("UPDATE danh_muc.phien_ban_mo_hinh SET dang_su_dung = true, ngay_ket_thuc = NULL "
                               "WHERE ma_phien_ban = :ma"), {"ma": goi.ma_phien_ban})
    print(f"đã đăng ký {goi.ma_phien_ban}" + (" và chuyển sang dùng" if dung_ngay else " (chưa dùng)"))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="lenh", required=True)
    p = sub.add_parser("dang-ky-mo-hinh", help="đăng ký gói mô hình chấm điểm")
    p.add_argument("thu_muc", type=Path)
    p.add_argument("--dung-ngay", action="store_true")
    a = ap.parse_args()
    url = os.environ.get("SANG_LOC_CSDL_QUAN_TRI_URL")
    if not url:
        ap.error("thiếu SANG_LOC_CSDL_QUAN_TRI_URL")
    if a.lenh == "dang-ky-mo-hinh":
        dang_ky_mo_hinh(url, a.thu_muc, a.dung_ngay)
    return 0


if __name__ == "__main__":
    sys.exit(main())
