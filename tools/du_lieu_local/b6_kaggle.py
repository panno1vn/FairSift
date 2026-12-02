#!/usr/bin/env python3
"""Gán lại 1.653 cặp tổng hợp bằng bộ gán đọc toàn văn, chạy trên Kaggle (2 GPU T4).

Máy laptop chỉ dựng sẵn từng lời gọi (lời dặn + nội dung đã che) rồi đóng gói, nên notebook
Kaggle không cần code của dự án và lời gọi giống hệt lời gọi của ``b6_chan_doan_toan_van.py``.
Chỉ đóng gói CV **tổng hợp** — CV thật không rời máy (Nghị định 13/2023).

    .venv/bin/python tools/du_lieu_local/b6_kaggle.py --dong-goi --mo-hinh qwen3:14b
    # tải data/kaggle/ lên Kaggle Dataset (riêng tư), chạy data/kaggle/gan_nhan_kaggle.ipynb
    .venv/bin/python tools/du_lieu_local/b6_kaggle.py --ghep duong/dan/ket_qua.jsonl

``--ghep`` ghi ``data/thu_local/b6_nhan_toan_van.jsonl`` (không đụng ``b6_nhan.jsonl``), và đối
chiếu các cặp trùng với lần chạy cùng mô hình trên laptop để chắc hai nơi là cùng một bộ gán.

Vòng 2 (6.666 cặp của ``b4_cap_v2.jsonl``, khoảng 15–16 giờ trên 2 T4) chia thành nhiều phần, mỗi
phần một phiên Kaggle — phiên bị cắt ở 12 giờ thì mất cả Output:

    .venv/bin/python tools/du_lieu_local/b6_kaggle.py --dong-goi --vong2 --so-phan 2 --mo-hinh qwen3:14b
    # mỗi phiên: sửa PHAN ở ô đầu notebook; xong thì tải ket_qua_phanN.jsonl
    .venv/bin/python tools/du_lieu_local/b6_kaggle.py --vong2 --ghep ket_qua_phan1.jsonl ket_qua_phan2.jsonl
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import urllib.request
from collections import Counter

from b2_tu_dien import GOC, MAY_OLLAMA, MO_HINH, NUM_CTX, THU_MUC, doc_jsonl
from b3_sinh_cv import FILE_RA as FILE_CV, FILE_RA_V2 as FILE_CV_V2
from b4_ghep import FILE_CAP_V2
from b6_chan_doan_toan_van import DAI_CV, FILE_RA as FILE_CHAN_DOAN, HE_THONG_TV
from b6_gan_nhan import FILE_NHAN, NUM_PREDICT, SCHEMA_V2, kappa_trong_so, mo_ta_vi_tri
from b8_ocr import che

THU_MUC_GOI = GOC / "data" / "kaggle"
FILE_GOI = THU_MUC_GOI / "loi_goi.jsonl"
FILE_CAU_HINH = THU_MUC_GOI / "cau_hinh.json"
FILE_NOTEBOOK = GOC / "tools" / "du_lieu_local" / "gan_nhan_kaggle.ipynb"
FILE_NHAN_MOI = THU_MUC / "b6_nhan_toan_van.jsonl"
THU_MUC_GOI_V2 = GOC / "data" / "kaggle_v2"
# Cùng lời gọi chạy trên laptop để đối chiếu với Kaggle (``--doi-chieu``); không nằm trong gói tải lên.
FILE_DOI_CHIEU_V2 = GOC / "data" / "thu_local" / "b6_doi_chieu_laptop_v2.jsonl"
FILE_NHAN_V2 = THU_MUC / "b6_nhan_toan_van_v2.jsonl"
PHIEN_BAN_OLLAMA = "0.40.2"   # đúng bản trên laptop
# Đo ở lần chạy vòng 1 trên Kaggle: 1.653 cặp / 2 T4 trong ~3 giờ 52 phút.
CAP_MOI_GIO = 427


def _loi_goi(tin: dict, cv: dict, d: dict) -> dict:
    noi_dung = (f"{mo_ta_vi_tri(tin[d['tin_id']])}\n\nCV ỨNG VIÊN (đã che danh tính):\n"
                f"{che(cv[d['cv_id']]['van_ban'])[:DAI_CV]}")
    return {"cap_id": d["cap_id"], "noi_dung": noi_dung}


def dong_goi(mo_hinh: str, vong2: bool = False, so_phan: int = 1) -> None:
    from b2_tu_dien import FILE_VAO
    tin = {t["tin_id"]: t for t in doc_jsonl(FILE_VAO)}
    cv = {c["cv_id"]: c for c in doc_jsonl(FILE_CV_V2 if vong2 else FILE_CV) if c.get("dat")}
    goi = THU_MUC_GOI_V2 if vong2 else THU_MUC_GOI
    goi.mkdir(parents=True, exist_ok=True)
    cap = doc_jsonl(FILE_CAP_V2 if vong2 else FILE_NHAN)
    for d in cap:
        if d["cv_id"] not in cv:
            raise SystemExit(f"thiếu CV {d['cv_id']}")
    if not vong2:
        with FILE_GOI.open("w", encoding="utf-8") as f:
            for d in cap:
                f.write(json.dumps(_loi_goi(tin, cv, d), ensure_ascii=False) + "\n")
    else:
        # Mỗi cặp gán độc lập nên chia đều theo thứ tự trong file là đủ.
        co = -(-len(cap) // so_phan)
        for i in range(so_phan):
            phan = cap[i * co:(i + 1) * co]
            with (goi / f"loi_goi_phan{i + 1}.jsonl").open("w", encoding="utf-8") as f:
                for d in phan:
                    f.write(json.dumps(_loi_goi(tin, cv, d), ensure_ascii=False) + "\n")
            print(f"  phần {i + 1}: {len(phan)} cặp, ước ~{len(phan) / CAP_MOI_GIO:.1f} giờ trên 2 T4")
    with urllib.request.urlopen(f"{MAY_OLLAMA}/api/tags", timeout=10) as r:
        digest = next(m["digest"] for m in json.load(r)["models"] if m["name"] == mo_hinh)
    (goi / FILE_CAU_HINH.name).write_text(json.dumps({
        "mo_hinh": mo_hinh, "digest": digest, "phien_ban_ollama": PHIEN_BAN_OLLAMA, "he_thong": HE_THONG_TV,
        "schema": SCHEMA_V2, "options": {"temperature": 0, "num_ctx": NUM_CTX, "num_predict": NUM_PREDICT},
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    shutil.copy(FILE_NOTEBOOK, goi / FILE_NOTEBOOK.name)
    print(f"{len(cap)} lời gọi → {goi.relative_to(GOC)}/; mô hình {mo_hinh}; "
          f"tải cả thư mục {goi.relative_to(GOC)}/ lên Kaggle Dataset")


def ghep(duong_dan: list[str], vong2: bool = False) -> None:
    from pathlib import Path
    kq = {}
    for p in duong_dan:
        for d in doc_jsonl(Path(p)):
            if d.get("bac") is not None or d["cap_id"] not in kq:
                kq[d["cap_id"]] = d
    cau_hinh = json.loads(((THU_MUC_GOI_V2 if vong2 else THU_MUC_GOI) / FILE_CAU_HINH.name)
                          .read_text(encoding="utf-8"))
    cu = {d["cap_id"]: d for d in doc_jsonl(FILE_CAP_V2 if vong2 else FILE_NHAN)}
    file_ra = FILE_NHAN_V2 if vong2 else FILE_NHAN_MOI
    thieu = [c for c in cu if c not in kq or kq[c].get("bac") is None]
    print(f"Kaggle: {len(kq)} dòng, mô hình {cau_hinh['mo_hinh']}; thiếu / hỏng {len(thieu)}")
    with file_ra.open("w", encoding="utf-8") as f:
        for c, d in cu.items():
            if c in kq and kq[c].get("bac") is not None:
                f.write(json.dumps({k: d[k] for k in ("cap_id", "tin_id", "cv_id", "nhom_nghe_tin",
                                                      "nhom_nghe_cv", "trai_nganh")}
                                   | {"mo_hinh": cau_hinh["mo_hinh"], "bac": kq[c]["bac"]}
                                   | ({} if vong2 else {"bac_cu": d["bac"]})
                                   | {"chi_tiet": kq[c].get("chi_tiet")},
                                   ensure_ascii=False) + "\n")
    moi = {d["cap_id"]: d["bac"] for d in doc_jsonl(file_ra)}
    print(f"→ {file_ra.relative_to(GOC)}: {len(moi)} cặp; phân bố {sorted(Counter(moi.values()).items())}")
    if vong2:
        lap = {d["cap_id"]: d["bac"] for d in doc_jsonl(FILE_DOI_CHIEU_V2)
               if d["bac"] is not None} if FILE_DOI_CHIEU_V2.exists() else {}
        chung = [c for c in lap if c in moi]
        if chung:
            trung = sum(lap[c] == moi[c] for c in chung) / len(chung)
            k = kappa_trong_so([lap[c] for c in chung], [moi[c] for c in chung])
            print(f"Đối chiếu laptop ↔ Kaggle ({len(chung)} cặp): trùng bậc {trung:.1%}, kappa {k:.3f}")
        return

    # Đối chiếu với lần chạy cùng mô hình trên laptop (cùng lời gọi, temperature 0).
    mh = cau_hinh["mo_hinh"]
    file_lap = FILE_CHAN_DOAN if mh == MO_HINH else FILE_CHAN_DOAN.with_suffix(f".{mh.replace(':', '_')}.jsonl")
    lap = {d["cap_id"]: d["bac"] for d in doc_jsonl(file_lap)
           if d.get("nguon") == "tong_hop" and d["bac"] is not None} if file_lap.exists() else {}
    chung = [c for c in lap if c in moi]
    if chung:
        trung = sum(lap[c] == moi[c] for c in chung) / len(chung)
        k = kappa_trong_so([lap[c] for c in chung], [moi[c] for c in chung])
        print(f"Đối chiếu laptop ↔ Kaggle ({mh}, {len(chung)} cặp): trùng bậc {trung:.1%}, kappa {k:.3f}")
    else:
        print(f"Chưa có cặp tổng hợp nào chạy {mh} trên laptop để đối chiếu")


def doi_chieu(n: int) -> None:
    """Chạy ``n`` lời gọi đầu của phần 1 trên laptop, **đúng** lời dặn / schema / options trong
    ``cau_hinh.json`` như notebook, để khi có kết quả Kaggle thì so được ngay. Chạy tiếp được."""
    import time
    ch = json.loads((THU_MUC_GOI_V2 / FILE_CAU_HINH.name).read_text(encoding="utf-8"))
    with urllib.request.urlopen(f"{MAY_OLLAMA}/api/tags", timeout=10) as r:
        d = next(m["digest"] for m in json.load(r)["models"] if m["name"] == ch["mo_hinh"])
    if d != ch["digest"]:
        raise SystemExit(f"mô hình trên laptop khác gói: {d[:12]} != {ch['digest'][:12]}")
    da_co = {x["cap_id"] for x in doc_jsonl(FILE_DOI_CHIEU_V2)} if FILE_DOI_CHIEU_V2.exists() else set()
    viec = [x for x in doc_jsonl(THU_MUC_GOI_V2 / "loi_goi_phan1.jsonl")][:n]
    for i, v in enumerate(viec, 1):
        if v["cap_id"] in da_co:
            continue
        than = {"model": ch["mo_hinh"], "stream": False, "think": False, "format": ch["schema"],
                "options": ch["options"], "messages": [{"role": "system", "content": ch["he_thong"]},
                                                       {"role": "user", "content": v["noi_dung"]}]}
        yc = urllib.request.Request(f"{MAY_OLLAMA}/api/chat", data=json.dumps(than).encode(),
                                    headers={"Content-Type": "application/json"})
        t0 = time.time()
        ban_ghi = {"cap_id": v["cap_id"], "bac": None}
        for _ in range(3):
            try:
                with urllib.request.urlopen(yc, timeout=600) as r:
                    kq = json.loads(json.load(r)["message"]["content"])
                ban_ghi = {"cap_id": v["cap_id"], "bac": int(kq["bac"]), "giay": round(time.time() - t0, 1)}
                break
            except Exception as e:   # noqa: BLE001 — như notebook: thử 3 lần rồi bỏ
                print(v["cap_id"], e)
        with FILE_DOI_CHIEU_V2.open("a", encoding="utf-8") as f:
            f.write(json.dumps(ban_ghi, ensure_ascii=False) + "\n")
        print(f"[{i}/{len(viec)}] {v['cap_id']} bậc {ban_ghi['bac']} ({time.time() - t0:.0f} s)", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--dong-goi", action="store_true")
    ap.add_argument("--mo-hinh", default=MO_HINH)
    ap.add_argument("--ghep", metavar="KET_QUA_JSONL", nargs="+")
    ap.add_argument("--vong2", action="store_true", help=f"cặp của {FILE_CAP_V2.name}, gói vào data/kaggle_v2/")
    ap.add_argument("--so-phan", type=int, default=2, help="vòng 2: số phần, mỗi phần một phiên Kaggle")
    ap.add_argument("--doi-chieu", type=int, metavar="N",
                    help="vòng 2: chạy N lời gọi đầu của phần 1 trên laptop để đối chiếu với Kaggle")
    a = ap.parse_args()
    if a.doi_chieu:
        doi_chieu(a.doi_chieu)
    elif a.dong_goi:
        dong_goi(a.mo_hinh, a.vong2, a.so_phan)
    elif a.ghep:
        ghep(a.ghep, a.vong2)
    else:
        ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
