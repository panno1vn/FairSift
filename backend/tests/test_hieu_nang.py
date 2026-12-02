"""Hiệu năng bảng xếp hạng dưới RLS — yêu cầu phi chức năng: 1.000 hồ sơ tải dưới 2 giây (mục 6.7).

Trước migration 0008 truy vấn này mất ~11 giây bằng role chuyên viên (10 ms khi bỏ qua RLS), vì hàm
kiểm phạm vi chạy cho mọi tin tuyển dụng mỗi lần kiểm một đơn. Phụ thuộc tốc độ máy nên chỉ chạy khi
đặt ``SANG_LOC_THU_HIEU_NANG=1``. Lần đầu sinh 1.000 đơn đã chấm cho vị trí ``DO-1000`` (giữ lại cho
các lần sau).
"""
from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

import pytest
import sqlalchemy as sa

from .conftest import DB_THU, QUAN_TRI_URL, dang_nhap

pytestmark = pytest.mark.skipif(os.environ.get("SANG_LOC_THU_HIEU_NANG") != "1",
                                reason="đặt SANG_LOC_THU_HIEU_NANG=1 để đo hiệu năng")
NGUONG_GIAY = 2.0


def test_bang_xep_hang_1000_ho_so_duoi_2_giay(client):
    with sa.create_engine(QUAN_TRI_URL).connect() as kn:
        vt = kn.execute(sa.text("SELECT vi_tri_id FROM tuyen_dung.vi_tri_tuyen_dung WHERE ma_vi_tri = 'DO-1000'")).scalar()
    if vt is None:
        subprocess.run(["psql", "-q", "-d", DB_THU, "-f", str(Path(__file__).parent / "du_lieu" / "sinh_1000.sql")],
                       check=True, capture_output=True)
        with sa.create_engine(QUAN_TRI_URL).connect() as kn:
            vt = kn.execute(sa.text("SELECT vi_tri_id FROM tuyen_dung.vi_tri_tuyen_dung "
                                    "WHERE ma_vi_tri = 'DO-1000'")).scalar_one()
    h = dang_nhap(client, "cvtuyendung@congty.vn")
    client.get(f"/vi-tri/{vt}/xep-hang", params={"gioi_han": 20}, headers=h)    # làm nóng
    bat_dau = time.perf_counter()
    r = client.get(f"/vi-tri/{vt}/xep-hang", params={"gioi_han": 1000}, headers=h)
    giay = time.perf_counter() - bat_dau
    assert r.status_code == 200 and len(r.json()["dong"]) == 1000
    assert giay < NGUONG_GIAY, f"bảng xếp hạng 1.000 hồ sơ mất {giay:.2f} giây"
