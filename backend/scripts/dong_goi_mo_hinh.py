#!/usr/bin/env python3
"""Đóng gói mô hình đã huấn luyện (bộ thử ``tools/du_lieu_local``) thành gói cho worker.

    .venv/bin/python backend/scripts/dong_goi_mo_hinh.py            # vòng 3 → backend/mo_hinh/cham-diem-v3

Ghi ``mo_hinh.txt`` và ``meta.json``. Mọi con số trong meta tính lại từ chính dữ liệu đã dùng để
huấn luyện, không chép tay: ngưỡng khớp ngữ nghĩa (phân vị 99,9 của cosine giữa các tên chuẩn khác
nhau, ``b7_ngu_nghia.chon_nguong``) và 101 mốc phân vị của điểm thô trên 8.319 cặp tổng hợp.
Chạy lại hai lần ra cùng một tệp.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

GOC = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(GOC / "tools" / "du_lieu_local"))


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--vong", default="vong3")
    ap.add_argument("--ma-phien-ban", default="cham-diem-v3")
    ap.add_argument("--ten-mo-hinh", default="lightgbm-lambdarank-v3")
    a = ap.parse_args()

    import numpy as np
    from b2_tu_dien import FILE_CSV, THU_MUC
    from b5_trich_xuat import doc_tu_dien_csv
    from b7_huan_luyen import THAM_SO, nap_lightgbm
    from b7_ngu_nghia import MO_HINH_NN, PHAN_VI_NGUONG, TRAN_NGU_NGHIA, _nap_dem, chon_nguong

    tep_mh = THU_MUC / f"b7_mo_hinh.{a.vong}.txt"
    kq = json.loads((THU_MUC / f"b7_ket_qua.{a.vong}.json").read_text(encoding="utf-8"))
    dac_trung = kq["dac_trung"]
    lgb = nap_lightgbm()
    b = lgb.Booster(model_file=str(tep_mh))
    assert b.feature_name() == dac_trung, "thứ tự đặc trưng của mô hình khác b7_ket_qua"

    dong = [json.loads(x) for x in (THU_MUC / f"b7_dac_trung.{a.vong}.jsonl").open(encoding="utf-8")]
    X = np.array([[d[k] for k in dac_trung] for d in dong], dtype=float)
    tho = b.predict(X)
    phan_vi = np.percentile(tho, np.linspace(0, 100, 101))

    vec = _nap_dem()
    tu_dien = doc_tu_dien_csv(FILE_CSV)
    ten_chuan = sorted({t for _, t in tu_dien})
    tk = chon_nguong(vec, ten_chuan, [(c, t) for c, t in tu_dien if c.lower() != t.lower()])

    ra = GOC / "backend" / "mo_hinh" / a.ma_phien_ban
    ra.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(tep_mh, ra / "mo_hinh.txt")
    meta = {
        "ma_phien_ban": a.ma_phien_ban,
        "ten_mo_hinh": a.ten_mo_hinh,
        "loai_mo_hinh": "cham_diem",
        "sha256_mo_hinh": sha256(ra / "mo_hinh.txt"),
        "dac_trung": dac_trung,
        "mo_hinh_e5": MO_HINH_NN,
        "nguong_ngu_nghia": round(tk["nguong"], 6),
        "phan_vi_nguong": PHAN_VI_NGUONG,
        "tran_ngu_nghia": TRAN_NGU_NGHIA,
        "trong_so_mac_dinh_dac_trung_cong_thuc": {"kn": 0.4, "nam": 0.3, "hoc": 0.2, "nn": 0.1},
        "phan_vi_diem_tho": [round(float(x), 6) for x in phan_vi],
        "huan_luyen": {
            "so_cap": kq["so_cap"], "so_tin": kq["so_tin"], "tham_so": THAM_SO, "so_vong": kq["so_vong"],
            "ndcg_cheo_mo_hinh": round(float(np.mean(kq["ndcg_cheo"]["mo_hinh"])), 4),
            "ndcg_cheo_cong_thuc": round(float(np.mean(kq["ndcg_cheo"]["cong_thuc"])), 4),
            "sha256_tu_dien": sha256(FILE_CSV),
            "sha256_bo_trich": sha256(GOC / "tools" / "du_lieu_local" / "b5_trich_xuat.py"),
            "so_ky_nang_tu_dien": len(ten_chuan),
        },
        "cong_thang_cap": "Chưa đạt (vòng 3: 3/6 tiêu chí, báo cáo mục 6.12.8) — chỉ dùng làm cột gợi ý.",
    }
    (ra / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"→ {ra.relative_to(GOC)}: {len(dac_trung)} đặc trưng, ngưỡng ngữ nghĩa {tk['nguong']:.4f}, "
          f"sha256 {meta['sha256_mo_hinh'][:12]}…")
    return 0


if __name__ == "__main__":
    sys.exit(main())
