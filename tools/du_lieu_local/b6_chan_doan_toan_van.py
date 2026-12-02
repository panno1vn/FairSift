#!/usr/bin/env python3
"""Chẩn đoán: bộ gán nhãn bước 6 đọc TOÀN VĂN CV đã che (thay vì đầu ra trích xuất) có đổi nhãn không.

Tiêu chí chốt trước khi chạy — xem ``docs/Nhat_ky_cong_viec.md`` mục 14:

(a) 200 cặp tổng hợp: tỷ lệ lệch bậc của nhãn đọc toàn văn so với trung vị nhãn cũ, so với
    mốc nhiễu = lần gán 1 cũ so với trung vị cũ. Lệch mới ≤ mốc + 10 điểm % → không đáng gán lại.
(b) 78 cặp thật: weighted kappa với nhãn Claude; mốc = lần gán 1 của qwen bản cũ. Đạt nếu
    ≥ 0,55 và tăng ≥ 0,10.

Lời dặn giữ nguyên v2, chỉ đổi chữ "danh sách kỹ năng" thành "CV" cho khớp đầu vào. Một lần
gán mỗi cặp. Không huấn luyện, không chấm mô hình.

    .venv/bin/python tools/du_lieu_local/b6_chan_doan_toan_van.py
    .venv/bin/python tools/du_lieu_local/b6_chan_doan_toan_van.py --mo-hinh qwen3:14b --chi-that

``--mo-hinh`` khác qwen3:8b ghi ra file riêng (``b6_chan_doan_toan_van.<mô hình>.jsonl``). Tiêu chí
chọn bộ gán, chốt trước (nhật ký mục 15): mô hình mới dùng thay qwen3:8b nếu kappa phần (b)
≥ 0,63 (bản 8B: 0,578 + 0,05).
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from collections import Counter
from pathlib import Path

from b2_tu_dien import FILE_VAO, MAY_OLLAMA, MO_HINH, doc_jsonl
from b3_sinh_cv import FILE_RA as FILE_CV
from b6_gan_nhan import FILE_NHAN, HE_THONG_V2, SCHEMA_V2, goi, kappa_trong_so, mo_ta_vi_tri
from b8_danh_gia import FILE_GAN, FILE_NHAN_CLAUDE, FILE_NHAN_MH, doc_cv_that
from b8_ocr import THU_MUC_RA, che

FILE_RA = THU_MUC_RA / "b6_chan_doan_toan_van.jsonl"   # cả hai phần (tổng hợp + thật) ghi chung
SO_CAP_TONG_HOP = 200
DAI_CV = 6000
KAPPA_THAY_8B = 0.63   # 0,578 của qwen3:8b đọc toàn văn + 0,05 — chốt trước khi chạy 14B
HE_THONG_TV = (HE_THONG_V2.replace("danh sách kỹ năng của ứng viên", "CV của ứng viên")
               .replace("Kỹ năng không có trong danh sách của ứng viên", "Kỹ năng không có trong CV"))


def gan(tin: dict, van_ban: str, mo_hinh: str = MO_HINH) -> int | None:
    noi_dung = f"{mo_ta_vi_tri(tin)}\n\nCV ỨNG VIÊN (đã che danh tính):\n{van_ban[:DAI_CV]}"
    for _ in range(3):
        try:
            kq, _ = goi(MAY_OLLAMA, mo_hinh, noi_dung, 600, HE_THONG_TV, SCHEMA_V2)
            return int(kq["bac"])
        except Exception:  # noqa: BLE001 — thử lại, quá 3 lần thì bỏ cặp
            continue
    return None


def ti_le_lech(x: list[int], y: list[int]) -> float:
    return sum(i != j for i, j in zip(x, y)) / len(x)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mo-hinh", default=MO_HINH)
    ap.add_argument("--chi-that", action="store_true", help="chỉ phần (b) — 78 cặp CV thật")
    ap.add_argument("--so-tong-hop", type=int, default=SO_CAP_TONG_HOP,
                    help="chỉ N cặp đầu của mẫu 200 (để đối chiếu laptop ↔ Kaggle)")
    a = ap.parse_args()
    sys.stdout.reconfigure(line_buffering=True)
    file_ra = FILE_RA if a.mo_hinh == MO_HINH else \
        FILE_RA.with_suffix(f".{a.mo_hinh.replace(':', '_')}.jsonl")
    tin = {t["tin_id"]: t for t in doc_jsonl(FILE_VAO)}
    da_co = {d["cap_id"]: d for d in doc_jsonl(file_ra)} if file_ra.exists() else {}

    # (a) tổng hợp
    cv = {c["cv_id"]: c for c in doc_jsonl(FILE_CV) if c.get("dat")}
    cu = [d for d in doc_jsonl(FILE_NHAN) if d["bac"] is not None
          and len([x for x in d["lan_gan"] if "bac" in x]) == 3]
    mau = random.Random(70).sample(cu, SO_CAP_TONG_HOP)[:a.so_tong_hop]
    # (b) thật
    that = {c["cv_id"]: c["van_ban"] for c in doc_cv_that()}
    with FILE_GAN.open(encoding="utf-8-sig") as f:
        cap_that = list(csv.DictReader(f))

    viec = ([] if a.chi_that else
            [("tong_hop", d["cap_id"], d["tin_id"], che(cv[d["cv_id"]]["van_ban"])) for d in mau]) + \
           [("that", r["cap_id"], r["tin_id"], that[r["cap_id"].split("|", 1)[1]]) for r in cap_that]
    viec = [v for v in viec if v[1] not in da_co]
    print(f"{a.mo_hinh}: gán {len(viec)} cặp (đã có {len(da_co)}), đọc toàn văn đã che, 1 lần/cặp")
    with file_ra.open("a", encoding="utf-8") as f:
        for i, (nguon, cap_id, tid, vb) in enumerate(viec, 1):
            bac = gan(tin[tid], vb, a.mo_hinh)
            f.write(json.dumps({"nguon": nguon, "cap_id": cap_id, "bac": bac}, ensure_ascii=False) + "\n")
            f.flush()
            if i % 20 == 0:
                print(f"  {i}/{len(viec)}")
    moi = {d["cap_id"]: d["bac"] for d in doc_jsonl(file_ra) if d["bac"] is not None}

    ket_qua = {"mo_hinh": a.mo_hinh}
    # (a)
    cu_map = {d["cap_id"]: d for d in mau}
    ids = [c for c in cu_map if c in moi]
    if ids:
        trung_vi = [cu_map[c]["bac"] for c in ids]
        lan1 = [next(x["bac"] for x in cu_map[c]["lan_gan"] if x.get("lan") == 1) for c in ids]
        tv = [moi[c] for c in ids]
        nhieu, lech = ti_le_lech(lan1, trung_vi), ti_le_lech(tv, trung_vi)
        print(f"\n(a) {len(ids)} cặp tổng hợp: lệch bậc so với trung vị cũ — lần gán 1 cũ (mốc nhiễu) {nhieu:.1%}, "
              f"đọc toàn văn {lech:.1%}; bậc TB cũ {sum(trung_vi)/len(ids):.2f}, mới {sum(tv)/len(ids):.2f}")
        print(f"    kappa(toàn văn, trung vị cũ) {kappa_trong_so(tv, trung_vi):.3f}; "
              f"kappa(lần 1 cũ, trung vị cũ) {kappa_trong_so(lan1, trung_vi):.3f}")
        dat_a = lech > nhieu + 0.10
        print(f"    → {'ĐỔI NHÃN ĐÁNG KỂ' if dat_a else 'KHÔNG đổi nhãn đáng kể'} (ngưỡng: lệch > mốc + 10 điểm %)")
        ket_qua["a"] = {"so_cap": len(ids), "lech_moc": nhieu, "lech_toan_van": lech, "doi_dang_ke": dat_a}

    # (b)
    cl = json.loads(FILE_NHAN_CLAUDE.read_text(encoding="utf-8"))
    mh = {d["cap_id"]: d for d in doc_jsonl(FILE_NHAN_MH)}
    ids_b = [r["cap_id"] for r in cap_that if r["cap_id"] in moi and r["cap_id"] in mh]
    k_moc = kappa_trong_so([next(x["bac"] for x in mh[c]["lan_gan"] if x.get("lan") == 1) for c in ids_b],
                           [cl[c] for c in ids_b])
    k_tv = kappa_trong_so([moi[c] for c in ids_b], [cl[c] for c in ids_b])
    k_tv_median = kappa_trong_so([mh[c]["bac"] for c in ids_b], [cl[c] for c in ids_b])
    print(f"\n(b) {len(ids_b)} cặp thật, weighted kappa với nhãn Claude: qwen3:8b đọc trích xuất lần 1 (mốc) "
          f"{k_moc:.3f} · trung vị 3 lần {k_tv_median:.3f} · {a.mo_hinh} đọc toàn văn {k_tv:.3f}")
    print(f"    bậc TB: Claude {sum(cl[c] for c in ids_b)/len(ids_b):.2f}, {a.mo_hinh} toàn văn "
          f"{sum(moi[c] for c in ids_b)/len(ids_b):.2f}; phân bố toàn văn "
          f"{sorted(Counter(moi[c] for c in ids_b).items())}")
    dat_b = k_tv >= 0.55 and k_tv - k_moc >= 0.10
    print(f"    → {'ĐẠT' if dat_b else 'KHÔNG ĐẠT'} (ngưỡng: ≥ 0,55 và tăng ≥ 0,10)")
    ket_qua["b"] = {"so_cap": len(ids_b), "kappa_moc": k_moc, "kappa_trung_vi_cu": k_tv_median,
                    "kappa_toan_van": k_tv, "dat": dat_b}
    if a.mo_hinh != MO_HINH:
        thay = k_tv >= KAPPA_THAY_8B
        print(f"    → {'DÙNG ' + a.mo_hinh if thay else 'GIỮ ' + MO_HINH} (ngưỡng thay 8B: kappa ≥ {KAPPA_THAY_8B})")
        ket_qua["b"]["thay_8b"] = thay
    file_ra.with_suffix(".ket_qua.json").write_text(json.dumps(ket_qua, ensure_ascii=False, indent=1),
                                                    encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
