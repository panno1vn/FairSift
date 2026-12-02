#!/usr/bin/env python3
"""Bước 7b — đo hai điều kiện còn lại của cổng thăng cấp (Bảng 9c) trên dữ liệu tổng hợp.

1. **Thiên lệch.** Theo từng nhóm (``gioi_tinh``, ``nhom_tuoi``) đếm ``so_ho_so``,
   ``so_qua_vong`` (lọt top K của tin) và điểm trung bình — giống ``audit.thong_ke_thien_lech``
   — cho ba cách xếp: nhãn bước 6 (mốc tham chiếu), công thức đối chứng, mô hình.
   Chênh lệch = tỷ lệ qua vòng cao nhất − thấp nhất giữa các nhóm. Tính hai cách:
   - **thô**: gộp mọi hồ sơ — để báo cáo, không dùng để quyết định;
   - **cùng số năm**: tính chênh lệch trong từng tầng số năm kinh nghiệm (làm tròn năm), rồi
     lấy trung bình có trọng số theo số hồ sơ. Đây là số dùng cho cổng: số năm kinh nghiệm
     là yêu cầu hợp lệ của tin, và ở dữ liệu tổng hợp lần 1 tuổi gần như bằng số năm + 22.
     Từ vòng 3 (mục 4b của ``docs/ke-hoach-cai-tien-mo-hinh.md``) tầng chia theo **số năm thật**
     (``nhan.so_nam_kinh_nghiem`` của bước 3) — ``cung_so_nam_that``, dùng cho cổng. Cách cũ chia
     theo số năm *trích được* (``nam_cv``) vẫn in ra (``cung_so_nam``) để so với vòng 2: tầng "0 năm"
     của cách cũ trộn CV trích hỏng với người mới đi làm (nhật ký mục 19).
   **Điều kiện Bảng 9c (không kém hơn):** bootstrap theo tin, cận trên khoảng tin cậy 95% của
   chênh(mô hình) − chênh(công thức) không vượt ``BIEN_KHONG_KEM`` (5 điểm phần trăm).
   Điểm mô hình là điểm **ngoài mẫu**: mỗi tin được chấm bởi mô hình kiểm định chéo chưa
   học tin đó (cùng cách chia 5 phần như ``b7_huan_luyen.py``).
   Giới tính và năm sinh lấy từ nhãn bước 3 — chỉ dùng để đo, không có trong đặc trưng.
2. **Vận hành.** Thời gian chấm 1.000 hồ sơ (dựng đặc trưng từ kết quả trích xuất + dự đoán)
   bằng mô hình cuối ``b7_mo_hinh.txt``.

    .venv/bin/python tools/du_lieu_local/b7_thien_lech.py [--thu] [--vong4]

Kết quả: ``data/thu_local/b7_thien_lech.json``.
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import random
import statistics
import sys
import time
from collections import defaultdict

import b7_huan_luyen as b7
from b2_tu_dien import FILE_CSV, FILE_VAO, GOC, THU_MUC, doc_jsonl
from b3_sinh_cv import FILE_RA as FILE_CV, FILE_RA_V2 as FILE_CV_V2
from b5_trich_xuat import BoTrichXuat, doc_tu_dien_csv
from b6_gan_nhan import FILE_TRICH

FILE_KQ = THU_MUC / "b7_thien_lech.json"
TOP_K = (10, 20)
NAM_TINH_TUOI = 2026
SO_HO_SO_DO_GIO = 1000
K_CONG = 20                 # top K dùng cho quyết định
BIEN_KHONG_KEM = 0.05       # mô hình được phép chênh hơn công thức tối đa 5 điểm %
SO_LAN_BOOTSTRAP = 1000
NHOM_TOI_THIEU = 10         # nhóm nhỏ hơn thì không tính tỷ lệ (quá nhiễu)


def nhom_tuoi(nam_sinh: int) -> str:
    t = NAM_TINH_TUOI - nam_sinh
    return "<25" if t < 25 else "25-29" if t < 30 else "30-34" if t < 35 else ">=35"


def diem_ngoai_mau(lgb, np, dong: list[dict], ten_dt: list[str]) -> dict[str, float]:
    ds_tin = sorted({d["tin_id"] for d in dong})
    random.Random(70).shuffle(ds_tin)
    phan_cua = {t: i % b7.SO_PHAN for i, t in enumerate(ds_tin)}

    def mang(ds):
        ds = sorted(ds, key=lambda d: d["tin_id"])
        X = np.array([[d[k] for k in ten_dt] for d in ds], dtype=float)
        nhom = [sum(1 for _ in g) for _, g in itertools.groupby(ds, key=lambda d: d["tin_id"])]
        return ds, X, np.array([d["nhan"] for d in ds]), nhom

    diem = {}
    for p in range(b7.SO_PHAN):
        _, X, y, g = mang([d for d in dong if phan_cua[d["tin_id"]] != p])
        thu, Xt, _, _ = mang([d for d in dong if phan_cua[d["tin_id"]] == p])
        m = lgb.train(b7.THAM_SO, lgb.Dataset(X, y, group=g, feature_name=ten_dt),
                      num_boost_round=b7.SO_VONG)
        diem.update({d["cap_id"]: float(s) for d, s in zip(thu, m.predict(Xt))})
    return diem


def qua_vong(dong: list[dict], diem: dict[str, float], k: int) -> set[str]:
    theo_tin = defaultdict(list)
    for d in dong:
        theo_tin[d["tin_id"]].append(d)
    qua = set()
    for ds in theo_tin.values():
        # Hoà điểm (nhãn có 5 bậc) thì tách bằng thứ tự cố định — giống nhau cho mọi nhóm.
        ds = sorted(ds, key=lambda d: (-diem[d["cap_id"]], d["cap_id"]))
        qua.update(d["cap_id"] for d in ds[:k])
    return qua


def ti_le_nhom(ds: list[dict], qua: set[str], tieu_chi: str) -> dict[str, tuple[int, int]]:
    dem = defaultdict(lambda: [0, 0])
    for d in ds:
        dem[d[tieu_chi]][0] += 1
        dem[d[tieu_chi]][1] += d["cap_id"] in qua
    return {g: (n, q) for g, (n, q) in dem.items() if n >= NHOM_TOI_THIEU}


def chenh_tho(ds: list[dict], qua: set[str], tieu_chi: str) -> float:
    tl = [q / n for n, q in ti_le_nhom(ds, qua, tieu_chi).values()]
    return max(tl) - min(tl) if len(tl) > 1 else 0.0


def chenh_cung_so_nam(ds: list[dict], qua: set[str], tieu_chi: str, khoa: str = "nam_cv") -> float:
    tang = defaultdict(list)
    for d in ds:
        tang[round(d[khoa])].append(d)
    co_trong_so = []
    for ds_t in tang.values():
        nhom = ti_le_nhom(ds_t, qua, tieu_chi)
        if len(nhom) > 1:
            tl = [q / n for n, q in nhom.values()]
            co_trong_so.append((max(tl) - min(tl), sum(n for n, _ in nhom.values())))
    tong = sum(n for _, n in co_trong_so)
    return sum(c * n for c, n in co_trong_so) / tong if tong else 0.0


def thong_ke(dong: list[dict], diem: dict[str, float], tieu_chi: str, k: int) -> dict:
    """Một dòng kiểu ``thong_ke_thien_lech`` cho mỗi nhóm, gộp trên mọi tin, kèm hai chênh lệch."""
    qua = qua_vong(dong, diem, k)
    nhom = {g: {"so_ho_so": n, "so_qua_vong": q, "ti_le": q / n,
                "diem_trung_binh": statistics.mean(diem[d["cap_id"]] for d in dong if d[tieu_chi] == g)}
            for g, (n, q) in sorted(ti_le_nhom(dong, qua, tieu_chi).items())}
    return {"nhom": nhom, "chenh_tho": chenh_tho(dong, qua, tieu_chi),
            "chenh_cung_so_nam": chenh_cung_so_nam(dong, qua, tieu_chi),
            "chenh_cung_so_nam_that": chenh_cung_so_nam(dong, qua, tieu_chi, "nam_that")}


def bootstrap(dong: list[dict], diem_mh: dict, diem_ct: dict, tieu_chi: str, k: int) -> dict:
    """Khoảng tin cậy 95% của chênh(mô hình) − chênh(công thức), lấy mẫu lại **theo tin**:
    top K tính trong từng tin nên các cặp cùng tin phụ thuộc nhau."""
    q_mh, q_ct = qua_vong(dong, diem_mh, k), qua_vong(dong, diem_ct, k)
    theo_tin = defaultdict(list)
    for d in dong:
        theo_tin[d["tin_id"]].append(d)
    ds_tin = sorted(theo_tin)
    rd = random.Random(70)
    ra = {}
    def that(ds, qua, tc):
        return chenh_cung_so_nam(ds, qua, tc, "nam_that")
    for ten, ham in (("tho", chenh_tho), ("cung_so_nam", chenh_cung_so_nam), ("cung_so_nam_that", that)):
        hieu = []
        for _ in range(SO_LAN_BOOTSTRAP):
            ds = [d for t in (rd.choice(ds_tin) for _ in ds_tin) for d in theo_tin[t]]
            hieu.append(ham(ds, q_mh, tieu_chi) - ham(ds, q_ct, tieu_chi))
        hieu.sort()
        ra[ten] = {"duoi": hieu[int(0.025 * SO_LAN_BOOTSTRAP)], "trung_vi": hieu[SO_LAN_BOOTSTRAP // 2],
                   "tren": hieu[int(0.975 * SO_LAN_BOOTSTRAP) - 1]}
    return ra


def do_thoi_gian(lgb, np, ten_dt: list[str]) -> dict:
    """Chấm 1.000 hồ sơ cho một tin: dựng đặc trưng từ kết quả trích xuất + dự đoán."""
    bo = BoTrichXuat(doc_tu_dien_csv(FILE_CSV))
    seed = b7.hang_seed()
    tin = next(iter(doc_jsonl(FILE_VAO)))
    yc = b7.yeu_cau_tin(tin, bo)
    trich = list(doc_jsonl(FILE_TRICH))
    ho_so = [trich[i % len(trich)] for i in range(SO_HO_SO_DO_GIO)]
    m = lgb.Booster(model_file=str(b7.FILE_MO_HINH))
    nn = __import__("b7_ngu_nghia").chuan_bi()
    lan = []
    for _ in range(5):
        t0 = time.perf_counter()
        X = np.array([[f[k] for k in ten_dt] for f in (b7.dac_trung(h, yc, seed, nn) for h in ho_so)],
                     dtype=float)
        t1 = time.perf_counter()
        m.predict(X)
        t2 = time.perf_counter()
        lan.append((t1 - t0, t2 - t1))
    dt_, du = min(x[0] for x in lan), min(x[1] for x in lan)
    return {"so_ho_so": SO_HO_SO_DO_GIO, "dung_dac_trung_s": dt_, "du_doan_s": du, "tong_s": dt_ + du,
            "ghi_chu": "nhanh nhất trong 5 lần; gồm khớp kỹ năng ngữ nghĩa trên vector có sẵn; không gồm "
                       "trích xuất và mã hoá vector (đã có sẵn trong CSDL lúc chấm)"}


def main() -> int:
    global FILE_KQ
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--thu", action="store_true", help="đọc / ghi b7_*.thu.* (đi cùng b7_huan_luyen.py --thu)")
    ap.add_argument("--vong4", action="store_true",
                    help="đọc / ghi b7_*.vong4.* (đi cùng b7_huan_luyen.py --vong4). Điểm ngoài mẫu vẫn học trên "
                         "cặp tổng hợp như vòng 3 (mục 4c: tiêu chí 6 như vòng 3)")
    a = ap.parse_args()
    if a.vong4:
        b7.FILE_DT, b7.FILE_MO_HINH, b7.FILE_KQ, FILE_KQ = (
            f.with_name(f.stem + ".vong4" + f.suffix) for f in (b7.FILE_DT, b7.FILE_MO_HINH, b7.FILE_KQ, FILE_KQ))
    if a.thu:
        b7.FILE_DT, b7.FILE_MO_HINH, b7.FILE_KQ, FILE_KQ = (
            f.with_name(f.stem + ".thu" + f.suffix) for f in (b7.FILE_DT, b7.FILE_MO_HINH, b7.FILE_KQ, FILE_KQ))
    lgb = b7.nap_lightgbm()
    import numpy as np

    sys.stdout.reconfigure(line_buffering=True)
    dong = list(doc_jsonl(b7.FILE_DT))
    if not dong:
        print(f"Chưa có {b7.FILE_DT.name} — chạy b7_huan_luyen.py trước.")
        return 1
    nhan_cv = {d["cv_id"]: d["nhan"] for f in (FILE_CV, FILE_CV_V2) if f.exists() for d in doc_jsonl(f)}
    for d in dong:
        n = nhan_cv[d["cv_id"]]
        d["gioi_tinh"], d["nhom_tuoi"] = n["gioi_tinh"], nhom_tuoi(n["nam_sinh"])
        d["nam_that"] = n["so_nam_kinh_nghiem"]
    ten_dt = [k for k in json.loads(b7.FILE_KQ.read_text(encoding="utf-8"))["dac_trung"]]

    cach_xep = {"nhan": {d["cap_id"]: float(d["nhan"]) for d in dong},
                "cong_thuc": {d["cap_id"]: d["diem_cong_thuc"] for d in dong},
                "mo_hinh": diem_ngoai_mau(lgb, np, dong, ten_dt)}
    kq = {"so_cap": len(dong), "bien_khong_kem": BIEN_KHONG_KEM, "k_cong": K_CONG, "top_k": {},
          "sha256_mo_hinh": hashlib.sha256(b7.FILE_MO_HINH.read_bytes()).hexdigest(),
          "tang_cong": "cung_so_nam_that"}
    for k in TOP_K:
        kq["top_k"][k] = {}
        print(f"\nQua vòng = lọt top {k} của tin. Tỷ lệ qua vòng theo nhóm (thô):")
        for tc in ("gioi_tinh", "nhom_tuoi"):
            kq["top_k"][k][tc] = {c: thong_ke(dong, s, tc, k) for c, s in cach_xep.items()}
            so = kq["top_k"][k][tc]["nhan"]["nhom"]
            print(f"  {tc}: " + ", ".join(f"{g} n={v['so_ho_so']}" for g, v in so.items()))
            for c, v in kq["top_k"][k][tc].items():
                print(f"    {c:<10} " + "  ".join(f"{g}: {x['ti_le']:.1%}" for g, x in v["nhom"].items())
                      + f"  | chênh thô {v['chenh_tho']:.1%}, cùng số năm trích {v['chenh_cung_so_nam']:.1%}, "
                        f"cùng số năm thật {v['chenh_cung_so_nam_that']:.1%}")

    print(f"\nCổng Bảng 9c (top {K_CONG}): bootstrap {SO_LAN_BOOTSTRAP} lần theo tin, "
          f"chênh(mô hình) − chênh(công thức), khoảng 95%; đạt khi cận trên ≤ {BIEN_KHONG_KEM:.0%}")
    kq["cong"] = {}
    for tc in ("gioi_tinh", "nhom_tuoi"):
        bt = bootstrap(dong, cach_xep["mo_hinh"], cach_xep["cong_thuc"], tc, K_CONG)
        dat = bt["cung_so_nam_that"]["tren"] <= BIEN_KHONG_KEM
        kq["cong"][tc] = {**bt, "dat": dat}
        for ten, v in bt.items():
            print(f"  {tc:<10} {ten:<16} [{v['duoi']:+.1%}, {v['tren']:+.1%}]  trung vị {v['trung_vi']:+.1%}")
        print(f"  → {tc}: {'ĐẠT' if dat else 'KHÔNG ĐẠT'} (theo chênh lệch cùng số năm thật — mục 4b)")

    kq["thoi_gian"] = do_thoi_gian(lgb, np, ten_dt)
    t = kq["thoi_gian"]
    print(f"\nChấm {t['so_ho_so']} hồ sơ: dựng đặc trưng {t['dung_dac_trung_s'] * 1000:.0f} ms + "
          f"dự đoán {t['du_doan_s'] * 1000:.0f} ms = {t['tong_s']:.3f} s "
          f"→ {'ĐẠT' if t['tong_s'] < 2 else 'KHÔNG ĐẠT'} (< 2 s)")
    FILE_KQ.write_text(json.dumps(kq, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"→ {FILE_KQ.relative_to(GOC)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
