#!/usr/bin/env python3
"""Vòng 4 — CV thật mới (``E:\\cv_that\\cv_eng``) + nhãn người, theo mục 4c của ``docs/ke-hoach-cai-tien-mo-hinh.md``.

Dữ liệu ở ``data/cv_that_v4/`` (quyền 700), tách khỏi ``data/cv_that/`` của vòng 1–3. Trước khi chạy:
``b8_ocr.py --thu-muc /mnt/e/cv_that/cv_eng --ra data/cv_that_v4`` rồi ``b8_trung_gop.py … --tien-to v4``
(đề xuất → người dùng soát → ``--ap-dung``).

``--chuan-bi [--toi-da N]``
    Trích xuất mọi CV v4, đoán nhóm nghề, chia **K4** 60% (kiểm tra, nhãn người) / **H4** 40% (huấn luyện,
    nhãn ``qwen3:14b``) — hạt giống cố định, phân tầng theo nhóm nghề đoán, chia **trước** khi ai đọc nội
    dung. Đánh dấu tự động CV lỗi (dấu CV mẫu, chữ OCR quá ít) vào ``cv_loi_v4.csv`` — cột ``loai`` có thể
    bổ sung tay, nhưng chỉ **trước** khi có nhãn người. Ghép cặp: mỗi nhóm nghề có CV trong phần chia lấy
    ``SO_TIN`` tin, mỗi tin ghép mọi CV cùng nhóm + ``SO_TRAI_NGANH`` CV khác nhóm; ``SO_TIN`` lớn nhất để số
    cặp K4 ≤ ``--toi-da`` (mặc định 200; mục 4c cho tối đa 450) — chọn **chỉ theo số đếm**. Ghi ``b8_chia_v4.csv``, ``b8_cap_v4.csv``.

``--gan-14b``
    Gán ``qwen3:14b`` đọc toàn văn đã che (đúng bộ gán của dữ liệu huấn luyện) cho cặp **H4**. Chạy tiếp được
    khi bị ngắt. Ghi ``b8_nhan_14b_v4.jsonl``. Không gán cặp K4 (nhãn K4 là nhãn người).

``--goi``
    Mã hoá cặp K4 (``T01…`` / ``C001…``, xáo thứ tự, bảng mã ``ma_v4.json``) và dựng hai gói gán **mù** — không
    nhóm nghề, không điểm, không nhãn khác:
    ``trang_gan_nhan_v4.html`` cho hai người (mở bằng trình duyệt, tự lưu trong trình duyệt, xuất CSV) và
    ``goi_claude_v4.md`` cho Claude (chỉ để đo Claude khớp người tới đâu). Trang chứa CV đã che — **không đăng
    lên mạng**, chỉ gửi trực tiếp cho hai người gán.

``--nhap-nguoi A.csv B.csv``
    Đọc CSV xuất từ trang, đối mã, kiểm đủ cặp, tính kappa trọng số bậc hai → ``b8_nhan_nguoi_v4.json``
    (mỗi cặp: nhãn từng người + trung bình). Một tệp thì không có kappa.

``--nhap-claude FILE``
    Nhãn Claude (mỗi dòng ``C001 T05 3``) → ``b8_nhan_claude_v4.json``.

``--cham``
    Chấm **một lần** trên K4 theo mục 4c: nhãn kiểm tra = nhãn người (trung bình hai người); mô hình mới
    ``b7_mo_hinh.vong4.txt`` (``b7_huan_luyen.py --vong4``), mô hình hiện tại = ``cham-diem-v3`` (``b7_mo_hinh.vong3.txt``,
    kiểm sha256 ``300eef73…``; bộ đồ hiện tại có trước lúc học v3 nên chạy được với đặc trưng hiện tại), công thức,
    ngẫu nhiên. Hai cột: mọi CV và bỏ CV trong ``cv_loi_v4.csv``; tiêu chí 1–5 đạt khi đạt cả hai cột; tiêu chí 6 đọc
    ``b7_thien_lech.vong4.json`` (``b7_thien_lech.py --vong4``, phải cùng sha256 mô hình). Kèm độ khớp nhãn Claude ↔
    người (chỉ để đo). Ghi ``b8_ket_qua_vong4.json``; có tệp rồi thì từ chối chạy lại.
    ``--cham --thu`` chạy thử đường đi bằng **nhãn ngẫu nhiên** (không phải nhãn người, không nhìn kết quả thật),
    ghi ``b8_ket_qua_vong4.thu.json``.

Không in nội dung CV, chỉ in số đếm.

    .venv/bin/python tools/du_lieu_local/b8_vong4.py --chuan-bi [--toi-da 200]
    .venv/bin/python tools/du_lieu_local/b8_vong4.py --gan-14b
    .venv/bin/python tools/du_lieu_local/b8_vong4.py --goi
    .venv/bin/python tools/du_lieu_local/b8_vong4.py --nhap-nguoi nguoi1.csv nguoi2.csv
    .venv/bin/python tools/du_lieu_local/b8_vong4.py --nhap-claude nhan.txt
    .venv/bin/python tools/du_lieu_local/b7_huan_luyen.py --vong4 && .venv/bin/python tools/du_lieu_local/b7_thien_lech.py --vong4
    .venv/bin/python tools/du_lieu_local/b8_vong4.py --cham
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import re
import statistics
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

from b2_tu_dien import FILE_CSV, GOC, doc_jsonl
from b5_trich_xuat import BoTrichXuat, doc_tu_dien_csv
from b8_danh_gia import chuan_bi, doan_nhom

THU_MUC = GOC / "data" / "cv_that_v4"
FILE_OCR = THU_MUC / "b8_ocr.jsonl"
FILE_GOP = THU_MUC / "gop_trang.csv"
FILE_TRUNG = THU_MUC / "trung.csv"
FILE_TRICH = THU_MUC / "b8_trich_xuat.jsonl"
FILE_CHIA = THU_MUC / "b8_chia_v4.csv"
FILE_CAP = THU_MUC / "b8_cap_v4.csv"
FILE_LOI = THU_MUC / "cv_loi_v4.csv"
FILE_NHAN_14B = THU_MUC / "b8_nhan_14b_v4.jsonl"
FILE_MA = THU_MUC / "ma_v4.json"
FILE_TRANG = THU_MUC / "trang_gan_nhan_v4.html"
FILE_GOI_CLAUDE = THU_MUC / "goi_claude_v4.md"
FILE_NHAN_NGUOI = THU_MUC / "b8_nhan_nguoi_v4.json"
FILE_NHAN_CLAUDE = THU_MUC / "b8_nhan_claude_v4.json"
MO_HINH_GAN = "qwen3:14b"
KAPPA_TOI_THIEU = 0.4
FILE_KQ = THU_MUC / "b8_ket_qua_vong4.json"
SHA_V3 = "300eef73f82c36ff55028f56b60df7e02ef361a428716c1e430d18b023807caa"   # cham-diem-v3 (backend/mo_hinh)
K4_NHO = 20                 # K4 ít hơn: ghi "cỡ mẫu nhỏ" ở tiêu chí 4, 5
_URL = re.compile(r"\b(?:https?://|www\.)\S+|\b(?:linkedin|facebook|fb|github)\.com/\S*", re.I)
# Mục 4c — chốt trước khi đọc CV mới.
TI_LE_K = 0.6
HAT = 74
TOI_DA_CAP = 200          # người dùng chọn 2026-11-28 (mục 4c cho tối đa 450): ~2–3 giờ mỗi người gán
SO_TRAI_NGANH = 2
SO_KY_TU_TOI_THIEU = 400     # ít hơn: OCR hỏng / ảnh không đủ một CV — đánh dấu lỗi tự động


def doc_cv_v4() -> list[dict]:
    """CV v4 đã gộp trang. Bắt buộc có ``gop_trang.csv`` (mã ``v4-…`` do người dùng duyệt)."""
    if not FILE_GOP.exists():
        raise SystemExit(f"Chưa có {FILE_GOP.relative_to(GOC)} — chạy b8_trung_gop.py --ap-dung trước.")
    with FILE_GOP.open(encoding="utf-8") as f:
        gop = {r["anh"]: r["cv_id"] for r in csv.DictReader(f)}
    trung = set()
    if FILE_TRUNG.exists():
        with FILE_TRUNG.open(encoding="utf-8") as f:
            trung = {r["anh"] for r in csv.DictReader(f)}
    theo_cv = defaultdict(list)
    for d in sorted(doc_jsonl(FILE_OCR), key=lambda d: d["anh"]):
        if d["anh"] in trung or d["anh"] not in gop or d["khong_phai_cv"] or not d["van_ban"].strip():
            continue
        theo_cv[gop[d["anh"]]].append(d)
    # Thứ tự trang trong một CV: theo thứ tự trong gop_trang.csv (đã xếp theo thứ tự tải lên).
    thu_tu = {a: i for i, a in enumerate(gop)}
    return [{"cv_id": k, "anh": [d["anh"] for d in sorted(v, key=lambda d: thu_tu[d["anh"]])],
             "van_ban": "\n\n".join(d["van_ban"] for d in sorted(v, key=lambda d: thu_tu[d["anh"]])),
             "co_dau_mau": any(d["co_dau_mau"] for d in v)} for k, v in sorted(theo_cv.items())]


def so_cap(so_tin: int, phan: list[dict], nhom_nghe: list[str]) -> int:
    n = 0
    for nhom in nhom_nghe:
        cung = sum(c["nhom"] == nhom for c in phan)
        if cung:
            n += so_tin * (cung + min(SO_TRAI_NGANH, len(phan) - cung))
    return n


def chuan_bi_v4(toi_da: int) -> int:
    bo = BoTrichXuat(doc_tu_dien_csv(FILE_CSV))
    _, _, tin, _, kn_nhom, so_tin_nhom = chuan_bi()
    cv = doc_cv_v4()
    with FILE_TRICH.open("w", encoding="utf-8") as f:
        for c in cv:
            tx = c["tx"] = bo.trich(c["van_ban"]).dict()
            c["nhom"], c["diem_nhom"] = doan_nhom(tx["ky_nang"], kn_nhom, so_tin_nhom)
            f.write(json.dumps({"cv_id": c["cv_id"], "anh": c["anh"], "nhom_nghe_doan": c["nhom"],
                                "diem_nhom": c["diem_nhom"], "co_dau_mau": c["co_dau_mau"], **tx},
                               ensure_ascii=False) + "\n")
    FILE_TRICH.chmod(0o600)

    # Chia K4 / H4, phân tầng theo nhóm nghề đoán (toàn CV tiếng Anh nên không tầng theo ngôn ngữ).
    rd = random.Random(HAT)
    tang = defaultdict(list)
    for c in cv:
        tang[c["nhom"]].append(c)
    for k in sorted(tang):
        ds = sorted(tang[k], key=lambda c: c["cv_id"])
        rd.shuffle(ds)
        n_k = round(len(ds) * TI_LE_K + rd.random() - 0.5)   # tầng lẻ: làm tròn ngẫu nhiên
        for i, c in enumerate(ds):
            c["chia"] = "K" if i < n_k else "H"
    with FILE_CHIA.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["cv_id", "chia", "nhom_nghe_doan", "so_trang"])
        w.writerows((c["cv_id"], c["chia"], c["nhom"], len(c["anh"])) for c in cv)

    # CV lỗi đánh dấu tự động — trước nhãn người. Không đè dòng đã thêm tay.
    loi = {}
    if FILE_LOI.exists():
        with FILE_LOI.open(encoding="utf-8") as f:
            loi = {r["cv_id"]: r for r in csv.DictReader(f)}
    for c in cv:
        if c["cv_id"] in loi:
            continue
        ly_do = [x for x, co in (("cv_mau", c["co_dau_mau"]),
                                 ("ocr_it_chu", len(c["van_ban"]) < SO_KY_TU_TOI_THIEU)) if co]
        if ly_do:
            loi[c["cv_id"]] = {"cv_id": c["cv_id"], "chia": c["chia"], "loai": "+".join(ly_do),
                               "ghi_chu": "tự động (--chuan-bi)"}
    with FILE_LOI.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["cv_id", "chia", "loai", "ghi_chu"])
        w.writeheader()
        w.writerows(sorted(loi.values(), key=lambda r: r["cv_id"]))

    # Ghép cặp. SO_TIN chọn chỉ theo số đếm để cặp K4 ≤ toi_da; H4 dùng cùng SO_TIN.
    nhom_nghe = sorted({t["nhom_nghe"] for t in tin.values()})
    phan = {p: [c for c in cv if c["chia"] == p] for p in ("K", "H")}
    so_tin = max((s for s in range(1, 17) if so_cap(s, phan["K"], nhom_nghe) <= toi_da), default=1)
    dong = []
    for nhom in nhom_nghe:
        ds_tin = sorted(rd.sample(sorted(i for i, t in tin.items() if t["nhom_nghe"] == nhom), so_tin))
        for p in ("K", "H"):
            cung = [c for c in phan[p] if c["nhom"] == nhom]
            khac = [c for c in phan[p] if c["nhom"] != nhom]
            if not cung:
                continue
            for tid in ds_tin:
                for c in cung + rd.sample(khac, min(SO_TRAI_NGANH, len(khac))):
                    dong.append({"cap_id": f"{tid}|{c['cv_id']}", "tin_id": tid, "cv_id": c["cv_id"], "chia": p,
                                 "nhom_nghe_tin": nhom, "nhom_nghe_cv_doan": c["nhom"],
                                 "trai_nganh": int(c["nhom"] != nhom)})
    with FILE_CAP.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(dong[0]))
        w.writeheader()
        w.writerows(dong)
    for p in (FILE_CHIA, FILE_CAP, FILE_LOI):
        p.chmod(0o600)

    chia = Counter(c["chia"] for c in cv)
    print(f"{len(cv)} CV v4 · K4 {chia['K']} · H4 {chia['H']}")
    print("Nhóm nghề đoán: " + ", ".join(f"{k} {v}" for k, v in Counter(c["nhom"] for c in cv).most_common()))
    print("K4 theo nhóm: " + ", ".join(f"{k} {v}" for k, v in Counter(c["nhom"] for c in phan["K"]).most_common()))
    print(f"Không trích được số năm: {sum(c['tx']['so_nam_kinh_nghiem'] is None for c in cv)}/{len(cv)}")
    print(f"CV lỗi (tự động + tay): {len(loi)} — " + ", ".join(
        f"{k} {v}" for k, v in Counter((r['chia'], r['loai']) for r in loi.values()).items()))
    pc = Counter(d["chia"] for d in dong)
    print(f"SO_TIN = {so_tin} (cặp K4 ≤ {toi_da}) → cặp K4 {pc['K']}, H4 {pc['H']}, "
          f"{len({d['tin_id'] for d in dong})} tin → {FILE_CAP.relative_to(GOC)}")
    return 0


def doc_cap(chia: str) -> list[dict]:
    with FILE_CAP.open(encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r["chia"] == chia]


def gan_14b() -> int:
    from b6_chan_doan_toan_van import gan

    _, _, tin, _, _, _ = chuan_bi()
    van_ban = {c["cv_id"]: c["van_ban"] for c in doc_cv_v4()}
    import urllib.request
    try:  # Ollama chưa lên (vừa khởi động máy) thì dừng, đừng ghi cả loạt cặp "hỏng"
        urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=10).read()
    except OSError as e:
        print(f"Không gọi được Ollama ({e}) — bật Ollama rồi chạy lại; tiến độ cũ vẫn giữ.")
        return 2
    cap = doc_cap("H")
    # Chạy tiếp được (tắt máy giữa chừng): mỗi cặp ghi + flush ngay khi xong. Cặp hỏng (bac null) gán lại.
    cu = [d for d in doc_jsonl(FILE_NHAN_14B) if d["bac"] is not None] if FILE_NHAN_14B.exists() else []
    if FILE_NHAN_14B.exists() and len(cu) != sum(1 for _ in doc_jsonl(FILE_NHAN_14B)):
        FILE_NHAN_14B.write_text("".join(json.dumps(d, ensure_ascii=False) + "\n" for d in cu), encoding="utf-8")
    da_co = {d["cap_id"] for d in cu}
    viec = [r for r in cap if r["cap_id"] not in da_co]
    print(f"Gán {MO_HINH_GAN} đọc toàn văn (H4): {len(cap)} cặp, đã có {len(da_co)}, còn {len(viec)}", flush=True)
    t0 = time.time()
    hong_lien = 0
    with FILE_NHAN_14B.open("a", encoding="utf-8") as f:
        for i, r in enumerate(viec, 1):
            bac = gan(tin[r["tin_id"]], van_ban[r["cv_id"]], MO_HINH_GAN)
            hong_lien = hong_lien + 1 if bac is None else 0
            if hong_lien >= 3:
                print("3 cặp hỏng liên tiếp — Ollama có vấn đề, dừng (cặp hỏng sẽ gán lại lần sau).")
                return 1
            f.write(json.dumps({"cap_id": r["cap_id"], "tin_id": r["tin_id"], "cv_id": r["cv_id"],
                                "mo_hinh": MO_HINH_GAN, "bac": bac}, ensure_ascii=False) + "\n")
            f.flush()
            if i % 5 == 0 or i == len(viec):
                tb = (time.time() - t0) / i
                print(f"  [{len(da_co) + i}/{len(cap)}] {tb:.0f} s/cặp, còn ~{tb * (len(viec) - i) / 60:.0f} phút",
                      flush=True)
    FILE_NHAN_14B.chmod(0o600)
    nhan = list(doc_jsonl(FILE_NHAN_14B))
    so_hong = sum(d["bac"] is None for d in nhan)
    print(f"Xong: {len(nhan)} cặp, hỏng {so_hong}; phân bố "
          + ", ".join(f"{k}: {v}" for k, v in sorted(Counter(d["bac"] for d in nhan if d["bac"] is not None).items())))
    return 0 if len(nhan) == len(cap) and so_hong == 0 else 1  # chưa đủ thì đừng cho huấn luyện chạy tiếp


THANG_NGUOI = """Đọc tin trước, rồi đọc CV. Tự xác định 3–8 kỹ năng / kiến thức CỐT LÕI mà tin đòi hỏi (lấy từ yêu cầu;
bỏ kỹ năng mềm chung chung như giao tiếp, làm việc nhóm). Đếm xem CV thể hiện được bao nhiêu mục (cùng tên, hoặc rõ
ràng tương đương — ví dụ Golang = Go, MISA = phần mềm kế toán).

4 — có từ 3/4 số mục cốt lõi trở lên VÀ đủ số năm kinh nghiệm tin yêu cầu.
3 — có từ 1/2 số mục (hoặc từ 3/4 nhưng thiếu / không rõ số năm kinh nghiệm).
2 — có từ 1/4 đến dưới 1/2.
1 — dưới 1/4, hoặc không có mục nào nhưng cùng lĩnh vực nghề.
0 — không có mục nào và khác lĩnh vực nghề (trái ngành).

Chỉ dựa trên chữ trong CV và tin; điều CV không ghi coi như chưa có, không suy đoán thêm. Không xét tuổi, giới tính,
quê quán, ảnh, tên trường. CV viết tiếng Anh, tin viết tiếng Việt — không cộng / trừ vì ngôn ngữ.
Chấm độc lập: không bàn với người gán còn lại, không xem nhãn của họ."""


def ma_hoa() -> dict:
    """Bảng mã cố định (tạo một lần): cùng mã cho trang người gán và gói Claude."""
    if FILE_MA.exists():
        return json.loads(FILE_MA.read_text(encoding="utf-8"))
    cap = doc_cap("K")
    rd = random.Random(HAT + 1)   # xáo để mã không lộ nhóm nghề / thứ tự cv_id
    ds_tin, ds_cv = sorted({r["tin_id"] for r in cap}), sorted({r["cv_id"] for r in cap})
    rd.shuffle(ds_tin)
    rd.shuffle(ds_cv)
    ma = {"tin": {f"T{i:02d}": t for i, t in enumerate(ds_tin, 1)},
          "cv": {f"C{i:03d}": c for i, c in enumerate(ds_cv, 1)}}
    FILE_MA.write_text(json.dumps(ma, ensure_ascii=False, indent=0), encoding="utf-8")
    FILE_MA.chmod(0o600)
    return ma


def goi() -> int:
    from b6_gan_nhan import mo_ta_vi_tri
    from b6_chan_doan_toan_van import HE_THONG_TV

    _, _, tin, _, _, _ = chuan_bi()
    van_ban = {c["cv_id"]: _URL.sub("[LIÊN KẾT]", c["van_ban"]) for c in doc_cv_v4()}
    cap = doc_cap("K")
    ma = ma_hoa()
    tin_ma = {v: k for k, v in ma["tin"].items()}
    cv_ma = {v: k for k, v in ma["cv"].items()}
    theo_cv = defaultdict(list)
    for r in cap:
        theo_cv[cv_ma[r["cv_id"]]].append(tin_ma[r["tin_id"]])
    du_lieu = {"thang": THANG_NGUOI, "so_cap": len(cap),
               "tin": {m: mo_ta_vi_tri(tin[t]) for m, t in sorted(ma["tin"].items())},
               "cv": [{"ma": m, "van_ban": van_ban[ma["cv"][m]], "tin": sorted(theo_cv[m])} for m in sorted(theo_cv)]}
    trang = (Path(__file__).with_name("b8_trang_gan_nhan.html").read_text(encoding="utf-8")
             .replace("/*DU_LIEU*/null", json.dumps(du_lieu, ensure_ascii=False).replace("</", "<\\/")))
    FILE_TRANG.write_text(trang, encoding="utf-8")

    phan = ["# Gói gán mù vòng 4 — K4 (chỉ để đo Claude khớp người, không làm nhãn kiểm tra)", "",
            "Thang bậc (giống bộ gán qwen3:14b đọc toàn văn):", "", HE_THONG_TV, "",
            "Ghi nhãn mỗi dòng: `C001 T05 3`.", "", "## Tin tuyển dụng", ""]
    for m, t in sorted(du_lieu["tin"].items()):
        phan += [f"######## {m} ########", t, ""]
    phan += ["## CV", ""]
    for c in du_lieu["cv"]:
        phan += [f"==== {c['ma']} — chấm với: {' '.join(c['tin'])} ====", c["van_ban"], ""]
    FILE_GOI_CLAUDE.write_text("\n".join(phan), encoding="utf-8")
    for p in (FILE_TRANG, FILE_GOI_CLAUDE):
        p.chmod(0o600)
    print(f"{len(cap)} cặp K4, {len(ma['tin'])} tin, {len(theo_cv)} CV → {FILE_TRANG.relative_to(GOC)} "
          f"({FILE_TRANG.stat().st_size // 1024} KB), {FILE_GOI_CLAUDE.relative_to(GOC)}")
    return 0


def doi_ma(cap_k: set[str]) -> dict:
    ma = json.loads(FILE_MA.read_text(encoding="utf-8"))
    return {f"{mc}|{mt}": f"{t}|{c}" for mc, c in ma["cv"].items() for mt, t in ma["tin"].items()
            if f"{t}|{c}" in cap_k}


def nhap_nguoi(tep: list[str]) -> int:
    from b6_gan_nhan import kappa_trong_so

    cap_k = {r["cap_id"] for r in doc_cap("K")}
    doi = doi_ma(cap_k)
    nguoi = {}
    for duong_dan in tep:
        with open(duong_dan, encoding="utf-8-sig") as f:
            dong = list(csv.DictReader(f))
        ten = {r["nguoi"].strip() for r in dong}
        if len(ten) != 1:
            print(f"{duong_dan}: phải đúng một người gán, thấy {len(ten)}")
            return 1
        ten = ten.pop()
        nhan = {}
        for r in dong:
            k = f"{r['ma_cv'].strip()}|{r['ma_tin'].strip()}"
            if k not in doi or r["bac"].strip() not in "01234" or not r["bac"].strip():
                print(f"{duong_dan}: dòng sai {k} {r['bac']!r}")
                return 1
            nhan[doi[k]] = int(r["bac"])
        thieu = cap_k - nhan.keys()
        print(f"{ten}: {len(nhan)}/{len(cap_k)} cặp; phân bố "
              + ", ".join(f"{b}: {n}" for b, n in sorted(Counter(nhan.values()).items())))
        if thieu:
            print(f"  thiếu {len(thieu)} cặp — chưa ghi.")
            return 1
        if ten in nguoi:
            print(f"Trùng tên người gán {ten!r}")
            return 1
        nguoi[ten] = nhan
    ds = sorted(nguoi)
    kq = {"nguoi": ds, "cap": {c: {"nhan": [nguoi[n][c] for n in ds],
                                   "trung_binh": statistics.mean(nguoi[n][c] for n in ds)} for c in sorted(cap_k)}}
    if len(ds) == 2:
        x = [nguoi[ds[0]][c] for c in sorted(cap_k)]
        y = [nguoi[ds[1]][c] for c in sorted(cap_k)]
        kq["kappa"] = round(kappa_trong_so(x, y), 3)
        kq["khop_dung"] = round(sum(a == b for a, b in zip(x, y)) / len(x), 3)
        kq["lech_qua_1"] = sum(abs(a - b) > 1 for a, b in zip(x, y))
        kq["du_nhat_quan"] = kq["kappa"] >= KAPPA_TOI_THIEU
        print(f"Kappa trọng số bậc hai = {kq['kappa']}, khớp đúng {kq['khop_dung']:.0%}, lệch > 1 bậc "
              f"{kq['lech_qua_1']} cặp" + ("" if kq["du_nhat_quan"] else
                                           " — NHÃN NGƯỜI KHÔNG ĐỦ NHẤT QUÁN ĐỂ KẾT LUẬN (mục 4c)"))
    FILE_NHAN_NGUOI.write_text(json.dumps(kq, ensure_ascii=False, indent=0), encoding="utf-8")
    FILE_NHAN_NGUOI.chmod(0o600)
    print(f"→ {FILE_NHAN_NGUOI.relative_to(GOC)}")
    return 0


def nhap_claude(duong_dan: str) -> int:
    cap_k = {r["cap_id"] for r in doc_cap("K")}
    doi = doi_ma(cap_k)
    nhan = {}
    for i, dong in enumerate(open(duong_dan, encoding="utf-8"), 1):
        m = re.fullmatch(r"\s*(C\d{3})\s+(T\d{2})\s+([0-4])\s*(?:#.*)?", dong.rstrip("\n"))
        if not m:
            if dong.strip() and not dong.lstrip().startswith("#"):
                print(f"Dòng {i} sai dạng: {dong.strip()[:40]}")
                return 1
            continue
        k = f"{m[1]}|{m[2]}"
        if k not in doi:
            print(f"Dòng {i}: {m[1]} {m[2]} không phải cặp cần chấm")
            return 1
        nhan[doi[k]] = int(m[3])
    print(f"{len(nhan)}/{len(cap_k)} cặp; phân bố " + ", ".join(f"{k}: {v}" for k, v in sorted(Counter(nhan.values()).items())))
    if cap_k - nhan.keys():
        print(f"Thiếu {len(cap_k - nhan.keys())} cặp — chưa ghi.")
        return 1
    FILE_NHAN_CLAUDE.write_text(json.dumps(nhan, ensure_ascii=False, indent=0), encoding="utf-8")
    FILE_NHAN_CLAUDE.chmod(0o600)
    print(f"→ {FILE_NHAN_CLAUDE.relative_to(GOC)}")
    return 0


def cham(thu: bool) -> int:
    import hashlib
    import b7_huan_luyen as b7
    import b7_thien_lech as b7b
    from b6_gan_nhan import kappa_trong_so
    from b7_ngu_nghia import chuan_bi as chuan_bi_nn
    from b8_danh_gia import SO_LAN_NGAU_NHIEN, ndcg_theo_tin, so_sanh_cap
    from b8_mo_rong import (TC_CAP_ANH, TC_CHENH_NANG, TC_CHENH_NGON_NGU, TC_KHONG_KEM_CU, TC_NAM_ANH,
                            ty_le_cap_dung)

    file_kq = FILE_KQ.with_name(FILE_KQ.stem + ".thu.json") if thu else FILE_KQ
    if file_kq.exists() and not thu:
        print(f"{file_kq.relative_to(GOC)} đã có — mục 4c: chấm MỘT lần. Không chạy lại.")
        return 1
    f_moi, f_kq_moi = (b7.THU_MUC / f"b7_{x}.vong4{d}" for x, d in (("mo_hinh", ".txt"), ("ket_qua", ".json")))
    f_cu, f_kq_cu = b7.THU_MUC / "b7_mo_hinh.vong3.txt", b7.THU_MUC / "b7_ket_qua.vong3.json"
    f_tl = b7.THU_MUC / "b7_thien_lech.vong4.json"
    if hashlib.sha256(f_cu.read_bytes()).hexdigest() != SHA_V3:
        print(f"{f_cu.name} không phải cham-diem-v3 (sha256 khác) — dừng.")
        return 1
    if not f_moi.exists():
        if not thu:
            print(f"Chưa có {f_moi.name} — chạy b7_huan_luyen.py --vong4 trước.")
            return 1
        print(f"(thử) chưa có {f_moi.name} — dùng tạm mô hình v3 làm 'mô hình mới' để chạy đường đi.")
        f_moi, f_kq_moi = f_cu, f_kq_cu

    cap = doc_cap("K")
    if thu:
        rd0 = random.Random(1)
        nhan = {r["cap_id"]: rd0.choice([0, 0, 1, 2, 3, 4]) for r in cap}
        nguoi = None
    else:
        if not FILE_NHAN_NGUOI.exists():
            print("Chưa có nhãn người — chạy --nhap-nguoi trước.")
            return 1
        nguoi = json.loads(FILE_NHAN_NGUOI.read_text(encoding="utf-8"))
        nhan = {c: v["trung_binh"] for c, v in nguoi["cap"].items()}
    if set(nhan) != {r["cap_id"] for r in cap}:
        print("Nhãn không khớp tập cặp K4 — dừng.")
        return 1

    lgb = b7.nap_lightgbm()
    import numpy as np
    _, seed, _, yc, _, _ = chuan_bi()
    trich = {d["cv_id"]: d for d in doc_jsonl(FILE_TRICH)}
    nn = chuan_bi_nn({c["cv_id"]: c["van_ban"] for c in doc_cv_v4()})
    loi = set()
    if FILE_LOI.exists():
        with FILE_LOI.open(encoding="utf-8") as f:
            loi = {r["cv_id"] for r in csv.DictReader(f) if r["chia"] == "K"}
    tat_ca = [{"cap_id": r["cap_id"], "tin_id": r["tin_id"], "cv_id": r["cv_id"], "trai_nganh": r["trai_nganh"] == "1",
               "nhan": nhan[r["cap_id"]], "nn": "en", **b7.dac_trung(trich[r["cv_id"]], yc[r["tin_id"]], seed, nn)}
              for r in cap]

    def du_doan(file_mo_hinh, file_kq, ds):
        ten = json.loads(file_kq.read_text(encoding="utf-8"))["dac_trung"]
        m = lgb.Booster(model_file=str(file_mo_hinh))
        X = np.array([[d[k] for k in ten] for d in ds], dtype=float)
        return dict(zip((d["cap_id"] for d in ds), map(float, m.predict(X)))), ten

    kq = {"thu_nhan_ngau_nhien": thu, "tieu_chi": {"chenh_nang": TC_CHENH_NANG, "khong_kem_cu": TC_KHONG_KEM_CU,
                                                    "nam_anh": TC_NAM_ANH, "cap_anh": TC_CAP_ANH},
          "sha256_mo_hinh": hashlib.sha256(f_moi.read_bytes()).hexdigest(), "mo_hinh_cu": "cham-diem-v3",
          "so_cv_k4": len({d["cv_id"] for d in tat_ca}), "cv_loi": sorted(loi)}
    if nguoi:
        kq["nguoi_gan"] = {k: nguoi.get(k) for k in ("nguoi", "kappa", "khop_dung", "lech_qua_1", "du_nhat_quan")}
    tong_hop = list(doc_jsonl(b7.FILE_DT))
    for ten_phan, dong in (("tat_ca", tat_ca), ("bo_cv_loi", [d for d in tat_ca if d["cv_id"] not in loi])):
        print(f"\n===== {ten_phan}: {len(dong)} cặp, {len({d['cv_id'] for d in dong})} CV, "
              f"{len({d['tin_id'] for d in dong})} tin =====")
        moi, ten_dt = du_doan(f_moi, f_kq_moi, dong)
        cu, _ = du_doan(f_cu, f_kq_cu, dong)
        diem = {"mo_hinh": moi, "mo_hinh_cu": cu, "cong_thuc": {d["cap_id"]: d["diem_cong_thuc"] for d in dong}}
        that = {k: ndcg_theo_tin(dong, v) for k, v in diem.items()}
        rd = random.Random(70)
        that["ngau_nhien"] = statistics.mean(ndcg_theo_tin(dong, {d["cap_id"]: rd.random() for d in dong})
                                             for _ in range(SO_LAN_NGAU_NHIEN))
        print("NDCG@20: " + ", ".join(f"{k} {v:.3f}" for k, v in that.items()))

        # Tiêu chí 1: mức nâng chuẩn hoá trên tổng hợp cùng cỡ (ngoài mẫu) − trên K4.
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
        print(f"1. mức nâng tổng hợp {nang(tong):.3f} − K4 {nang(that):.3f} = {chenh:+.3f} ≤ {TC_CHENH_NANG}: "
              f"{'ĐẠT' if t1 else 'KHÔNG ĐẠT'}")
        ss = so_sanh_cap(dong, moi, {"cong_thuc": diem["cong_thuc"], "mo_hinh_cu": cu})
        t2 = ss["cong_thuc"]["ktc95"][0] > 0
        t3 = ss["mo_hinh_cu"]["ktc95"][0] >= TC_KHONG_KEM_CU
        print(f"2. mô hình hơn công thức, KTC95 không chứa 0: {'ĐẠT' if t2 else 'KHÔNG ĐẠT'}")
        print(f"3. mô hình vòng 4 không kém cham-diem-v3, cận dưới ≥ {TC_KHONG_KEM_CU}: {'ĐẠT' if t3 else 'KHÔNG ĐẠT'}")
        ds_cv = sorted({d["cv_id"] for d in dong})
        nho = " (cỡ mẫu nhỏ)" if len(ds_cv) < K4_NHO else ""
        co_nam = sum(trich[c]["so_nam_kinh_nghiem"] is not None for c in ds_cv)
        t4 = co_nam / len(ds_cv) >= TC_NAM_ANH
        print(f"4. trích được số năm trên CV tiếng Anh {co_nam}/{len(ds_cv)} = {co_nam / len(ds_cv):.1%} "
              f"≥ {TC_NAM_ANH:.0%}{nho}: {'ĐẠT' if t4 else 'KHÔNG ĐẠT'}")
        cap5 = {ten: ty_le_cap_dung(dong, v, lambda a, b: True) for ten, v in diem.items()}
        for ten, (ti_le, n) in cap5.items():
            print(f"   cặp cùng tiếng Anh xếp đúng ({ten}): {ti_le:.1%} (n {n})")
        t5 = cap5["mo_hinh"][0] >= TC_CAP_ANH
        print(f"5. cặp cùng tiếng Anh {cap5['mo_hinh'][0]:.1%} ≥ {TC_CAP_ANH:.0%}{nho} (vế chênh Việt − Anh không đo "
              f"được trên K4 — mục 4c): {'ĐẠT' if t5 else 'KHÔNG ĐẠT'}")
        kq[ten_phan] = {"so_cap": len(dong), "so_cv": len(ds_cv), "so_tin": len({d["tin_id"] for d in dong}),
                        "ndcg": that, "ndcg_tong_hop": tong, "chenh_nang": chenh, "so_sanh": ss,
                        "nam_anh": [co_nam, len(ds_cv)], "cap_dung_anh": cap5, "co_mau_nho": bool(nho),
                        "dat": {"1": t1, "2": t2, "3": t3, "4": t4, "5": t5}}

    ket_luan = {i: kq["tat_ca"]["dat"][i] and kq["bo_cv_loi"]["dat"][i] for i in "12345"}
    tl = json.loads(f_tl.read_text(encoding="utf-8")) if f_tl.exists() else {}
    if tl.get("sha256_mo_hinh") == kq["sha256_mo_hinh"] and tl.get("tang_cong") == "cung_so_nam_that":
        ket_luan["6"] = all(v["dat"] for v in tl["cong"].values())
    else:
        ket_luan["6"] = None
        print(f"\nTiêu chí 6: {f_tl.name} chưa đo trên mô hình này — chạy b7_thien_lech.py --vong4.")

    # Claude ↔ người: chỉ để đo (mục 4c), không dùng làm nhãn kiểm tra.
    if nguoi and FILE_NHAN_CLAUDE.exists():
        cl = json.loads(FILE_NHAN_CLAUDE.read_text(encoding="utf-8"))
        ds_cap = sorted(nhan)
        kq["claude_khop_nguoi"] = {
            ten: round(kappa_trong_so([cl[c] for c in ds_cap], [nguoi["cap"][c]["nhan"][i] for c in ds_cap]), 3)
            for i, ten in enumerate(nguoi["nguoi"])}
        kq["claude_khop_nguoi"]["ndcg_claude_theo_nhan_nguoi"] = round(ndcg_theo_tin(tat_ca, cl), 3)
        print("\nClaude ↔ người (kappa trọng số): " + ", ".join(f"{k} {v}" for k, v in kq["claude_khop_nguoi"].items()))

    print("\n===== Kết luận vòng 4 (mục 4c: tiêu chí 1–5 đạt khi đạt cả hai cột) =====")
    if thu:
        print("  (THỬ — nhãn ngẫu nhiên, số dưới đây không có nghĩa)")
    if nguoi and not nguoi.get("du_nhat_quan", True):
        print("  Nhãn người KHÔNG đủ nhất quán để kết luận (kappa < 0,4).")
    for i, v in ket_luan.items():
        print(f"  {i}. {'ĐẠT' if v else 'CHƯA ĐO' if v is None else 'KHÔNG ĐẠT'}"
              + (f"  (mọi CV {'đạt' if kq['tat_ca']['dat'][i] else 'trượt'}, bỏ CV lỗi "
                 f"{'đạt' if kq['bo_cv_loi']['dat'][i] else 'trượt'})" if i != "6" else ""))
    so_dat = sum(bool(v) for v in ket_luan.values())
    print(f"  → {so_dat}/6 tiêu chí. " + (
        "Đề xuất mô hình vòng 4 lên cột chính (người dùng quyết)." if so_dat == 6 else
        "Công thức vẫn là cột chính; " + ("mô hình vòng 4 thay cham-diem-v3 làm gợi ý (tiêu chí 3 đạt)."
                                          if ket_luan["3"] else "giữ cham-diem-v3 làm gợi ý (tiêu chí 3 trượt).")))
    kq["ket_luan"] = ket_luan
    file_kq.write_text(json.dumps(kq, ensure_ascii=False, indent=1), encoding="utf-8")
    file_kq.chmod(0o600)
    print(f"\n→ {file_kq.relative_to(GOC)}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--chuan-bi", action="store_true")
    ap.add_argument("--toi-da", type=int, default=TOI_DA_CAP, help="số cặp K4 tối đa (người gán phải chấm hết)")
    ap.add_argument("--gan-14b", action="store_true")
    ap.add_argument("--goi", action="store_true")
    ap.add_argument("--nhap-nguoi", nargs="+", metavar="CSV")
    ap.add_argument("--nhap-claude", metavar="FILE")
    ap.add_argument("--cham", action="store_true")
    ap.add_argument("--thu", action="store_true", help="với --cham: chạy thử bằng nhãn ngẫu nhiên")
    a = ap.parse_args()
    sys.stdout.reconfigure(line_buffering=True)
    if a.chuan_bi:
        return chuan_bi_v4(a.toi_da)
    if a.gan_14b:
        return gan_14b()
    if a.goi:
        return goi()
    if a.nhap_nguoi:
        return nhap_nguoi(a.nhap_nguoi)
    if a.nhap_claude:
        return nhap_claude(a.nhap_claude)
    if a.cham:
        return cham(a.thu)
    ap.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
