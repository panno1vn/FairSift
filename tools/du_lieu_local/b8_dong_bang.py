#!/usr/bin/env python3
"""Đóng băng điểm của mô hình vòng 2 trên tập kiểm tra K, dựng bằng **đúng bộ đồ của nó**.

Mô hình vòng 2 (``b7_mo_hinh.vong2.txt``) học trên đặc trưng dựng từ từ điển cũ
(``b2_tu_dien_duyet.vong1.csv``, 332 kỹ năng) và bản trích xuất CV thật cũ
(``b8_trich_xuat.vong2.jsonl``). Vòng 3 đổi sang từ điển 563 kỹ năng và trích lại mọi CV. Chấm mô
hình cũ bằng đặc trưng mới thì nó bị thiệt (đặc trưng lệch khỏi lúc học), nên tiêu chí 3 ("mới
không kém cũ") phải so **cả hệ thống**: mô hình cũ + từ điển cũ với mô hình mới + từ điển mới.

Script dựng lại tập kiểm tra bằng bộ đồ cũ, chấm mô hình vòng 2, **kiểm tái lập** NDCG@20 khớp số
đã báo ở ``b8_ket_qua_3_3.json`` (cả hai cột), rồi mới ghi điểm từng cặp vào
``data/cv_that/b8_diem_mo_hinh_vong2.json``. ``b8_mo_rong.py --cham-vong3`` đọc file này.

    .venv/bin/python tools/du_lieu_local/b8_dong_bang.py
"""

from __future__ import annotations

import hashlib
import json
import sys

import b2_tu_dien

# Phải trỏ lại TRƯỚC khi nạp các module khác: chúng chép FILE_CSV / FILE_VAO lúc import.
b2_tu_dien.FILE_CSV = b2_tu_dien.THU_MUC / "b2_tu_dien_duyet.vong1.csv"
b2_tu_dien.FILE_VAO = b2_tu_dien.THU_MUC / "b1_tin_tuyen_dung.vong1.jsonl"

import b7_huan_luyen as b7          # noqa: E402
import b8_danh_gia                  # noqa: E402
import b8_mo_rong                   # noqa: E402
from b8_ocr import THU_MUC_RA       # noqa: E402

FILE_MO_HINH_CU = b7.THU_MUC / "b7_mo_hinh.vong2.txt"
FILE_KQ_CU = b7.THU_MUC / "b7_ket_qua.vong2.json"
FILE_TRICH_CU = THU_MUC_RA / "b8_trich_xuat.vong2.jsonl"
FILE_RA = THU_MUC_RA / "b8_diem_mo_hinh_vong2.json"
SAI_SO = 1e-6


def main() -> int:
    b8_mo_rong.FILE_TRICH_THAT = FILE_TRICH_CU
    lgb = b7.nap_lightgbm()
    import numpy as np

    tat_ca, loai = b8_mo_rong.tap_kiem_tra()
    ten = json.loads(FILE_KQ_CU.read_text(encoding="utf-8"))["dac_trung"]
    m = lgb.Booster(model_file=str(FILE_MO_HINH_CU))
    X = np.array([[d[k] for k in ten] for d in tat_ca], dtype=float)
    diem = dict(zip((d["cap_id"] for d in tat_ca), map(float, m.predict(X))))

    da_bao = json.loads(b8_mo_rong.FILE_KQ_33.read_text(encoding="utf-8"))
    khop = True
    ndcg = {}
    for phan, dong in (("tat_ca", tat_ca), ("bo_cv_loi", [d for d in tat_ca if d["cv_id"] not in loai])):
        ndcg[phan] = b8_danh_gia.ndcg_theo_tin(dong, diem)
        cu = da_bao[phan]["ndcg"]["mo_hinh"]
        ok = abs(ndcg[phan] - cu) < SAI_SO and len(dong) == da_bao[phan]["so_cap"]
        khop &= ok
        print(f"{phan:<10} {len(dong)} cặp: NDCG@20 dựng lại {ndcg[phan]:.6f}, đã báo {cu:.6f} → "
              f"{'KHỚP' if ok else 'LỆCH'}")
    if not khop:
        print("Không tái lập được số đã báo — KHÔNG ghi file. Dò nguyên nhân trước.")
        return 1
    FILE_RA.write_text(json.dumps({
        "mo_ta": "Điểm mô hình vòng 2 trên tập kiểm tra 3.3, dựng bằng từ điển và bản trích xuất cũ; "
                 "đã kiểm tái lập NDCG@20 khớp b8_ket_qua_3_3.json",
        "mo_hinh": FILE_MO_HINH_CU.name,
        "sha256_mo_hinh": hashlib.sha256(FILE_MO_HINH_CU.read_bytes()).hexdigest(),
        "tu_dien": b2_tu_dien.FILE_CSV.name, "trich_xuat": FILE_TRICH_CU.name,
        "ndcg": ndcg, "diem": diem,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    FILE_RA.chmod(0o600)
    print(f"→ {FILE_RA.relative_to(b2_tu_dien.GOC)} ({len(diem)} cặp)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
