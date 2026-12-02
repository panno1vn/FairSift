#!/usr/bin/env python3
"""Bước 3.4 của ``docs/ke-hoach-cai-tien-mo-hinh.md`` — đường học: thêm dữ liệu có còn giúp không.

Không dùng tập kiểm tra K (đã chấm một lần ở 3.3). Đo trên:

- **tổng hợp**: NDCG@20 kiểm định chéo 5 phần theo tin, như ``b7_huan_luyen.py``;
- **thật H**: cặp CV thật nhóm H của tin ở phần thử; cặp H có CV nằm trong phần thử thì bị bỏ
  khỏi huấn luyện (CV mới **và** tin mới). Đo NDCG@20 và tỷ lệ cặp xếp đúng thứ tự.

Hai đường: (a) lấy ``p``% CV tổng hợp (theo CV, không theo cặp), giữ đủ H; (b) giữ đủ tổng hợp,
lấy ``p``% CV nhóm H. Mỗi điểm trung bình trên ``SO_HAT`` hạt giống. Khi có cặp tổng hợp lần 2
(vòng 3): thêm (c) chỉ CV lần 1 so với lần 1 + lần 2, giữ đủ H — dữ liệu lần 2 có giúp không.

    .venv/bin/python tools/du_lieu_local/b7_duong_hoc.py [--thu]

Kết quả: ``data/thu_local/b7_duong_hoc.json``.
"""

from __future__ import annotations

import itertools
import json
import random
import statistics
import sys

import b7_huan_luyen as b7
from b2_tu_dien import FILE_CSV, FILE_VAO, GOC, doc_jsonl
from b5_trich_xuat import BoTrichXuat, doc_tu_dien_csv

FILE_RA = b7.THU_MUC / "b7_duong_hoc.json"
TY_LE_TONG_HOP = [0.1, 0.25, 0.5, 0.75, 1.0]
TY_LE_THAT_H = [0.0, 0.25, 0.5, 0.75, 1.0]
SO_HAT = 5


def cap_dung(dong: list[dict], diem: list[float]) -> tuple[int, int]:
    theo_tin: dict[str, list] = {}
    for d, s in zip(dong, diem):
        theo_tin.setdefault(d["tin_id"], []).append((s, d["nhan"]))
    dung = tong = 0
    for v in theo_tin.values():
        for (sa, na), (sb, nb) in itertools.combinations(v, 2):
            if na != nb:
                tong += 1
                dung += (sa > sb) == (na > nb)
    return dung, tong


def main() -> int:
    global FILE_RA
    if "--thu" in sys.argv[1:]:
        b7.FILE_DT, b7.FILE_KQ, FILE_RA = (f.with_name(f.stem + ".thu" + f.suffix)
                                           for f in (b7.FILE_DT, b7.FILE_KQ, FILE_RA))
    lgb = b7.nap_lightgbm()
    import numpy as np
    from b8_danh_gia import FILE_TRICH_THAT, doc_cv_that

    sys.stdout.reconfigure(line_buffering=True)
    tong_hop = list(doc_jsonl(b7.FILE_DT))
    ten_dt = json.loads(b7.FILE_KQ.read_text(encoding="utf-8"))["dac_trung"]
    bo = BoTrichXuat(doc_tu_dien_csv(FILE_CSV))
    seed = b7.hang_seed()
    yc = {t["tin_id"]: b7.yeu_cau_tin(t, bo) for t in doc_jsonl(FILE_VAO)}
    trich = {d["cv_id"]: d for d in doc_jsonl(FILE_TRICH_THAT)}
    nn = __import__("b7_ngu_nghia").chuan_bi({c["cv_id"]: c["van_ban"] for c in doc_cv_that()
                                             if c["cv_id"] in trich})
    that = [{"cap_id": d["cap_id"], "tin_id": "that:" + d["tin_id"], "tin_goc": d["tin_id"],
             "cv_id": d["cv_id"], "nhan": d["bac"], **b7.dac_trung(trich[d["cv_id"]], yc[d["tin_id"]], seed, nn)}
            for d in b7.cap_that_h()]
    for d in tong_hop:
        d["tin_goc"] = d["tin_id"]
    cv_th = sorted({d["cv_id"] for d in tong_hop})
    cv_h = sorted({d["cv_id"] for d in that})
    print(f"Tổng hợp {len(tong_hop)} cặp / {len(cv_th)} CV; thật H {len(that)} cặp / {len(cv_h)} CV")

    ds_tin = sorted({d["tin_goc"] for d in tong_hop})
    random.Random(70).shuffle(ds_tin)
    phan_cua = {t: i % b7.SO_PHAN for i, t in enumerate(ds_tin)}

    def mang(ds):
        ds = sorted(ds, key=lambda d: d["tin_id"])
        X = np.array([[d[k] for k in ten_dt] for d in ds], dtype=float)
        nhom = [sum(1 for _ in g) for _, g in itertools.groupby(ds, key=lambda d: d["tin_id"])]
        return ds, X, np.array([d["nhan"] for d in ds]), nhom

    def do(th_dung: set, h_dung: set) -> dict:
        kq = {"tong_hop": [], "that_ndcg": [], "dung": 0, "tong": 0}
        for p in range(b7.SO_PHAN):
            thu_th = [d for d in tong_hop if phan_cua[d["tin_goc"]] == p]
            thu_h = [d for d in that if phan_cua[d["tin_goc"]] == p]
            cv_thu = {d["cv_id"] for d in thu_h}
            huan = ([d for d in tong_hop if phan_cua[d["tin_goc"]] != p and d["cv_id"] in th_dung]
                    + [d for d in that if phan_cua[d["tin_goc"]] != p and d["cv_id"] in h_dung
                       and d["cv_id"] not in cv_thu])
            _, X, y, g = mang(huan)
            m = lgb.train(b7.THAM_SO, lgb.Dataset(X, y, group=g, feature_name=ten_dt),
                          num_boost_round=b7.SO_VONG)
            ds, Xt, _, _ = mang(thu_th)
            kq["tong_hop"].append(b7.ndcg_nhom(ds, list(m.predict(Xt))))
            ds, Xh, _, _ = mang(thu_h)
            dh = list(m.predict(Xh))
            kq["that_ndcg"].append(b7.ndcg_nhom(ds, dh))
            a, b = cap_dung(ds, dh)
            kq["dung"] += a
            kq["tong"] += b
        return {"tong_hop": statistics.mean(kq["tong_hop"]), "that_ndcg": statistics.mean(kq["that_ndcg"]),
                "that_cap_dung": kq["dung"] / kq["tong"]}

    def duong(ten: str, ds_ty_le: list[float], chon) -> list[dict]:
        print(f"\n{ten}")
        print(f"  {'tỷ lệ':>6} {'cặp huấn luyện':>15} {'tổng hợp':>9} {'thật H':>8} {'cặp đúng H':>11}")
        ra = []
        for tl in ds_ty_le:
            lan = []
            for hat in range(SO_HAT if tl not in (0.0, 1.0) else 1):
                th_dung, h_dung = chon(tl, random.Random(hat))
                lan.append(do(th_dung, h_dung) | {"so_cap": sum(d["cv_id"] in th_dung for d in tong_hop)
                                                  + sum(d["cv_id"] in h_dung for d in that)})
            tb = {k: statistics.mean(x[k] for x in lan) for k in lan[0]}
            tb["ty_le"] = tl
            ra.append(tb)
            print(f"  {tl:>6.0%} {tb['so_cap']:>15.0f} {tb['tong_hop']:>9.3f} {tb['that_ndcg']:>8.3f} "
                  f"{tb['that_cap_dung']:>11.1%}")
        return ra

    a = duong("(a) Thay đổi phần CV tổng hợp, giữ đủ CV thật H", TY_LE_TONG_HOP,
              lambda tl, rd: (set(rd.sample(cv_th, round(tl * len(cv_th)))), set(cv_h)))
    b = duong("(b) Giữ đủ tổng hợp, thay đổi phần CV thật H", TY_LE_THAT_H,
              lambda tl, rd: (set(cv_th), set(rd.sample(cv_h, round(tl * len(cv_h))))))
    cv_lan1 = {d["cv_id"] for d in tong_hop if d.get("lan_sinh", 1) == 1}
    c = []
    if len(cv_lan1) < len(cv_th):
        print("\n(c) Chỉ CV tổng hợp lần 1 so với lần 1 + lần 2, giữ đủ CV thật H")
        for ten, dung in (("lan_1", cv_lan1), ("lan_1_2", set(cv_th))):
            r = do(dung, set(cv_h)) | {"du_lieu": ten, "so_cap": sum(d["cv_id"] in dung for d in tong_hop) + len(that)}
            c.append(r)
            print(f"  {ten:<8} {r['so_cap']:>6} cặp: tổng hợp {r['tong_hop']:.3f}, thật H {r['that_ndcg']:.3f}, "
                  f"cặp đúng H {r['that_cap_dung']:.1%}")
    FILE_RA.write_text(json.dumps({"tong_hop": a, "that_h": b, "lan_sinh": c, "so_hat": SO_HAT},
                                  ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n→ {FILE_RA.relative_to(GOC)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
