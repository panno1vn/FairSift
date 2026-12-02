#!/usr/bin/env python3
"""Bước 7 — huấn luyện mô hình xếp hạng LightGBM ``lambdarank`` trên nhãn bước 6.

Xem ``docs/ke-hoach-du-lieu-local.md`` mục 4 và mục 6.12 / Bảng 9, 9a, 9b của báo cáo.

- **Đặc trưng** dựng giống Bảng 9b, từ đầu ra bước 5 (CV) và cùng bộ trích ấy chạy trên
  tin tuyển dụng (kỹ năng yêu cầu; câu có "ưu tiên / lợi thế / preferred" → kỹ năng ưu
  tiên, còn lại → bắt buộc). Không có họ tên, năm sinh, giới tính.
- **Công thức đối chứng** (``nguon_cham = 'cong_thuc'``) tính theo Bảng 9 với trọng số
  mặc định 40/30/20/10. Thiếu hai thứ hệ thống thật có: tương đồng ngữ nghĩa (chưa có
  embedding ở bộ thử) và hệ số liên quan chức danh / chuyên ngành (coi = 1).
- **Đánh giá**: kiểm định chéo 5 phần **theo tin** (một tin chỉ nằm ở một phần — giống
  nhóm theo ``vi_tri_id``), so NDCG@20 của mô hình với công thức và với xếp ngẫu nhiên.
  Nhãn là bậc ``qwen3:14b`` gán khi đọc toàn văn CV (xem ``FILE_NHAN``).
- Cuối cùng huấn luyện trên toàn bộ, lưu mô hình và mức đóng góp (gain) từng đặc trưng.

Cần ``lightgbm`` + ``numpy`` (có trong ``.venv``). LightGBM cần ``libgomp.so.1``; máy
không có thì để bản giải nén từ gói ``libgomp1`` ở ``~/.local/lib`` — script tự nạp.

- **Cặp CV thật nhóm H** (``b8_mo_rong.py``, nhãn ``qwen3:14b`` đọc toàn văn — cùng bộ gán với
  cặp tổng hợp) được thêm vào huấn luyện, bỏ CV trong ``cv_loai.csv`` (gộp nhầm / trùng người /
  cùng người với nhóm K). Mỗi tin có hai nhóm xếp hạng riêng — ``tin`` và ``that:tin`` — để mô
  hình không phải xếp CV thật so với CV tổng hợp. Chia phần kiểm định chéo vẫn theo tin gốc.
  ``--khong-that-h`` để huấn luyện như vòng 1 (chỉ tổng hợp). ``b7_dac_trung.jsonl`` chỉ chứa
  cặp tổng hợp (bước 8 lấy mẫu từ đó).
- **Cặp tổng hợp lần 2** (``b4_cap_v2.jsonl``, nhãn ``b6_kaggle.py --vong2 --ghep``; mục 4b của
  ``docs/ke-hoach-cai-tien-mo-hinh.md``) được thêm khi có file nhãn. Cùng bộ gán, cùng digest với lần 1
  nên cặp hai lần cùng tin chung một nhóm xếp hạng. Trường ``lan_sinh`` (1 / 2) chỉ để phân tích, không
  là đặc trưng. ``--khong-v2`` để huấn luyện như vòng 2; ``--nhan-v2 FILE`` (đi cùng ``--thu``) để chạy
  thử đường đi bằng nhãn giả trước khi có nhãn thật.

- **Vòng 4** (``--vong4``, mục 4c của kế hoạch): thêm cặp K cũ của vòng 2–3 (nhãn Claude, đã hết giá trị kiểm tra;
  nhóm xếp hạng riêng ``thatk:tin`` vì khác bộ gán) và cặp H4 của CV thật vòng 4 (``b8_vong4.py --gan-14b``, cùng bộ
  gán ``qwen3:14b`` nên chung nhóm ``that:tin`` với cặp H cũ). Bỏ CV trong ``cv_loai.csv`` / ``cv_loi_v4.csv``. Ghi
  ``b7_*.vong4.*`` — không đè mô hình vòng 3 (``cham-diem-v3`` đang đóng gói). Đặc trưng, tham số như vòng 3.

    .venv/bin/python tools/du_lieu_local/b7_huan_luyen.py
    .venv/bin/python tools/du_lieu_local/b7_huan_luyen.py --vong4

Kết quả: ``data/thu_local/b7_dac_trung.jsonl``, ``b7_mo_hinh.txt``, ``b7_ket_qua.json``.
"""

from __future__ import annotations

import argparse
import ast
import ctypes
import json
import os
import random
import re
import statistics
import sys
from collections import defaultdict

from b2_tu_dien import FILE_CSV, FILE_SEED, FILE_VAO, GOC, THU_MUC, doc_jsonl, khoa
from b5_trich_xuat import BoTrichXuat, doc_tu_dien_csv
from b6_gan_nhan import FILE_TRICH

FILE_DT = THU_MUC / "b7_dac_trung.jsonl"
FILE_MO_HINH = THU_MUC / "b7_mo_hinh.txt"
FILE_KQ = THU_MUC / "b7_ket_qua.json"

SO_PHAN = 5
K_NDCG = 20
TRONG_SO = {"kn": 0.4, "nam": 0.3, "hoc": 0.2, "nn": 0.1}   # Bảng 9, mặc định
THAM_SO = {"objective": "lambdarank", "metric": "ndcg", "ndcg_eval_at": [K_NDCG],
           "learning_rate": 0.05, "num_leaves": 15, "min_data_in_leaf": 10,
           "feature_fraction": 0.9, "bagging_fraction": 0.9, "bagging_freq": 1,
           "lambdarank_truncation_level": K_NDCG, "verbose": -1, "seed": 70,
           # Mặc định LightGBM lấy mọi lõi; chạy cạnh Ollama thì tranh CPU và treo.
           "num_threads": 4}
SO_VONG = 200
# Đặc trưng có tính nhưng không đưa vào mô hình:
# - ``nam_cv``: số năm thô thưởng cho người dư kinh nghiệm và tương quan với tuổi; phần
#   liên quan đến yêu cầu đã có ở ``ti_le_nam`` / ``thieu_nam``. Bỏ: NDCG@20 0,894 → 0,875.
# - ``kn_cv``: số kỹ năng thô — CV thật liệt kê dài là được điểm, và ở bộ thử nó gần như mã
#   hoá lại mức sinh CV (``b3_sinh_cv.MUC``). ``ti_le_cv_lien_quan`` giữ lại vì phạt kỹ năng
#   không liên quan. Bỏ: 0,875 → 0,873.
# - ``cos_chuc_danh`` (việc 0.2): kiểm định chéo theo tin, 5 hạt giống, từ điển 563 kỹ năng —
#   tổng hợp NDCG 0,784 → 0,787, cặp đúng 78,2% → 78,2%; CV thật H NDCG 0,911 → 0,906, cặp đúng
#   74,4% → 74,7%; CV trái ngành lọt top 2 không giảm (H 22,8% → 23,4%). Không đo được lợi — chủ đề
#   CV đã nằm trong ``cos_cv_tin``. Một hạt giống từng cho +0,012: nhiễu. Bật lại: bỏ khỏi tập này.
# ``cos_cv_tin`` từng bị bỏ khi nhãn bước 6 chỉ dựng từ danh sách kỹ năng trích được (nhiễu với
# nhãn ấy: có 0,871, bỏ 0,876). Nhãn hiện tại (``qwen3:14b`` đọc toàn văn CV đã che) dạy được nó:
# có 0,763, bỏ 0,760, và nó thành đặc trưng gain cao nhất — nên giữ.
BO_DAC_TRUNG = {"nam_cv", "kn_cv", "cos_chuc_danh"}
# Nhãn: ``qwen3:14b`` đọc toàn văn CV, chạy trên Kaggle (``b6_kaggle.py --ghep``). Nhãn cũ
# (``b6_nhan.jsonl``, bộ gán đọc đầu ra trích xuất) và mô hình học trên nó lưu ở ``*.nhan_cu.*``.
FILE_NHAN = THU_MUC / "b6_nhan_toan_van.jsonl"
FILE_NHAN_V2 = THU_MUC / "b6_nhan_toan_van_v2.jsonl"
FILE_TRICH_V2 = THU_MUC / "b5_trich_xuat_v2.jsonl"


_UU_TIEN = re.compile(r"ưu\s*tiên|uu\s*tien|lợi\s*thế|loi\s*the|prefer|nice\s*to\s*have|is\s*a\s*plus|bonus|điểm\s*cộng",
                      re.I)


def nap_lightgbm():
    try:
        import lightgbm
    except OSError:
        ctypes.CDLL(os.path.expanduser("~/.local/lib/libgomp.so.1"), mode=ctypes.RTLD_GLOBAL)
        import lightgbm
    return lightgbm


def hang_seed() -> dict:
    gia_tri = {}
    for nut in ast.parse(FILE_SEED.read_text(encoding="utf-8")).body:
        if isinstance(nut, ast.Assign) and getattr(nut.targets[0], "id", None) in (
                "BAC_HOC_VAN", "QUY_DOI_NGOAI_NGU"):
            gia_tri[nut.targets[0].id] = ast.literal_eval(nut.value)
    return gia_tri


# ----------------------------------------------------------- đặc trưng ----

def yeu_cau_tin(tin: dict, bo: BoTrichXuat) -> dict:
    bb, ut = set(), set()
    for phan in (tin.get("mo_ta") or "", tin.get("yeu_cau") or ""):
        for cau in re.split(r"(?<=[.;!?])\s+|\n|(?=\s[-•]\s)", phan):
            kn, _ = bo.ky_nang(cau)
            (ut if _UU_TIEN.search(cau) else bb).update(kn)
    kn_td, _ = bo.ky_nang(tin["tieu_de"])
    bb |= set(kn_td)
    ut -= bb
    return {"tin_id": tin["tin_id"], "bb": bb, "ut": ut, "nam": (tin.get("kinh_nghiem_thang") or 0) / 12,
            "bac": bo.bac_hoc(tin.get("bang_cap") or "")}


def diem_nn(ngoai_ngu: list[dict], quy_doi: list) -> float:
    tot = 0.0
    for x in ngoai_ngu:
        for _, cc, lo, hi, _, diem in quy_doi:
            if x["chung_chi"] == cc and (lo is None or lo <= x.get("diem", -1) <= hi):
                tot = max(tot, diem)
    return tot


def dac_trung(tx: dict, yc: dict, seed: dict, ngu_nghia=None) -> dict:
    """``ngu_nghia``: ``b7_ngu_nghia.NguNghia`` hoặc ``None`` (bỏ nhóm đặc trưng ngữ nghĩa)."""
    bac_diem = {m: d for m, _, _, d in seed["BAC_HOC_VAN"]}
    cv_kn = set(tx["ky_nang"])
    # Khớp tên chuẩn = 1,0; khớp qua từ đồng nghĩa = 0,9; khớp ngữ nghĩa (cosine ≥ ngưỡng) =
    # chính cosine, chặn 0,9 (Bảng 9).
    muc = {t: (1.0 if khoa(tx["vi_tri_ky_nang"].get(t, t)) == khoa(t) else 0.9) for t in cv_kn}
    bb, ut = yc["bb"], yc["ut"]
    khop_bb, khop_ut = cv_kn & bb, cv_kn & ut
    nn_kn = {t: ngu_nghia.khop_kn(t, cv_kn) for t in (bb | ut) - cv_kn} if ngu_nghia else {}
    nn_kn = {t: v for t, v in nn_kn.items() if v > 0}
    diem_bb = (sum(muc[t] for t in khop_bb) + sum(v for t, v in nn_kn.items() if t in bb)) / len(bb) if bb else 1.0
    diem_ut = (sum(muc[t] for t in khop_ut) + sum(v for t, v in nn_kn.items() if t in ut)) / len(ut) if ut else 1.0
    nam = tx["so_nam_kinh_nghiem"]
    nam0 = nam if nam is not None else 0.0
    ti_le_nam = min(nam0 / yc["nam"], 1.0) if yc["nam"] else 1.0
    bac_cv = bac_diem.get(tx["bac_hoc"] or "", 0)
    bac_yc = bac_diem.get(yc["bac"] or "", 0)
    nn = diem_nn(tx["ngoai_ngu"], seed["QUY_DOI_NGOAI_NGU"])
    tp_kn = 0.7 * diem_bb + 0.3 * diem_ut
    cong_thuc = 100 * (TRONG_SO["kn"] * tp_kn + TRONG_SO["nam"] * ti_le_nam
                       + TRONG_SO["hoc"] * bac_cv / 100 + TRONG_SO["nn"] * nn / 100)
    return {
        "kn_yc_bb": len(bb), "kn_yc_ut": len(ut), "kn_cv": len(cv_kn),
        "kn_khop_bb": len(khop_bb), "kn_khop_ut": len(khop_ut),
        "kn_thieu_bb": len(bb - cv_kn),
        "ti_le_khop_bb": diem_bb if bb else -1, "ti_le_khop_ut": diem_ut if ut else -1,
        "ti_le_cv_lien_quan": len(khop_bb | khop_ut) / len(cv_kn) if cv_kn else 0.0,
        "kn_khop_dong_nghia": sum(1 for t in khop_bb | khop_ut if muc[t] < 1),
        "nam_cv": nam0, "nam_khong_ro": int(nam is None), "nam_yc": yc["nam"],
        "ti_le_nam": ti_le_nam, "thieu_nam": max(yc["nam"] - nam0, 0.0),
        "bac_cv": bac_cv, "bac_yc": bac_yc, "dat_bac": int(bac_cv >= bac_yc),
        "diem_nn": nn, "co_chung_chi": int(bool(tx["ngoai_ngu"])),
        "diem_cong_thuc": round(cong_thuc, 3),
        **({"cos_cv_tin": ngu_nghia.cos_cv_tin(tx["cv_id"], yc["tin_id"]),
            "cos_chuc_danh": ngu_nghia.cos_chuc_danh(tx["cv_id"], yc["tin_id"]),
            "kn_khop_ngu_nghia": len(nn_kn)} if ngu_nghia else {}),
    }


# ------------------------------------------------------------- đánh giá ----

def ndcg(nhan_theo_diem: list[int], k: int = K_NDCG) -> float:
    def dcg(ds):
        return sum((2 ** r - 1) / __import__("math").log2(i + 2) for i, r in enumerate(ds[:k]))
    ly_tuong = dcg(sorted(nhan_theo_diem, reverse=True))
    return dcg(nhan_theo_diem) / ly_tuong if ly_tuong else 1.0


def ndcg_nhom(dong: list[dict], diem: list[float]) -> float:
    theo_tin = defaultdict(list)
    for d, s in zip(dong, diem):
        theo_tin[d["tin_id"]].append((s, d["nhan"]))
    gt = [ndcg([n for _, n in sorted(v, key=lambda x: -x[0])]) for v in theo_tin.values()]
    return statistics.mean(gt)


def cap_that_h() -> list[dict]:
    """Cặp CV thật nhóm H đã gán ``qwen3:14b``, bỏ CV trong ``cv_loai.csv``."""
    import csv
    from b8_mo_rong import FILE_CAP, FILE_NHAN_14B, doc_cv_loai
    loai = doc_cv_loai()
    if not FILE_NHAN_14B.exists():
        return []
    with FILE_CAP.open(encoding="utf-8") as f:
        tn = {r["cap_id"]: r["trai_nganh"] == "1" for r in csv.DictReader(f)}
    return [dict(d, trai_nganh=tn[d["cap_id"]]) for d in doc_jsonl(FILE_NHAN_14B)
            if d["chia"] == "H" and d["bac"] is not None and d["cv_id"] not in loai]


def cap_k_cu() -> list[dict]:
    """Vòng 4: cặp K của vòng 2–3 (``b8_cap_dot2.csv`` chia K + 78 cặp ``b8_gan_tay.csv``), nhãn Claude."""
    import csv
    from b8_danh_gia import FILE_GAN, FILE_NHAN_CLAUDE
    from b8_mo_rong import FILE_CAP, FILE_NHAN_CLAUDE_DOT2, doc_cv_loai
    nhan = json.loads(FILE_NHAN_CLAUDE_DOT2.read_text(encoding="utf-8"))
    nhan.update(json.loads(FILE_NHAN_CLAUDE.read_text(encoding="utf-8")))
    with FILE_CAP.open(encoding="utf-8") as f:
        cap = {r["cap_id"]: (r["tin_id"], r["cv_id"], r["trai_nganh"] == "1") for r in csv.DictReader(f)
               if r["chia"] == "K"}
    with FILE_GAN.open(encoding="utf-8-sig") as f:
        cap.update({r["cap_id"]: (r["tin_id"], r["cap_id"].split("|", 1)[1],
                                  r["nhom_nghe_cv_doan"] != r["nhom_nghe_tin"]) for r in csv.DictReader(f)})
    loai = doc_cv_loai()
    return [{"cap_id": c, "tin_id": t, "cv_id": v, "trai_nganh": tn, "bac": nhan[c]}
            for c, (t, v, tn) in sorted(cap.items()) if v not in loai]


def cap_h4() -> list[dict]:
    """Vòng 4: cặp H4 (CV thật mới) gán ``qwen3:14b``, bỏ CV trong ``cv_loi_v4.csv``."""
    import csv
    from b8_vong4 import FILE_CAP, FILE_LOI, FILE_NHAN_14B
    if not FILE_NHAN_14B.exists():
        return []
    with FILE_CAP.open(encoding="utf-8") as f:
        tn = {r["cap_id"]: r["trai_nganh"] == "1" for r in csv.DictReader(f) if r["chia"] == "H"}
    loai = set()
    if FILE_LOI.exists():
        with FILE_LOI.open(encoding="utf-8") as f:
            loai = {r["cv_id"] for r in csv.DictReader(f)}
    return [dict(d, trai_nganh=tn[d["cap_id"]]) for d in doc_jsonl(FILE_NHAN_14B)
            if d["cap_id"] in tn and d["bac"] is not None and d["cv_id"] not in loai]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--khong-ngu-nghia", action="store_true",
                    help="bỏ nhóm đặc trưng ngữ nghĩa (để so trước / sau)")
    ap.add_argument("--khong-that-h", action="store_true", help="không thêm cặp CV thật nhóm H")
    ap.add_argument("--bo", default="", help="bỏ thêm đặc trưng, cách nhau dấu phẩy (để so trước / sau)")
    ap.add_argument("--thu", action="store_true",
                    help="chạy thử: ghi b7_*.thu.* thay vì đè mô hình đang dùng")
    ap.add_argument("--khong-v2", action="store_true", help="không thêm cặp tổng hợp lần 2 (như vòng 2)")
    ap.add_argument("--nhan-v2", metavar="FILE", help="file nhãn lần 2 khác mặc định (chạy thử; cần --thu)")
    ap.add_argument("--vong4", action="store_true",
                    help="thêm cặp K cũ (nhãn Claude) + cặp H4 (nhãn 14B); ghi b7_*.vong4.*")
    a = ap.parse_args()
    if a.nhan_v2 and not a.thu:
        ap.error("--nhan-v2 chỉ dùng cùng --thu, để nhãn thử không đè mô hình đang dùng")
    global FILE_DT, FILE_MO_HINH, FILE_KQ
    if a.vong4:
        FILE_DT, FILE_MO_HINH, FILE_KQ = (f.with_name(f.stem + ".vong4" + f.suffix)
                                          for f in (FILE_DT, FILE_MO_HINH, FILE_KQ))
    if a.thu:
        FILE_DT, FILE_MO_HINH, FILE_KQ = (f.with_name(f.stem + ".thu" + f.suffix)
                                          for f in (FILE_DT, FILE_MO_HINH, FILE_KQ))
    bo_them = {x for x in a.bo.split(",") if x}
    lgb = nap_lightgbm()
    import numpy as np

    sys.stdout.reconfigure(line_buffering=True)
    bo = BoTrichXuat(doc_tu_dien_csv(FILE_CSV))
    seed = hang_seed()
    tin = {t["tin_id"]: t for t in doc_jsonl(FILE_VAO)}
    yc = {i: yeu_cau_tin(t, bo) for i, t in tin.items()}
    that_h = [] if a.khong_that_h else cap_that_h()
    k_cu, h4 = (cap_k_cu(), cap_h4()) if a.vong4 else ([], [])
    van_ban_that = {}
    if that_h or k_cu:
        from b8_danh_gia import FILE_TRICH_THAT, doc_cv_that
        trich_that = {d["cv_id"]: d for d in doc_jsonl(FILE_TRICH_THAT)}
        van_ban_that = {c["cv_id"]: c["van_ban"] for c in doc_cv_that() if c["cv_id"] in trich_that}
    if a.vong4:
        import b8_vong4
        trich_that.update((d["cv_id"], d) for d in doc_jsonl(b8_vong4.FILE_TRICH))
        van_ban_that.update((c["cv_id"], c["van_ban"]) for c in b8_vong4.doc_cv_v4())
    nn = None if a.khong_ngu_nghia else __import__("b7_ngu_nghia").chuan_bi(van_ban_that or None)
    trich = {d["cv_id"]: d for d in doc_jsonl(FILE_TRICH)}
    nhan = [dict(d, lan_sinh=1) for d in doc_jsonl(FILE_NHAN) if d["bac"] is not None and d["cv_id"] in trich]
    file_v2 = __import__("pathlib").Path(a.nhan_v2) if a.nhan_v2 else FILE_NHAN_V2
    if not a.khong_v2 and file_v2.exists():
        trich.update((d["cv_id"], d) for d in doc_jsonl(FILE_TRICH_V2))
        nhan += [dict(d, lan_sinh=2) for d in doc_jsonl(file_v2) if d["bac"] is not None and d["cv_id"] in trich]
    elif not a.khong_v2:
        print(f"Chưa có {file_v2.name} — chỉ dùng cặp tổng hợp lần 1.")
    if not nhan:
        print("Chưa có nhãn bước 6.")
        return 1

    dong = []
    for d in nhan:
        dong.append({"cap_id": d["cap_id"], "tin_id": d["tin_id"], "cv_id": d["cv_id"],
                     "trai_nganh": d["trai_nganh"], "nhan": d["bac"], "lan_sinh": d["lan_sinh"],
                     **dac_trung(trich[d["cv_id"]], yc[d["tin_id"]], seed, nn)})
    with FILE_DT.open("w", encoding="utf-8") as f:
        for r in dong:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    ten_dt = [k for k in dong[0]
              if k not in ("cap_id", "tin_id", "cv_id", "trai_nganh", "nhan", "tin_goc", "lan_sinh")
              and k not in BO_DAC_TRUNG | bo_them]
    so_lan = {n: sum(d["lan_sinh"] == n for d in dong) for n in (1, 2)}
    print(f"{len(dong)} cặp tổng hợp (lần 1: {so_lan[1]}, lần 2: {so_lan[2]}), "
          f"{len({d['tin_id'] for d in dong})} tin, {len(ten_dt)} đặc trưng → {FILE_DT.relative_to(GOC)}")
    for d in dong:
        d["tin_goc"] = d["tin_id"]
    for d in that_h:
        dong.append({"cap_id": d["cap_id"], "tin_id": "that:" + d["tin_id"], "tin_goc": d["tin_id"],
                     "cv_id": d["cv_id"], "trai_nganh": d["trai_nganh"], "nhan": d["bac"],
                     **dac_trung(trich_that[d["cv_id"]], yc[d["tin_id"]], seed, nn)})
    if that_h:
        print(f"+ {len(that_h)} cặp CV thật nhóm H ({len({d['cv_id'] for d in that_h})} CV, "
              f"{len({d['tin_id'] for d in that_h})} tin), nhóm xếp hạng riêng")
    for ten, ds, tien_to in (("cặp K cũ, nhãn Claude", k_cu, "thatk:"), ("cặp H4 vòng 4, nhãn 14B", h4, "that:")):
        for d in ds:
            dong.append({"cap_id": d["cap_id"], "tin_id": tien_to + d["tin_id"], "tin_goc": d["tin_id"],
                         "cv_id": d["cv_id"], "trai_nganh": d["trai_nganh"], "nhan": d["bac"],
                         **dac_trung(trich_that[d["cv_id"]], yc[d["tin_id"]], seed, nn)})
        if a.vong4:
            print(f"+ {len(ds)} {ten} ({len({d['cv_id'] for d in ds})} CV, {len({d['tin_id'] for d in ds})} tin), "
                  f"nhóm xếp hạng {tien_to}tin")
    print("  kỹ năng yêu cầu trích được mỗi tin: bắt buộc tb "
          f"{statistics.mean(len(v['bb']) for v in yc.values()):.1f}, ưu tiên tb "
          f"{statistics.mean(len(v['ut']) for v in yc.values()):.1f}; tin không có kỹ năng bắt buộc: "
          f"{sum(not v['bb'] for v in yc.values())}")

    # Kiểm định chéo theo tin.
    ds_tin = sorted({d["tin_goc"] for d in dong})
    random.Random(70).shuffle(ds_tin)
    phan_cua = {t: i % SO_PHAN for i, t in enumerate(ds_tin)}
    kq = {"mo_hinh": [], "cong_thuc": [], "ngau_nhien": []}
    kq_that = {"mo_hinh": [], "cong_thuc": []}   # NDCG trên riêng nhóm CV thật H của phần thử

    def mang(ds):
        ds = sorted(ds, key=lambda d: d["tin_id"])   # LightGBM cần các dòng cùng nhóm liền nhau
        X = np.array([[d[k] for k in ten_dt] for d in ds], dtype=float)
        y = np.array([d["nhan"] for d in ds])
        nhom = [sum(1 for _ in g) for _, g in __import__("itertools").groupby(ds, key=lambda d: d["tin_id"])]
        return ds, X, y, nhom

    for p in range(SO_PHAN):
        huan = [d for d in dong if phan_cua[d["tin_goc"]] != p]
        # Điểm chính đo trên cặp tổng hợp như vòng 1, để so được với số cũ.
        thu = [d for d in dong if phan_cua[d["tin_goc"]] == p and d["tin_id"] == d["tin_goc"]]
        _, X, y, g = mang(huan)
        thu, Xt, _, _ = mang(thu)
        m = lgb.train(THAM_SO, lgb.Dataset(X, y, group=g, feature_name=ten_dt), num_boost_round=SO_VONG)
        kq["mo_hinh"].append(ndcg_nhom(thu, list(m.predict(Xt))))
        kq["cong_thuc"].append(ndcg_nhom(thu, [d["diem_cong_thuc"] for d in thu]))
        rd = random.Random(p)
        kq["ngau_nhien"].append(ndcg_nhom(thu, [rd.random() for _ in thu]))
        thu_that = [d for d in dong if phan_cua[d["tin_goc"]] == p and d["tin_id"] != d["tin_goc"]]
        if thu_that:
            thu_that, Xh, _, _ = mang(thu_that)
            kq_that["mo_hinh"].append(ndcg_nhom(thu_that, list(m.predict(Xh))))
            kq_that["cong_thuc"].append(ndcg_nhom(thu_that, [d["diem_cong_thuc"] for d in thu_that]))
    print(f"\nNDCG@{K_NDCG}, kiểm định chéo {SO_PHAN} phần theo tin (trung bình ± độ lệch chuẩn):")
    for k, v in kq.items():
        print(f"  {k:<11} {statistics.mean(v):.4f} ± {statistics.stdev(v):.4f}   "
              + " ".join(f"{x:.3f}" for x in v))
    hon = statistics.mean(kq["mo_hinh"]) - statistics.mean(kq["cong_thuc"])
    print(f"  mô hình − công thức: {hon:+.4f} ({sum(a > b for a, b in zip(kq['mo_hinh'], kq['cong_thuc']))}"
          f"/{SO_PHAN} phần mô hình hơn)")
    if kq_that["mo_hinh"]:
        print("  riêng cặp CV thật H ở phần thử: mô hình "
              f"{statistics.mean(kq_that['mo_hinh']):.4f}, công thức {statistics.mean(kq_that['cong_thuc']):.4f}")

    # Mô hình cuối trên toàn bộ dữ liệu.
    _, X, y, g = mang(dong)
    m = lgb.train(THAM_SO, lgb.Dataset(X, y, group=g, feature_name=ten_dt), num_boost_round=SO_VONG)
    m.save_model(str(FILE_MO_HINH))
    gain = dict(zip(ten_dt, m.feature_importance("gain")))
    tong = sum(gain.values()) or 1
    print(f"\nMô hình cuối → {FILE_MO_HINH.relative_to(GOC)}. Đóng góp (gain) của đặc trưng:")
    for k, v in sorted(gain.items(), key=lambda x: -x[1])[:12]:
        print(f"  {k:<20} {v / tong:6.1%}")
    FILE_KQ.write_text(json.dumps({
        "so_cap": len(dong), "so_cap_lan_sinh": so_lan, "so_cap_that_h": len(that_h), "so_tin": len(ds_tin),
        "so_cap_k_cu": len(k_cu), "so_cap_h4": len(h4),
        "dac_trung": ten_dt,
        "ndcg_cheo": kq, "ndcg_cheo_that_h": kq_that, "tham_so": THAM_SO, "so_vong": SO_VONG,
        "gain": {k: round(v / tong, 4) for k, v in gain.items()},
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
