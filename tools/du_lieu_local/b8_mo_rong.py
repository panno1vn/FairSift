#!/usr/bin/env python3
"""Bước 8, đợt 2 — mở rộng CV thật (174 CV) theo ``docs/ke-hoach-cai-tien-mo-hinh.md`` (1.4, 2.5).

Giữ nguyên 31 CV cũ và 78 cặp đã gán nhãn Claude trong ``b8_gan_tay.csv`` (mã ``that-001…031``).

``--chuan-bi``
    Trích xuất lại mọi CV (``b8_trich_xuat.jsonl``), đoán nhóm nghề cho CV mới, đoán ngôn ngữ.
    Chia **CV mới** ngẫu nhiên (hạt giống cố định, phân tầng theo nhóm nghề × ngôn ngữ) thành
    nhóm **H** (huấn luyện, cặp gán bằng ``qwen3:14b``) và **K** (kiểm tra, cặp gán mù bằng Claude);
    31 CV cũ thuộc K. Chia **trước** khi ai đọc nội dung: CV nhóm K không được dùng để sửa luật,
    chọn đặc trưng hay làm mẫu sinh CV. Ghép cặp: mỗi nhóm nghề ``SO_TIN`` tin (gồm 2 tin của bảng
    cũ), mỗi tin ghép với mọi CV cùng nhóm nghề trong cùng phần chia + ``SO_TRAI_NGANH`` CV khác nhóm.
    Ghi ``b8_chia.csv``, ``b8_cap_dot2.csv``.

``--gan-14b``
    Gán ``qwen3:14b`` đọc toàn văn đã che (đúng bộ gán của 1.653 cặp tổng hợp) cho mọi cặp đợt 2,
    nhóm H trước. Chạy tiếp được khi bị ngắt. Ghi ``b8_nhan_14b_dot2.jsonl``.

``--goi-claude``
    Gói gán mù cho Claude (bước 3.2): cặp nhóm K, **xếp theo CV** (mỗi tin, mỗi CV đọc một lần),
    mã ``T01…`` / ``C001…`` thay mã thật; bảng mã riêng. Không kèm nhãn 14B hay điểm mô hình.
    Ghi ``goi_gan_nhan_dot2.md``, ``goi_gan_nhan_dot2_ma.json``.

``--cham``
    Bước 3.3 — chấm **một lần** trên tập kiểm tra (cặp K đợt 2 + 78 cặp cũ, nhãn Claude) theo 6 tiêu
    chí chốt trước ở mục 4 của kế hoạch (tiêu chí 6 đo riêng bằng ``b7_thien_lech.py``). Chạy hai
    phần: mọi CV, và bỏ CV K trong ``cv_loai.csv``. Mô hình cũ = ``b7_mo_hinh.vong1.txt``.
    Ghi ``b8_ket_qua_3_3.json``.

``--cham-vong3``
    Vòng 3 (mục 4b của kế hoạch) — như ``--cham`` nhưng mô hình cũ là mô hình vòng 2 chạy với bộ đồ
    của nó: điểm đóng băng ở ``b8_diem_mo_hinh_vong2.json`` (``b8_dong_bang.py``). Tiêu chí 1–5 chỉ
    đạt khi đạt ở **cả hai cột**; tiêu chí 6 đọc ``b7_thien_lech.json`` (phải cùng mô hình). Ghi
    ``b8_ket_qua_vong3.json``, không đè kết quả 3.3.

``--nhap-claude FILE``
    Đọc nhãn Claude (mỗi dòng ``C001 T05 3``), đối mã, kiểm đủ cặp → ``b8_nhan_claude_dot2.json``.

    .venv/bin/python tools/du_lieu_local/b8_mo_rong.py --chuan-bi
    .venv/bin/python tools/du_lieu_local/b8_mo_rong.py --gan-14b
    .venv/bin/python tools/du_lieu_local/b8_mo_rong.py --goi-claude
    .venv/bin/python tools/du_lieu_local/b8_mo_rong.py --nhap-claude nhan.txt
    .venv/bin/python tools/du_lieu_local/b8_mo_rong.py --cham
    .venv/bin/python tools/du_lieu_local/b8_mo_rong.py --cham-vong3

Không in nội dung CV, chỉ in số đếm.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import statistics
import re
import sys
import time
from collections import Counter, defaultdict

from b2_tu_dien import FILE_CSV, GOC, doc_jsonl
from b5_trich_xuat import BoTrichXuat, doc_tu_dien_csv
from b6_chan_doan_toan_van import gan
from b6_gan_nhan import HE_THONG_V2, mo_ta_vi_tri
from b8_danh_gia import FILE_GAN, FILE_TRICH_THAT, chuan_bi, doan_nhom, doc_cv_that
from b8_ocr import THU_MUC_RA

FILE_CHIA = THU_MUC_RA / "b8_chia.csv"
FILE_CAP = THU_MUC_RA / "b8_cap_dot2.csv"
FILE_NHAN_14B = THU_MUC_RA / "b8_nhan_14b_dot2.jsonl"
FILE_GOI = THU_MUC_RA / "goi_gan_nhan_dot2.md"
FILE_GOI_MA = THU_MUC_RA / "goi_gan_nhan_dot2_ma.json"
FILE_NHAN_CLAUDE_DOT2 = THU_MUC_RA / "b8_nhan_claude_dot2.json"
# CV phải loại do lỗi gộp / tách trang, trùng người, hoặc cùng người nằm ở cả H và K (Claude
# đọc toàn văn nhóm K và các CV H bị dò ra; nhật ký mục 18): cv_id, chia, loai, ghi_chu.
FILE_CV_LOAI = THU_MUC_RA / "cv_loai.csv"
FILE_KQ_33 = THU_MUC_RA / "b8_ket_qua_3_3.json"
FILE_KQ_V3 = THU_MUC_RA / "b8_ket_qua_vong3.json"
FILE_DIEM_VONG2 = THU_MUC_RA / "b8_diem_mo_hinh_vong2.json"
# Tiêu chí mục 4 của kế hoạch — chốt trước khi chấm, không sửa sau khi thấy kết quả.
TC_CHENH_NANG = 0.1
TC_KHONG_KEM_CU = -0.01
TC_NAM_ANH = 0.80
TC_CAP_ANH = 0.80
TC_CHENH_NGON_NGU = 0.05
MO_HINH_GAN = "qwen3:14b"
SO_TIN = 4
SO_TRAI_NGANH = 2
TI_LE_H = 0.5
HAT = 70
_DAU_VIET = re.compile(r"[ăâđêôơưạảấầẩẫậắằẳẵặẹẻẽếềểễệịỉĩọỏốồổỗộớờởỡợụủứừửữựỳỷỹý]")


def doc_cv_loai() -> dict[str, dict]:
    if not FILE_CV_LOAI.exists():
        return {}
    with FILE_CV_LOAI.open(encoding="utf-8") as f:
        return {r["cv_id"]: r for r in csv.DictReader(f)}


def ngon_ngu(van_ban: str) -> str:
    return "vi" if len(_DAU_VIET.findall(van_ban.lower())) / max(len(van_ban), 1) > 0.03 else "en"


def chuan_bi_dot2() -> int:
    bo = BoTrichXuat(doc_tu_dien_csv(FILE_CSV))
    _, _, tin, _, kn_nhom, so_tin = chuan_bi()
    cv = doc_cv_that()
    cu = {d["cv_id"]: d for d in doc_jsonl(FILE_TRICH_THAT)}
    with FILE_GAN.open(encoding="utf-8-sig") as f:
        bang_cu = list(csv.DictReader(f))
    for r in bang_cu:   # mã cũ phải còn trỏ đúng ảnh, nếu không nhãn Claude bị lệch
        cid = r["cap_id"].split("|", 1)[1]
        c = next((c for c in cv if c["cv_id"] == cid), None)
        if c is None or " ".join(c["anh"]) != r["anh_cv"]:
            print(f"Mã {cid} không còn trỏ đúng ảnh — dừng.")
            return 1
    with FILE_TRICH_THAT.open("w", encoding="utf-8") as f:
        for c in cv:
            tx = c["tx"] = bo.trich(c["van_ban"]).dict()
            if c["cv_id"] in cu:   # giữ nhóm nghề đã đoán của CV cũ (bảng gán dựa vào nó)
                c["nhom"], c["diem_nhom"] = cu[c["cv_id"]]["nhom_nghe_doan"], cu[c["cv_id"]]["diem_nhom"]
            else:
                c["nhom"], c["diem_nhom"] = doan_nhom(tx["ky_nang"], kn_nhom, so_tin)
            f.write(json.dumps({"cv_id": c["cv_id"], "anh": c["anh"], "nhom_nghe_doan": c["nhom"],
                                "diem_nhom": c["diem_nhom"], "co_dau_mau": c["co_dau_mau"], **tx},
                               ensure_ascii=False) + "\n")
    FILE_TRICH_THAT.chmod(0o600)

    # Chia H / K cho CV mới, phân tầng theo (nhóm nghề, ngôn ngữ).
    rd = random.Random(HAT)
    tang = defaultdict(list)
    for c in cv:
        c["nn"] = ngon_ngu(c["van_ban"])
        if c["cv_id"] in cu:
            c["chia"] = "K"
        else:
            tang[(c["nhom"], c["nn"])].append(c)
    for k in sorted(tang):
        ds = sorted(tang[k], key=lambda c: c["cv_id"])
        rd.shuffle(ds)
        n_h = round(len(ds) * TI_LE_H + rd.random() - 0.5)   # tầng lẻ: làm tròn ngẫu nhiên
        for i, c in enumerate(ds):
            c["chia"] = "H" if i < n_h else "K"
    with FILE_CHIA.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["cv_id", "chia", "ngon_ngu", "nhom_nghe_doan", "cu"])
        w.writerows((c["cv_id"], c["chia"], c["nn"], c["nhom"], int(c["cv_id"] in cu)) for c in cv)

    # Tin cho mỗi nhóm nghề: 2 tin của bảng cũ + thêm cho đủ SO_TIN.
    tin_cu = defaultdict(set)
    for r in bang_cu:
        tin_cu[r["nhom_nghe_tin"]].add(r["tin_id"])
    cap_cu = {r["cap_id"] for r in bang_cu}
    nhom_nghe = sorted({t["nhom_nghe"] for t in tin.values()})
    dong = []
    for nhom in nhom_nghe:
        ds_tin = sorted(tin_cu[nhom]) + rd.sample(sorted(i for i, t in tin.items()
                                                        if t["nhom_nghe"] == nhom and i not in tin_cu[nhom]),
                                                 SO_TIN - len(tin_cu[nhom]))
        for chia in ("H", "K"):
            phan = [c for c in cv if c["chia"] == chia]
            cung = [c for c in phan if c["nhom"] == nhom]
            khac = [c for c in phan if c["nhom"] != nhom]
            if not cung:
                continue
            for tid in ds_tin:
                for c in cung + rd.sample(khac, min(SO_TRAI_NGANH, len(khac))):
                    cap = f"{tid}|{c['cv_id']}"
                    if cap in cap_cu:
                        continue
                    dong.append({"cap_id": cap, "tin_id": tid, "cv_id": c["cv_id"], "chia": chia,
                                 "ngon_ngu": c["nn"], "nhom_nghe_tin": nhom, "nhom_nghe_cv_doan": c["nhom"],
                                 "trai_nganh": int(c["nhom"] != nhom)})
    with FILE_CAP.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(dong[0]))
        w.writeheader()
        w.writerows(dong)

    chia = Counter((c["chia"], c["nn"]) for c in cv)
    print(f"{len(cv)} CV thật · H: {chia[('H', 'vi')]} Việt + {chia[('H', 'en')]} Anh · "
          f"K: {chia[('K', 'vi')]} Việt + {chia[('K', 'en')]} Anh (gồm 31 CV cũ)")
    print("Nhóm nghề đoán: " + ", ".join(f"{k} {v}" for k, v in Counter(c["nhom"] for c in cv).most_common()))
    print(f"Không trích được số năm: {sum(c['tx']['so_nam_kinh_nghiem'] is None for c in cv)}/{len(cv)}")
    pc = Counter(d["chia"] for d in dong)
    print(f"Cặp đợt 2: H {pc['H']}, K {pc['K']} (+ 78 cặp cũ thuộc K), {len({d['tin_id'] for d in dong})} tin "
          f"→ {FILE_CAP.relative_to(GOC)}")
    return 0


def gan_14b() -> int:
    _, _, tin, _, _, _ = chuan_bi()
    van_ban = {c["cv_id"]: c["van_ban"] for c in doc_cv_that()}
    with FILE_CAP.open(encoding="utf-8") as f:
        cap = sorted(csv.DictReader(f), key=lambda r: (r["chia"] != "H", r["cap_id"]))
    da_co = {d["cap_id"] for d in doc_jsonl(FILE_NHAN_14B)} if FILE_NHAN_14B.exists() else set()
    viec = [r for r in cap if r["cap_id"] not in da_co]
    print(f"Gán {MO_HINH_GAN} đọc toàn văn: {len(cap)} cặp, đã có {len(da_co)}, còn {len(viec)}")
    t0 = time.time()
    with FILE_NHAN_14B.open("a", encoding="utf-8") as f:
        for i, r in enumerate(viec, 1):
            bac = gan(tin[r["tin_id"]], van_ban[r["cv_id"]], MO_HINH_GAN)
            f.write(json.dumps({"cap_id": r["cap_id"], "tin_id": r["tin_id"], "cv_id": r["cv_id"],
                                "chia": r["chia"], "mo_hinh": MO_HINH_GAN, "bac": bac}, ensure_ascii=False) + "\n")
            f.flush()
            if i % 10 == 0 or i == len(viec):
                tb = (time.time() - t0) / i
                print(f"  [{i}/{len(viec)}] {tb:.0f} s/cặp, còn ~{tb * (len(viec) - i) / 3600:.1f} giờ")
    FILE_NHAN_14B.chmod(0o600)
    nhan = list(doc_jsonl(FILE_NHAN_14B))
    print(f"Xong: {len(nhan)} cặp, hỏng {sum(d['bac'] is None for d in nhan)}; phân bố "
          + ", ".join(f"{k}: {v}" for k, v in sorted(Counter(d["bac"] for d in nhan if d["bac"] is not None).items())))
    return 0


def goi_claude() -> int:
    _, _, tin, _, _, _ = chuan_bi()
    van_ban = {c["cv_id"]: c["van_ban"] for c in doc_cv_that()}
    with FILE_CAP.open(encoding="utf-8") as f:
        cap = [r for r in csv.DictReader(f) if r["chia"] == "K"]
    rd = random.Random(HAT + 1)   # xáo thứ tự để mã không lộ nhóm nghề hay CV cũ / mới
    ds_tin = sorted({r["tin_id"] for r in cap})
    ds_cv = sorted({r["cv_id"] for r in cap})
    rd.shuffle(ds_tin)
    rd.shuffle(ds_cv)
    ma_tin = {t: f"T{i:02d}" for i, t in enumerate(ds_tin, 1)}
    ma_cv = {c: f"C{i:03d}" for i, c in enumerate(ds_cv, 1)}
    theo_cv = defaultdict(list)
    for r in cap:
        theo_cv[r["cv_id"]].append(ma_tin[r["tin_id"]])
    url = re.compile(r"\b(?:https?://|www\.)\S+|\b(?:linkedin|facebook|fb|github)\.com/\S*", re.I)
    phan = ["# Gói gán mù đợt 2 — nhóm K", "", "Thang bậc (giống bộ gán qwen3:14b, nhưng đọc CV toàn văn):",
            "", HE_THONG_V2.replace("danh sách kỹ năng của ứng viên", "CV của ứng viên"), "",
            "Ghi nhãn mỗi dòng: `C001 T05 3`.", "", "## Tin tuyển dụng", ""]
    for t in sorted(ma_tin, key=ma_tin.get):
        phan += [f"######## {ma_tin[t]} ########", mo_ta_vi_tri(tin[t]), ""]
    phan += ["## CV", ""]
    for c in sorted(ma_cv, key=ma_cv.get):
        phan += [f"==== {ma_cv[c]} — chấm với: {' '.join(sorted(theo_cv[c]))} ====",
                 url.sub("[LIÊN KẾT]", van_ban[c]), ""]
    FILE_GOI.write_text("\n".join(phan), encoding="utf-8")
    FILE_GOI_MA.write_text(json.dumps({"tin": {v: k for k, v in ma_tin.items()},
                                       "cv": {v: k for k, v in ma_cv.items()}}, ensure_ascii=False, indent=0),
                           encoding="utf-8")
    for p in (FILE_GOI, FILE_GOI_MA):
        p.chmod(0o600)
    print(f"{len(cap)} cặp, {len(ma_tin)} tin, {len(ma_cv)} CV → {FILE_GOI.relative_to(GOC)} "
          f"({FILE_GOI.stat().st_size // 1024} KB)")
    return 0


def nhap_claude(duong_dan: str) -> int:
    ma = json.loads(FILE_GOI_MA.read_text(encoding="utf-8"))
    with FILE_CAP.open(encoding="utf-8") as f:
        can = {r["cap_id"] for r in csv.DictReader(f) if r["chia"] == "K"}
    nhan = {}
    for i, dong in enumerate(open(duong_dan, encoding="utf-8"), 1):
        m = re.fullmatch(r"\s*(C\d{3})\s+(T\d{2})\s+([0-4])\s*(?:#.*)?", dong.rstrip("\n"))
        if not m:
            if dong.strip() and not dong.lstrip().startswith("#"):
                print(f"Dòng {i} sai dạng: {dong.strip()[:40]}")
                return 1
            continue
        cap = f"{ma['tin'][m[2]]}|{ma['cv'][m[1]]}"
        if cap not in can:
            print(f"Dòng {i}: {m[1]} {m[2]} không phải cặp cần chấm")
            return 1
        nhan[cap] = int(m[3])
    thieu = can - nhan.keys()
    print(f"{len(nhan)}/{len(can)} cặp; phân bố " + ", ".join(f"{k}: {v}" for k, v in sorted(Counter(nhan.values()).items())))
    if thieu:
        print(f"Thiếu {len(thieu)} cặp — chưa ghi.")
        return 1
    FILE_NHAN_CLAUDE_DOT2.write_text(json.dumps(nhan, ensure_ascii=False, indent=0), encoding="utf-8")
    FILE_NHAN_CLAUDE_DOT2.chmod(0o600)
    print(f"→ {FILE_NHAN_CLAUDE_DOT2.relative_to(GOC)}")
    return 0


def ty_le_cap_dung(dong: list[dict], diem: dict[str, float], loc) -> tuple[float, int]:
    """Trong cùng một tin, mọi cặp CV khác nhãn thoả ``loc(a, b)``: tỷ lệ CV nhãn cao hơn được xếp trên."""
    theo_tin = defaultdict(list)
    for d in dong:
        theo_tin[d["tin_id"]].append(d)
    dung = tong = 0
    for ds in theo_tin.values():
        for i, a in enumerate(ds):
            for b in ds[i + 1:]:
                if a["nhan"] == b["nhan"] or not loc(a, b):
                    continue
                tot, kem = (a, b) if a["nhan"] > b["nhan"] else (b, a)
                tong += 1
                dung += diem[tot["cap_id"]] > diem[kem["cap_id"]]
    return (dung / tong if tong else float("nan")), tong


def tap_kiem_tra() -> tuple[list[dict], set[str]]:
    """Tập kiểm tra của bước 3.3: cặp K đợt 2 (nhãn Claude đợt 2) + 78 cặp cũ (nhãn Claude đợt 1),
    kèm đặc trưng dựng bằng từ điển / bản trích xuất **đang trỏ tới lúc gọi**. Trả (cặp, CV K bị loại)."""
    import b7_huan_luyen as b7
    from b8_danh_gia import FILE_NHAN_CLAUDE

    _, seed, _, yc, _, _ = chuan_bi()
    with FILE_CHIA.open(encoding="utf-8") as f:
        nn_cv = {r["cv_id"]: r["ngon_ngu"] for r in csv.DictReader(f)}
    trich = {d["cv_id"]: d for d in doc_jsonl(FILE_TRICH_THAT)}
    nn = __import__("b7_ngu_nghia").chuan_bi({c["cv_id"]: c["van_ban"] for c in doc_cv_that()})
    loai = {k for k, v in doc_cv_loai().items() if v["chia"] == "K"}

    # Tập kiểm tra: cặp K đợt 2 (nhãn Claude đợt 2) + 78 cặp cũ (nhãn Claude đợt 1).
    nhan = json.loads(FILE_NHAN_CLAUDE_DOT2.read_text(encoding="utf-8"))
    nhan.update(json.loads(FILE_NHAN_CLAUDE.read_text(encoding="utf-8")))
    with FILE_CAP.open(encoding="utf-8") as f:
        cap = {r["cap_id"]: (r["tin_id"], r["cv_id"], r["trai_nganh"] == "1") for r in csv.DictReader(f)
               if r["chia"] == "K"}
    with FILE_GAN.open(encoding="utf-8-sig") as f:
        cap.update({r["cap_id"]: (r["tin_id"], r["cap_id"].split("|", 1)[1],
                                  r["nhom_nghe_cv_doan"] != r["nhom_nghe_tin"]) for r in csv.DictReader(f)})
    tat_ca = []
    for cid, (tid, cv_id, tn) in cap.items():
        tat_ca.append({"cap_id": cid, "tin_id": tid, "cv_id": cv_id, "trai_nganh": tn, "nhan": nhan[cid],
                       "nn": nn_cv[cv_id], **b7.dac_trung(trich[cv_id], yc[tid], seed, nn)})
    return tat_ca, loai


def cham(vong3: bool = False) -> int:
    import b7_huan_luyen as b7
    import b7_thien_lech as b7b
    from b8_danh_gia import SO_LAN_NGAU_NHIEN, ndcg_theo_tin, so_sanh_cap
    lgb = b7.nap_lightgbm()
    import numpy as np

    tat_ca, loai = tap_kiem_tra()
    if vong3:
        dong_bang = json.loads(FILE_DIEM_VONG2.read_text(encoding="utf-8"))
        if set(dong_bang["diem"]) != {d["cap_id"] for d in tat_ca}:
            print("Tập kiểm tra khác tập lúc đóng băng điểm mô hình vòng 2 — dừng.")
            return 1
    trich = {d["cv_id"]: d for d in doc_jsonl(FILE_TRICH_THAT)}

    def du_doan(file_mo_hinh, file_kq, ds):
        ten = json.loads(file_kq.read_text(encoding="utf-8"))["dac_trung"]
        m = lgb.Booster(model_file=str(file_mo_hinh))
        X = np.array([[d[k] for k in ten] for d in ds], dtype=float)
        return dict(zip((d["cap_id"] for d in ds), map(float, m.predict(X)))), ten

    kq = {"tieu_chi": {"chenh_nang": TC_CHENH_NANG, "khong_kem_cu": TC_KHONG_KEM_CU, "nam_anh": TC_NAM_ANH,
                       "cap_anh": TC_CAP_ANH, "chenh_ngon_ngu": TC_CHENH_NGON_NGU}}
    tong_hop = list(doc_jsonl(b7.FILE_DT))
    for ten_phan, dong in (("tat_ca", tat_ca), ("bo_cv_loi", [d for d in tat_ca if d["cv_id"] not in loai])):
        print(f"\n===== {ten_phan}: {len(dong)} cặp, {len({d['cv_id'] for d in dong})} CV, "
              f"{len({d['tin_id'] for d in dong})} tin =====")
        moi, ten_dt = du_doan(b7.FILE_MO_HINH, b7.FILE_KQ, dong)
        if vong3:
            cu = {d["cap_id"]: dong_bang["diem"][d["cap_id"]] for d in dong}
        else:
            cu, _ = du_doan(b7.THU_MUC / "b7_mo_hinh.vong1.txt", b7.THU_MUC / "b7_ket_qua.vong1.json", dong)
        diem = {"mo_hinh": moi, "mo_hinh_cu": cu, "cong_thuc": {d["cap_id"]: d["diem_cong_thuc"] for d in dong}}
        that = {k: ndcg_theo_tin(dong, v) for k, v in diem.items()}
        rd = random.Random(70)
        that["ngau_nhien"] = statistics.mean(ndcg_theo_tin(dong, {d["cap_id"]: rd.random() for d in dong})
                                             for _ in range(SO_LAN_NGAU_NHIEN))
        print("NDCG@20: " + ", ".join(f"{k} {v:.3f}" for k, v in that.items()))

        # Tiêu chí 1: mức nâng chuẩn hoá trên tổng hợp cùng cỡ − trên thật.
        oof = b7b.diem_ngoai_mau(lgb, np, tong_hop, ten_dt)
        th = defaultdict(lambda: {False: [], True: []})
        for d in tong_hop:
            th[d["tin_id"]][d["trai_nganh"]].append(d)
        co_cau = defaultdict(Counter)
        for d in dong:
            co_cau[d["tin_id"]][d["trai_nganh"]] += 1
        mau = {"mo_hinh": [], "ngau_nhien": []}
        for _ in range(200):
            ds = []
            for tid, cc in co_cau.items():
                for tn, n in cc.items():
                    ds += [dict(d, cap_id=f"{d['cap_id']}#{j}", _goc=d["cap_id"])
                           for j, d in enumerate(rd.sample(th[tid][tn], min(n, len(th[tid][tn]))))]
            mau["mo_hinh"].append(ndcg_theo_tin(ds, {d["cap_id"]: oof[d["_goc"]] for d in ds}))
            mau["ngau_nhien"].append(ndcg_theo_tin(ds, {d["cap_id"]: rd.random() for d in ds}))
        tong = {k: statistics.mean(v) for k, v in mau.items()}
        nang = lambda x: (x["mo_hinh"] - x["ngau_nhien"]) / (1 - x["ngau_nhien"])   # noqa: E731
        chenh = nang(tong) - nang(that)
        t1 = chenh <= TC_CHENH_NANG
        print(f"1. mức nâng tổng hợp {nang(tong):.3f} − thật {nang(that):.3f} = {chenh:+.3f} ≤ {TC_CHENH_NANG}: "
              f"{'ĐẠT' if t1 else 'KHÔNG ĐẠT'}")
        # Tiêu chí 2, 3: bootstrap theo tin.
        ss = so_sanh_cap(dong, moi, {"cong_thuc": diem["cong_thuc"], "mo_hinh_cu": cu})
        t2 = ss["cong_thuc"]["ktc95"][0] > 0
        t3 = ss["mo_hinh_cu"]["ktc95"][0] >= TC_KHONG_KEM_CU
        print(f"2. mô hình hơn công thức, KTC95 không chứa 0: {'ĐẠT' if t2 else 'KHÔNG ĐẠT'}")
        print(f"3. mô hình mới không kém mô hình cũ, cận dưới ≥ {TC_KHONG_KEM_CU}: {'ĐẠT' if t3 else 'KHÔNG ĐẠT'}")
        # Tiêu chí 4: trích được số năm trên CV tiếng Anh.
        cv_anh = sorted({d["cv_id"] for d in dong if d["nn"] == "en"})
        co_nam = sum(trich[c]["so_nam_kinh_nghiem"] is not None for c in cv_anh)
        t4 = co_nam / len(cv_anh) >= TC_NAM_ANH
        print(f"4. trích được số năm trên CV tiếng Anh {co_nam}/{len(cv_anh)} = {co_nam / len(cv_anh):.1%} "
              f"≥ {TC_NAM_ANH:.0%}: {'ĐẠT' if t4 else 'KHÔNG ĐẠT'}")
        # Tiêu chí 5: cặp cùng ngôn ngữ xếp đúng thứ tự.
        cap5 = {}
        for ten, mh in (("mo_hinh", moi), ("mo_hinh_cu", cu), ("cong_thuc", diem["cong_thuc"])):
            cap5[ten] = {
                "vi": ty_le_cap_dung(dong, mh, lambda a, b: a["nn"] == b["nn"] == "vi"),
                "en": ty_le_cap_dung(dong, mh, lambda a, b: a["nn"] == b["nn"] == "en"),
                "khac": ty_le_cap_dung(dong, mh, lambda a, b: a["nn"] != b["nn"]),
                "tat_ca": ty_le_cap_dung(dong, mh, lambda a, b: True)}
            print(f"   cặp xếp đúng ({ten}): " + ", ".join(f"{k} {v[0]:.1%} (n {v[1]})" for k, v in cap5[ten].items()))
        en, vi = cap5["mo_hinh"]["en"][0], cap5["mo_hinh"]["vi"][0]
        t5 = en >= TC_CAP_ANH and vi - en <= TC_CHENH_NGON_NGU
        print(f"5. cặp cùng tiếng Anh {en:.1%} ≥ {TC_CAP_ANH:.0%} và Việt − Anh {vi - en:+.1%} ≤ "
              f"{TC_CHENH_NGON_NGU:.0%}: {'ĐẠT' if t5 else 'KHÔNG ĐẠT'}")
        theo_nn = {n: {k: ndcg_theo_tin([d for d in dong if d["nn"] == n], v) for k, v in diem.items()}
                   for n in ("vi", "en")}
        print("   NDCG theo ngôn ngữ CV (chỉ CV cùng ngôn ngữ trong tin): " + "; ".join(
            f"{n}: " + ", ".join(f"{k} {x:.3f}" for k, x in v.items()) for n, v in theo_nn.items()))
        kq[ten_phan] = {"so_cap": len(dong), "so_cv": len({d["cv_id"] for d in dong}),
                        "so_tin": len({d["tin_id"] for d in dong}), "ndcg": that, "ndcg_tong_hop": tong,
                        "chenh_nang": chenh, "so_sanh": ss, "nam_anh": [co_nam, len(cv_anh)],
                        "cap_dung": cap5, "ndcg_theo_ngon_ngu": theo_nn,
                        "dat": {"1": t1, "2": t2, "3": t3, "4": t4, "5": t5}}
    if not vong3:
        FILE_KQ_33.write_text(json.dumps(kq, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"\n→ {FILE_KQ_33.relative_to(GOC)}  (tiêu chí 6: chạy b7_thien_lech.py)")
        return 0

    # Vòng 3: tiêu chí 1–5 đạt khi đạt ở cả hai cột; tiêu chí 6 từ b7_thien_lech.json của cùng mô hình.
    ket_luan = {i: kq["tat_ca"]["dat"][i] and kq["bo_cv_loi"]["dat"][i] for i in "12345"}
    file_tl = b7b.FILE_KQ
    tl = json.loads(file_tl.read_text(encoding="utf-8")) if file_tl.exists() else {}
    sha = __import__("hashlib").sha256(b7.FILE_MO_HINH.read_bytes()).hexdigest()
    if tl.get("sha256_mo_hinh") == sha and tl.get("tang_cong") == "cung_so_nam_that":
        ket_luan["6"] = all(v["dat"] for v in tl["cong"].values())
    else:
        ket_luan["6"] = None
        print("\nTiêu chí 6: b7_thien_lech.json chưa đo trên mô hình này — chạy b7_thien_lech.py rồi chấm lại.")
    print("\n===== Kết luận vòng 3 (mục 4b: tiêu chí 1–5 đạt khi đạt cả hai cột) =====")
    for i, v in ket_luan.items():
        print(f"  {i}. {'ĐẠT' if v else 'CHƯA ĐO' if v is None else 'KHÔNG ĐẠT'}"
              + (f"  (mọi CV {'đạt' if kq['tat_ca']['dat'][i] else 'trượt'}, bỏ CV lỗi "
                 f"{'đạt' if kq['bo_cv_loi']['dat'][i] else 'trượt'})" if i != "6" else ""))
    so_dat = sum(bool(v) for v in ket_luan.values())
    print(f"  → {so_dat}/6 tiêu chí. " + ("Đề xuất mô hình lên cột chính." if so_dat == 6 else
                                         "Công thức vẫn là cột chính, mô hình chạy song song làm gợi ý."))
    kq.update({"ket_luan": ket_luan, "sha256_mo_hinh": sha, "mo_hinh_cu": FILE_DIEM_VONG2.name})
    FILE_KQ_V3.write_text(json.dumps(kq, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n→ {FILE_KQ_V3.relative_to(GOC)}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--chuan-bi", action="store_true")
    ap.add_argument("--gan-14b", action="store_true")
    ap.add_argument("--goi-claude", action="store_true")
    ap.add_argument("--nhap-claude", metavar="FILE")
    ap.add_argument("--cham", action="store_true")
    ap.add_argument("--cham-vong3", action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(line_buffering=True)
    if a.chuan_bi:
        return chuan_bi_dot2()
    if a.gan_14b:
        return gan_14b()
    if a.goi_claude:
        return goi_claude()
    if a.nhap_claude:
        return nhap_claude(a.nhap_claude)
    if a.cham:
        return cham()
    if a.cham_vong3:
        return cham(vong3=True)
    ap.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
