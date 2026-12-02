#!/usr/bin/env python3
"""Bước 8b — đánh giá mô hình xếp hạng trên CV thật (mục 6.12.6 của báo cáo).

Đầu vào: ``data/cv_that/b8_ocr.jsonl`` (văn bản **đã che danh tính**, xem ``b8_ocr.py``).
Script không in nội dung CV, chỉ in số liệu tổng hợp.

Hai lượt:

1. ``--tao-bang-gan``: mỗi ảnh là một CV (trừ khi có ``gop_trang.csv`` với hai cột
   ``anh,cv_id`` để gộp CV nhiều trang). Chạy bộ trích xuất bước 5, đoán nhóm nghề từ kỹ
   năng trích được, rồi ghép: mỗi nhóm nghề chọn ``--so-tin-moi-nhom`` tin, mỗi tin ghép
   với mọi CV cùng nhóm cộng ``--so-trai-nganh`` CV nhóm khác. Ghi ``b8_gan_tay.csv`` cho
   **người** gán bậc 0–4 (cột ``nguoi_1``, ``nguoi_2`` — hai người gán độc lập, nhìn ảnh CV
   gốc và tin tuyển dụng; thang giống bước 6). Không ghi đè nếu bảng đã có nhãn.
2. Mặc định (sau khi đã gán): NDCG@20 theo tin của mô hình cuối (``b7_mo_hinh.txt``), công
   thức đối chứng và xếp ngẫu nhiên; độ đồng thuận hai người (weighted kappa). So với dữ liệu
   tổng hợp trên **danh sách cùng cỡ và cùng cơ cấu** (NDCG phụ thuộc độ dài danh sách) —
   điểm tổng hợp lấy ngoài mẫu như ``b7_thien_lech.py``.
   Tiêu chí (``docs/ke-hoach-du-lieu-local.md`` mục 5): mô hình ≥ công thức; chênh tổng hợp
   − thật ≤ 0,1. Thêm tiêu chí thứ ba vì danh sách ngắn làm NDCG ngẫu nhiên rất cao (chạy thử
   với **nhãn ngẫu nhiên** vẫn qua cả hai tiêu chí trên): mô hình phải hơn xếp ngẫu nhiên
   theo phép thử hoán vị, p < 0,05. Chênh lệch so bằng **mức nâng chuẩn hoá**
   (NDCG − ngẫu nhiên) / (1 − ngẫu nhiên), để hai bên cùng thang.

3. ``--gan-mo-hinh``: khi chưa có người có chuyên môn tuyển dụng để gán, chạy **đúng bộ gán
   nhãn bước 6** (``qwen3:8b`` tại chỗ, lời dặn v2, 3 lần mỗi cặp, lấy trung vị) lên các cặp
   của bảng → ``b8_nhan_mo_hinh.jsonl``. Đánh giá với ``--nguon-nhan mo_hinh``. Phép đo khi đó
   trả lời "mô hình học trên CV tổng hợp có còn bám nhãn khi gặp CV thật" (phát hiện rò rỉ qua
   tham số sinh), **không** trả lời "nhãn có đúng với người làm tuyển dụng".

    .venv/bin/python tools/du_lieu_local/b8_danh_gia.py --tao-bang-gan
    .venv/bin/python tools/du_lieu_local/b8_danh_gia.py --gan-mo-hinh
    .venv/bin/python tools/du_lieu_local/b8_danh_gia.py [--nguon-nhan nguoi|mo_hinh]

Kết quả: ``data/cv_that/b8_trich_xuat.jsonl``, ``b8_gan_tay.csv``, ``b8_ket_qua.json``.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import statistics
import sys
from collections import Counter, defaultdict

import b7_huan_luyen as b7
import b7_thien_lech as b7b
from b2_tu_dien import FILE_CSV, FILE_VAO, GOC, doc_jsonl
from b5_trich_xuat import BoTrichXuat, doc_tu_dien_csv
from b2_tu_dien import MAY_OLLAMA, MO_HINH
from b6_gan_nhan import HE_THONG_V2, SCHEMA_V2, SO_LAN, goi, kappa_trong_so, mo_ta_ung_vien, mo_ta_vi_tri
from b8_ocr import FILE_OCR, THU_MUC_RA

FILE_GOP = THU_MUC_RA / "gop_trang.csv"
FILE_TRUNG = THU_MUC_RA / "trung.csv"
FILE_TRICH_THAT = THU_MUC_RA / "b8_trich_xuat.jsonl"
FILE_GAN = THU_MUC_RA / "b8_gan_tay.csv"
FILE_KQ = THU_MUC_RA / "b8_ket_qua.json"
FILE_NHAN_MH = THU_MUC_RA / "b8_nhan_mo_hinh.jsonl"
# Nhãn Claude gán mù (đọc toàn văn đã che, không xem nhãn qwen hay điểm mô hình): {cap_id: bậc}.
FILE_NHAN_CLAUDE = THU_MUC_RA / "b8_nhan_claude.json"
NGUONG_NHOM = 0.5          # điểm nhóm nghề thấp hơn thì coi là "khác"
CHENH_TOI_DA = 0.1
SO_LAN_NGAU_NHIEN = 1000
MUC_Y_NGHIA = 0.05
COT = ["cap_id", "tin_id", "tieu_de_tin", "url_tin", "anh_cv", "nhom_nghe_tin", "nhom_nghe_cv_doan",
       "nguoi_1", "nguoi_2", "ghi_chu"]


def doc_cv_that() -> list[dict]:
    trang, da_co = [], set()
    # Ảnh trùng nội dung do b8_trung_gop.py tìm (cùng trang đăng hai lần, khác độ phân giải).
    trung = set()
    if FILE_TRUNG.exists():
        with FILE_TRUNG.open(encoding="utf-8") as f:
            trung = {r["anh"] for r in csv.DictReader(f)}
    for d in sorted(doc_jsonl(FILE_OCR), key=lambda d: d["anh"]):
        # Bỏ ảnh có văn bản trùng hệt ảnh trước (cùng CV đăng / lưu hai lần).
        if d["khong_phai_cv"] or not d["van_ban"].strip() or d["van_ban"] in da_co or d["anh"] in trung:
            continue
        da_co.add(d["van_ban"])
        trang.append(d)
    gop = {}
    if FILE_GOP.exists():
        with FILE_GOP.open(encoding="utf-8") as f:
            gop = {r["anh"]: r["cv_id"] for r in csv.DictReader(f)}
    theo_cv = defaultdict(list)
    for i, d in enumerate(sorted(trang, key=lambda d: d["anh"])):
        theo_cv[gop.get(d["anh"], f"that-{i + 1:03d}")].append(d)
    return [{"cv_id": k, "anh": [d["anh"] for d in v], "van_ban": "\n\n".join(d["van_ban"] for d in v),
             "co_dau_mau": any(d["co_dau_mau"] for d in v)} for k, v in sorted(theo_cv.items())]


def doan_nhom(ky_nang: list[str], kn_nhom: dict[str, Counter], so_tin: Counter) -> tuple[str, float]:
    """Điểm nhóm = tổng, trên các kỹ năng của CV, tỷ lệ tin của nhóm đòi kỹ năng đó."""
    diem = {n: sum(c[k] for k in ky_nang) / so_tin[n] for n, c in kn_nhom.items()}
    n = max(diem, key=diem.get)
    return (n if diem[n] >= NGUONG_NHOM else "khac"), round(diem[n], 2)


def chuan_bi():
    bo = BoTrichXuat(doc_tu_dien_csv(FILE_CSV))
    seed = b7.hang_seed()
    tin = {t["tin_id"]: t for t in doc_jsonl(FILE_VAO)}
    yc = {i: b7.yeu_cau_tin(t, bo) for i, t in tin.items()}
    kn_nhom, so_tin = defaultdict(Counter), Counter()
    for i, t in tin.items():
        so_tin[t["nhom_nghe"]] += 1
        kn_nhom[t["nhom_nghe"]].update(yc[i]["bb"] | yc[i]["ut"])
    return bo, seed, tin, yc, kn_nhom, so_tin


def tao_bang_gan(a: argparse.Namespace) -> int:
    if FILE_GAN.exists():
        with FILE_GAN.open(encoding="utf-8-sig") as f:
            if any(r["nguoi_1"].strip() for r in csv.DictReader(f)):
                print(f"{FILE_GAN.relative_to(GOC)} đã có nhãn — không ghi đè.")
                return 1
    bo, _, tin, _, kn_nhom, so_tin = chuan_bi()
    cv = doc_cv_that()
    with FILE_TRICH_THAT.open("w", encoding="utf-8") as f:
        for c in cv:
            tx = c["tx"] = bo.trich(c["van_ban"]).dict()
            c["nhom"], c["diem_nhom"] = doan_nhom(tx["ky_nang"], kn_nhom, so_tin)
            f.write(json.dumps({"cv_id": c["cv_id"], "anh": c["anh"], "nhom_nghe_doan": c["nhom"],
                                "diem_nhom": c["diem_nhom"], "co_dau_mau": c["co_dau_mau"], **tx},
                               ensure_ascii=False) + "\n")
    FILE_TRICH_THAT.chmod(0o600)
    dem = Counter(c["nhom"] for c in cv)
    print(f"{len(cv)} CV thật · nhóm nghề đoán được: " + ", ".join(f"{k} {v}" for k, v in dem.most_common()))
    print(f"  có dấu hiệu CV mẫu: {sum(c['co_dau_mau'] for c in cv)} · số kỹ năng trích TB: "
          f"{statistics.mean(len(c['tx']['ky_nang']) for c in cv) if cv else 0:.1f}")

    rd = random.Random(70)
    dong = []
    for nhom in sorted(n for n in dem if n != "khac"):
        cung = [c for c in cv if c["nhom"] == nhom]
        khac = [c for c in cv if c["nhom"] != nhom]
        ds_tin = sorted(i for i, t in tin.items() if t["nhom_nghe"] == nhom)
        for tid in rd.sample(ds_tin, min(a.so_tin_moi_nhom, len(ds_tin))):
            for c in cung + rd.sample(khac, min(a.so_trai_nganh, len(khac))):
                t = tin[tid]
                dong.append({"cap_id": f"{tid}|{c['cv_id']}", "tin_id": tid, "tieu_de_tin": t["tieu_de"],
                             "url_tin": t["url"], "anh_cv": " ".join(c["anh"]), "nhom_nghe_tin": nhom,
                             "nhom_nghe_cv_doan": c["nhom"], "nguoi_1": "", "nguoi_2": "", "ghi_chu": ""})
    rd.shuffle(dong)   # trộn để người gán không thấy CV cùng nhóm đứng liền nhau
    with FILE_GAN.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COT)
        w.writeheader()
        w.writerows(dong)
    print(f"{len(dong)} cặp, {len({d['tin_id'] for d in dong})} tin → {FILE_GAN.relative_to(GOC)}")
    print("Thang bậc: 0 trái ngành / không liên quan · 1 cùng lĩnh vực nhưng thiếu hầu hết yêu cầu · "
          "2 đáp ứng một phần · 3 đáp ứng phần lớn · 4 đáp ứng gần đủ cả kỹ năng lẫn kinh nghiệm.")
    return 0


def trich_lai() -> int:
    """Chạy lại bộ trích xuất trên b8_ocr.jsonl mới, GIỮ NGUYÊN các cặp trong bảng gán."""
    bo = BoTrichXuat(doc_tu_dien_csv(FILE_CSV))
    cv = {c["cv_id"]: c for c in doc_cv_that()}
    with FILE_GAN.open(encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            cid = r["cap_id"].split("|", 1)[1]
            if cid not in cv or " ".join(cv[cid]["anh"]) != r["anh_cv"]:
                print(f"Mã {cid} không còn trỏ đúng ảnh {r['anh_cv'][:20]}… — không trích lại.")
                return 1
    cu = {d["cv_id"]: d for d in doc_jsonl(FILE_TRICH_THAT)}
    doi = 0
    with FILE_TRICH_THAT.open("w", encoding="utf-8") as f:
        for cid, c in cv.items():
            tx = bo.trich(c["van_ban"]).dict()
            giu = {k: cu[cid][k] for k in ("nhom_nghe_doan", "diem_nhom") if cid in cu}
            doi += cid in cu and set(cu[cid]["ky_nang"]) != set(tx["ky_nang"])
            f.write(json.dumps({"cv_id": cid, "anh": c["anh"], **giu, "co_dau_mau": c["co_dau_mau"], **tx},
                               ensure_ascii=False) + "\n")
    print(f"Trích lại {len(cv)} CV, giữ nguyên cặp; {doi} CV đổi danh sách kỹ năng")
    return 0


def gan_mo_hinh(a: argparse.Namespace) -> int:
    _, _, tin, _, _, _ = chuan_bi()
    trich = {d["cv_id"]: d for d in doc_jsonl(FILE_TRICH_THAT)}
    with FILE_GAN.open(encoding="utf-8-sig") as f:
        cap = sorted(csv.DictReader(f), key=lambda r: r["cap_id"])
    da_co = {d["cap_id"] for d in doc_jsonl(FILE_NHAN_MH)} if FILE_NHAN_MH.exists() else set()
    viec = [r for r in cap if r["cap_id"] not in da_co]
    print(f"Gán bằng {a.mo_hinh}: {len(cap)} cặp, còn {len(viec)}, {SO_LAN} lần mỗi cặp (lời dặn v2 bước 6)")
    with FILE_NHAN_MH.open("a", encoding="utf-8") as f:
        for i, r in enumerate(viec, 1):
            cv_id = r["cap_id"].split("|", 1)[1]
            vt = mo_ta_vi_tri(tin[r["tin_id"]])
            lan_gan = []
            for lan in range(1, SO_LAN + 1):
                uv, _ = mo_ta_ung_vien(trich[cv_id], lan, r["cap_id"])
                for _ in range(3):
                    try:
                        kq, ts = goi(a.may, a.mo_hinh, f"{vt}\n\n{uv}", 120, HE_THONG_V2, SCHEMA_V2)
                        lan_gan.append({"lan": lan, "bac": int(kq["bac"]), **ts})
                        break
                    except Exception as e:  # noqa: BLE001 — thử lại, quá 3 lần thì ghi lỗi
                        loi = type(e).__name__
                else:
                    lan_gan.append({"lan": lan, "loi": loi})
            bac = [x["bac"] for x in lan_gan if "bac" in x]
            f.write(json.dumps({"cap_id": r["cap_id"], "tin_id": r["tin_id"], "mo_hinh": a.mo_hinh,
                                "lan_gan": lan_gan, "bac": int(statistics.median(bac)) if bac else None},
                               ensure_ascii=False) + "\n")
            f.flush()
            print(f"  [{i}/{len(viec)}] bậc {bac}")
    FILE_NHAN_MH.chmod(0o600)
    nhan = [d for d in doc_jsonl(FILE_NHAN_MH) if len([x for x in d["lan_gan"] if "bac" in x]) == SO_LAN]
    b = [[x["bac"] for x in d["lan_gan"]] for d in nhan]
    print(f"Nhất quán 3 lần trên CV thật ({len(b)} cặp): trùng bậc "
          f"{sum(len(set(x)) == 1 for x in b) / len(b):.1%}, lệch ≤ 1 bậc "
          f"{sum(max(x) - min(x) <= 1 for x in b) / len(b):.1%}  (CV tổng hợp: 47,3% / 88,9%)")
    print("Phân bố bậc: " + ", ".join(f"{k}: {v}" for k, v in sorted(Counter(d['bac'] for d in nhan).items())))
    return 0


def ndcg_theo_tin(dong: list[dict], diem: dict[str, float]) -> float:
    return b7.ndcg_nhom(dong, [diem[d["cap_id"]] for d in dong])


def ndcg_tung_tin(dong: list[dict], diem: dict[str, float]) -> dict[str, float]:
    theo_tin = defaultdict(list)
    for d in dong:
        theo_tin[d["tin_id"]].append((diem[d["cap_id"]], d["nhan"]))
    return {t: b7.ndcg([n for _, n in sorted(v, key=lambda x: -x[0])]) for t, v in theo_tin.items()}


def so_sanh_cap(dong: list[dict], diem_mh: dict, doi: dict[str, dict]) -> dict:
    """Hiệu NDCG mô hình − đối chứng, khoảng tin cậy 95% bootstrap theo tin."""
    mh = ndcg_tung_tin(dong, diem_mh)
    ds_tin = sorted(mh)
    rd = random.Random(70)
    kq = {}
    for ten, d in doi.items():
        dc = ndcg_tung_tin(dong, d)
        hieu = {t: mh[t] - dc[t] for t in ds_tin}
        bs = sorted(statistics.mean(hieu[rd.choice(ds_tin)] for _ in ds_tin) for _ in range(SO_LAN_NGAU_NHIEN))
        lo, hi = bs[int(0.025 * len(bs))], bs[int(0.975 * len(bs)) - 1]
        kq[ten] = {"ndcg": statistics.mean(dc.values()), "hieu": statistics.mean(hieu.values()),
                   "ktc95": [lo, hi], "dat": lo > 0, "so_tin_hon": sum(v > 0 for v in hieu.values()),
                   "so_tin_kem": sum(v < 0 for v in hieu.values())}
        print(f"  mô hình − {ten:<11}: {kq[ten]['hieu']:+.3f}, KTC95 [{lo:+.3f}, {hi:+.3f}] "
              f"(hơn {kq[ten]['so_tin_hon']}, kém {kq[ten]['so_tin_kem']} / {len(ds_tin)} tin) → "
              f"{'ĐẠT' if lo > 0 else 'KHÔNG ĐẠT'}")
    return kq


def danh_gia(a: argparse.Namespace) -> int:
    lgb = b7.nap_lightgbm()
    import numpy as np

    with FILE_GAN.open(encoding="utf-8-sig") as f:
        gan = list(csv.DictReader(f))
    if a.nguon_nhan == "claude":
        cl = json.loads(FILE_NHAN_CLAUDE.read_text(encoding="utf-8"))
        gan = [dict(r, nguoi_1=str(cl[r["cap_id"]]), nguoi_2="") for r in gan if r["cap_id"] in cl]
        print(f"Nguồn nhãn: Claude gán mù trên toàn văn đã che, {len(gan)} cặp — KHÔNG phải chuyên gia.")
        mh = {d["cap_id"]: d["bac"] for d in doc_jsonl(FILE_NHAN_MH) if d["bac"] is not None}
        chung = [r["cap_id"] for r in gan if r["cap_id"] in mh]
        if len(chung) >= 10:
            x, y = [cl[c] for c in chung], [mh[c] for c in chung]
            kq_dt = {"so_cap": len(chung), "trung_bac": sum(i == j for i, j in zip(x, y)) / len(x),
                     "lech_toi_da_1": sum(abs(i - j) <= 1 for i, j in zip(x, y)) / len(x),
                     "kappa": kappa_trong_so(x, y), "tb_claude": statistics.mean(x), "tb_qwen": statistics.mean(y)}
            print(f"Đồng thuận Claude ↔ qwen3:8b ({len(chung)} cặp): trùng bậc {kq_dt['trung_bac']:.1%}, lệch ≤ 1 "
                  f"{kq_dt['lech_toi_da_1']:.1%}, weighted kappa {kq_dt['kappa']:.3f}; bậc TB Claude "
                  f"{kq_dt['tb_claude']:.2f}, qwen {kq_dt['tb_qwen']:.2f}")
    elif a.nguon_nhan == "mo_hinh":
        mh = {d["cap_id"]: d["bac"] for d in doc_jsonl(FILE_NHAN_MH) if d["bac"] is not None}
        gan = [dict(r, nguoi_1=str(mh[r["cap_id"]]), nguoi_2="") for r in gan if r["cap_id"] in mh]
        print(f"Nguồn nhãn: bộ gán bước 6 (mô hình), {len(gan)} cặp — KHÔNG phải nhãn người.")
    else:
        gan = [r for r in gan if r["nguoi_1"].strip()]
    if not gan:
        print(f"Chưa có nhãn trong {FILE_GAN.relative_to(GOC)} — điền cột nguoi_1 (và nguoi_2) trước.")
        return 1
    hai = [r for r in gan if r["nguoi_2"].strip()]
    kq = {"nguon_nhan": a.nguon_nhan, "so_cap": len(gan), "so_cap_hai_nguoi": len(hai)}
    if a.nguon_nhan == "claude" and "kq_dt" in locals():
        kq["dong_thuan_claude_qwen"] = kq_dt
    if len(hai) >= 10:
        x, y = [int(r["nguoi_1"]) for r in hai], [int(r["nguoi_2"]) for r in hai]
        kq["kappa_hai_nguoi"] = kappa_trong_so(x, y)
        kq["trung_bac_hai_nguoi"] = sum(i == j for i, j in zip(x, y)) / len(x)
        print(f"Đồng thuận hai người ({len(hai)} cặp): trùng bậc {kq['trung_bac_hai_nguoi']:.1%}, "
              f"weighted kappa {kq['kappa_hai_nguoi']:.3f}")

    _, seed, _, yc, _, _ = chuan_bi()
    trich = {d["cv_id"]: d for d in doc_jsonl(FILE_TRICH_THAT)}
    nn = __import__("b7_ngu_nghia").chuan_bi({c["cv_id"]: c["van_ban"] for c in doc_cv_that()})
    ten_dt = json.loads(b7.FILE_KQ.read_text(encoding="utf-8"))["dac_trung"]
    dong = []
    for r in gan:
        cv_id = r["cap_id"].split("|", 1)[1]
        nhan = [int(r["nguoi_1"])] + ([int(r["nguoi_2"])] if r["nguoi_2"].strip() else [])
        dong.append({"cap_id": r["cap_id"], "tin_id": r["tin_id"], "nhan": round(statistics.mean(nhan)),
                     "trai_nganh": r["nhom_nghe_cv_doan"] != r["nhom_nghe_tin"],
                     **b7.dac_trung(trich[cv_id], yc[r["tin_id"]], seed, nn)})
    m = lgb.Booster(model_file=str(b7.FILE_MO_HINH))
    X = np.array([[d[k] for k in ten_dt] for d in dong], dtype=float)
    diem = {"mo_hinh": dict(zip((d["cap_id"] for d in dong), map(float, m.predict(X)))),
            "cong_thuc": {d["cap_id"]: d["diem_cong_thuc"] for d in dong}}
    if (b7.THU_MUC / "b7_mo_hinh.nhan_cu.txt").exists():
        # Tiêu chí mục 15 (nhật ký): mô hình mới phải hơn mô hình cũ và hơn cos_cv_tin một mình,
        # khoảng tin cậy 95% (bootstrap theo tin) của hiệu không chứa 0.
        kq_cu = json.loads((b7.THU_MUC / "b7_ket_qua.nhan_cu.json").read_text(encoding="utf-8"))["dac_trung"]
        m_cu = lgb.Booster(model_file=str(b7.THU_MUC / "b7_mo_hinh.nhan_cu.txt"))
        X_cu = np.array([[d[k] for k in kq_cu] for d in dong], dtype=float)
        doi = {"mo_hinh_cu": dict(zip((d["cap_id"] for d in dong), map(float, m_cu.predict(X_cu)))),
               "cos_cv_tin": {d["cap_id"]: d["cos_cv_tin"] for d in dong}}
        kq["so_cap_doi_chung"] = so_sanh_cap(dong, diem["mo_hinh"], doi)
    that = {k: ndcg_theo_tin(dong, v) for k, v in diem.items()}
    rd = random.Random(70)
    ngau = [ndcg_theo_tin(dong, {d["cap_id"]: rd.random() for d in dong}) for _ in range(SO_LAN_NGAU_NHIEN)]
    that["ngau_nhien"] = statistics.mean(ngau)
    # Phép thử hoán vị: bao nhiêu lần xếp ngẫu nhiên đạt NDCG ≥ mô hình.
    p_hoan_vi = (1 + sum(x >= that["mo_hinh"] for x in ngau)) / (1 + len(ngau))

    # Dữ liệu tổng hợp, cùng cỡ và cơ cấu danh sách: với mỗi tin trong bảng gán, lấy ngẫu nhiên
    # đúng số CV cùng ngành / trái ngành như danh sách thật, từ cặp tổng hợp của chính tin đó.
    tong_hop = list(doc_jsonl(b7.FILE_DT))
    oof = b7b.diem_ngoai_mau(lgb, np, tong_hop, ten_dt)
    th_theo_tin = defaultdict(lambda: {False: [], True: []})
    for d in tong_hop:
        th_theo_tin[d["tin_id"]][d["trai_nganh"]].append(d)
    co_cau = defaultdict(Counter)
    for d in dong:
        co_cau[d["tin_id"]][d["trai_nganh"]] += 1
    mau = {"mo_hinh": [], "cong_thuc": [], "ngau_nhien": []}
    for _ in range(SO_LAN_NGAU_NHIEN):
        ds = []
        for tid, cc in co_cau.items():
            for tn, n in cc.items():
                nguon = th_theo_tin[tid][tn]
                ds += [dict(d, cap_id=f"{d['cap_id']}#{j}") | {"_goc": d["cap_id"]}
                       for j, d in enumerate(rd.sample(nguon, min(n, len(nguon))))]
        mau["mo_hinh"].append(ndcg_theo_tin(ds, {d["cap_id"]: oof[d["_goc"]] for d in ds}))
        mau["cong_thuc"].append(ndcg_theo_tin(ds, {d["cap_id"]: d["diem_cong_thuc"] for d in ds}))
        mau["ngau_nhien"].append(ndcg_theo_tin(ds, {d["cap_id"]: rd.random() for d in ds}))
    tong = {k: statistics.mean(v) for k, v in mau.items()}

    print(f"\n{len(dong)} cặp, {len(co_cau)} tin, {sum(d['trai_nganh'] for d in dong)} cặp trái ngành. "
          f"NDCG@{b7.K_NDCG}:")
    def nang(x: dict, k: str) -> float:
        return (x[k] - x["ngau_nhien"]) / (1 - x["ngau_nhien"]) if x["ngau_nhien"] < 1 else 0.0

    print(f"  {'':<11} {'CV thật':>8} {'tổng hợp cùng cỡ':>17}   mức nâng chuẩn hoá (thật / tổng hợp)")
    for k in ("mo_hinh", "cong_thuc", "ngau_nhien"):
        print(f"  {k:<11} {that[k]:>8.3f} {tong[k]:>17.3f}"
              + (f"   {nang(that, k):.3f} / {nang(tong, k):.3f}" if k != "ngau_nhien" else ""))
    dat_1 = that["mo_hinh"] >= that["cong_thuc"]
    chenh = nang(tong, "mo_hinh") - nang(that, "mo_hinh")
    dat_2 = chenh <= CHENH_TOI_DA
    dat_3 = p_hoan_vi < MUC_Y_NGHIA
    print(f"  1. mô hình ≥ công thức trên CV thật: {'ĐẠT' if dat_1 else 'KHÔNG ĐẠT'}")
    print(f"  2. chênh mức nâng tổng hợp − thật {chenh:+.3f} ≤ {CHENH_TOI_DA}: {'ĐẠT' if dat_2 else 'KHÔNG ĐẠT'}")
    print(f"  3. mô hình hơn ngẫu nhiên, phép thử hoán vị p = {p_hoan_vi:.3f} < {MUC_Y_NGHIA}: "
          f"{'ĐẠT' if dat_3 else 'KHÔNG ĐẠT'}")
    print("  Phân bố nhãn người: " + ", ".join(f"{k}: {v}" for k, v in sorted(Counter(d['nhan'] for d in dong).items())))
    kq.update({"ndcg_that": that, "ndcg_tong_hop_cung_co": tong, "chenh_muc_nang": chenh,
               "p_hoan_vi": p_hoan_vi, "dat_mo_hinh_hon_cong_thuc": dat_1, "dat_chenh": dat_2,
               "dat_hon_ngau_nhien": dat_3})
    ra = FILE_KQ.with_name(f"b8_ket_qua_{a.nguon_nhan}.json")
    ra.write_text(json.dumps(kq, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"→ {ra.relative_to(GOC)}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--tao-bang-gan", action="store_true")
    ap.add_argument("--so-tin-moi-nhom", type=int, default=2)
    ap.add_argument("--so-trai-nganh", type=int, default=2)
    ap.add_argument("--gan-mo-hinh", action="store_true")
    ap.add_argument("--nguon-nhan", choices=["nguoi", "mo_hinh", "claude"], default="nguoi")
    ap.add_argument("--trich-lai", action="store_true")
    ap.add_argument("--mo-hinh", default=MO_HINH)
    ap.add_argument("--may", default=MAY_OLLAMA)
    a = ap.parse_args()
    sys.stdout.reconfigure(line_buffering=True)
    if a.tao_bang_gan:
        return tao_bang_gan(a)
    if a.trich_lai:
        return trich_lai()
    return gan_mo_hinh(a) if a.gan_mo_hinh else danh_gia(a)


if __name__ == "__main__":
    sys.exit(main())
