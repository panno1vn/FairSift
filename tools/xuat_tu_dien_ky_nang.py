#!/usr/bin/env python3
"""Xuất danh mục kỹ năng đã duyệt của một database ra ``db/du_lieu/tu_dien_ky_nang.sql``.

Từ điển 563 kỹ năng được nạp vào database thật bằng ``tools/du_lieu_local/b2_nap_tu_dien.py`` (nhật ký
mục 27), từ một CSV nằm trong ``data/`` — thư mục không bao giờ vào image. Bản cài mới (Docker, máy chủ)
vì vậy chỉ có ~50 kỹ năng của ``db/seed.py``. Tệp SQL sinh ra ở đây mang đúng danh mục của database
nguồn và nạp lại được nhiều lần (chỉ thêm cái còn thiếu, so khoá ``lower(core.bo_dau(...))`` như hai
chỉ mục duy nhất), nên mọi bản cài cho ra cùng danh mục.

    python3 tools/xuat_tu_dien_ky_nang.py                 # nguồn: database sang_loc_cv (biến libpq)
    DB=ten_khac python3 tools/xuat_tu_dien_ky_nang.py

Sửa danh mục thì sửa ở database (giao diện quản trị / script nạp) rồi xuất lại; không sửa tay tệp SQL.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

GOC = Path(__file__).resolve().parents[1]
RA = GOC / "db" / "du_lieu" / "tu_dien_ky_nang.sql"

TRUY_VAN = """
SELECT json_build_object(
  'nhom', (SELECT json_agg(json_build_array(ma_nhom, ten_nhom, thu_tu_hien_thi) ORDER BY ma_nhom)
             FROM danh_muc.nhom_ky_nang),
  'ky_nang', (SELECT json_agg(json_build_array(k.ten_chuan, n.ma_nhom, k.mo_ta) ORDER BY k.ten_chuan)
                FROM danh_muc.ky_nang k LEFT JOIN danh_muc.nhom_ky_nang n USING (nhom_id)
               WHERE k.da_duyet AND k.dang_hoat_dong),
  'tu_dong_nghia', (SELECT json_agg(json_build_array(t.tu_dong_nghia, k.ten_chuan, t.nguon)
                                    ORDER BY k.ten_chuan, t.tu_dong_nghia)
                      FROM danh_muc.tu_dong_nghia t JOIN danh_muc.ky_nang k USING (ky_nang_id)
                     WHERE k.da_duyet AND k.dang_hoat_dong))
"""


def sql(x) -> str:
    if x is None:
        return "NULL"
    if isinstance(x, int):
        return str(x)
    return "'" + str(x).replace("'", "''") + "'"


def gia_tri(dong: list[list]) -> str:
    return ",\n".join("  (" + ", ".join(sql(c) for c in d) + ")" for d in dong)


def main() -> int:
    db = os.environ.get("DB", "sang_loc_cv")
    ra = subprocess.run(["psql", "-X", "-v", "ON_ERROR_STOP=1", "-d", db, "-Atc", TRUY_VAN],
                        capture_output=True, text=True)
    if ra.returncode:
        print(ra.stderr, file=sys.stderr)
        return 1
    d = json.loads(ra.stdout)
    RA.parent.mkdir(parents=True, exist_ok=True)
    RA.write_text(f"""-- =====================================================================
-- SINH RA bởi tools/xuat_tu_dien_ky_nang.py từ database "{db}" — KHÔNG sửa tay.
-- Danh mục kỹ năng đã duyệt: {len(d['nhom'])} nhóm, {len(d['ky_nang'])} kỹ năng, {len(d['tu_dong_nghia'])} từ đồng nghĩa.
--
-- Chỉ THÊM cái còn thiếu, so theo đúng khoá của chỉ mục duy nhất (lower(core.bo_dau(...))),
-- nên chạy lại bao nhiêu lần cũng ra cùng kết quả và không đụng tới kỹ năng / từ đồng nghĩa
-- quản trị viên đã sửa. Chạy bằng db/install.sh (cài mới) và deploy/trien_khai.sh (mỗi lần cập nhật).
-- =====================================================================
BEGIN;

INSERT INTO danh_muc.nhom_ky_nang (ma_nhom, ten_nhom, thu_tu_hien_thi)
SELECT v.ma_nhom, v.ten_nhom, v.thu_tu::smallint
  FROM (VALUES
{gia_tri(d['nhom'])}
  ) AS v(ma_nhom, ten_nhom, thu_tu)
 WHERE NOT EXISTS (SELECT 1 FROM danh_muc.nhom_ky_nang n WHERE n.ma_nhom = v.ma_nhom);

INSERT INTO danh_muc.ky_nang (ten_chuan, nhom_id, mo_ta, da_duyet)
SELECT v.ten_chuan, n.nhom_id, v.mo_ta, true
  FROM (VALUES
{gia_tri(d['ky_nang'])}
  ) AS v(ten_chuan, ma_nhom, mo_ta)
  LEFT JOIN danh_muc.nhom_ky_nang n ON n.ma_nhom = v.ma_nhom
 WHERE NOT EXISTS (SELECT 1 FROM danh_muc.ky_nang k
                    WHERE lower(core.bo_dau(k.ten_chuan)) = lower(core.bo_dau(v.ten_chuan)));

INSERT INTO danh_muc.tu_dong_nghia (ky_nang_id, tu_dong_nghia, nguon)
SELECT k.ky_nang_id, v.tu, v.nguon
  FROM (VALUES
{gia_tri(d['tu_dong_nghia'])}
  ) AS v(tu, ten_chuan, nguon)
  JOIN danh_muc.ky_nang k ON lower(core.bo_dau(k.ten_chuan)) = lower(core.bo_dau(v.ten_chuan))
 WHERE NOT EXISTS (SELECT 1 FROM danh_muc.tu_dong_nghia t
                    WHERE lower(core.bo_dau(t.tu_dong_nghia)) = lower(core.bo_dau(v.tu)))
   -- Một chuỗi đã là tên chuẩn của kỹ năng khác thì không làm từ đồng nghĩa (chuẩn hoá ra hai đích).
   AND NOT EXISTS (SELECT 1 FROM danh_muc.ky_nang k2
                    WHERE k2.ky_nang_id <> k.ky_nang_id
                      AND lower(core.bo_dau(k2.ten_chuan)) = lower(core.bo_dau(v.tu)));

COMMIT;
""", encoding="utf-8")
    print(f"Đã ghi {RA.relative_to(GOC)}: {len(d['nhom'])} nhóm, {len(d['ky_nang'])} kỹ năng, "
          f"{len(d['tu_dong_nghia'])} từ đồng nghĩa")
    return 0


if __name__ == "__main__":
    sys.exit(main())
