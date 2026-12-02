#!/usr/bin/env python3
"""Bước 4 — ghép CV tổng hợp (bước 3) với tin tuyển dụng (bước 1) thành các cặp cần gán nhãn.

Xem ``docs/ke-hoach-du-lieu-local.md`` mục 4. Mỗi tin nhận ``--toi-thieu``–``--toi-da``
CV cùng nhóm nghề, cộng khoảng ``--ti-le-trai-nganh`` CV của nhóm nghề khác (CV trái
ngành là ví dụ âm dễ — mô hình xếp hạng phải đẩy chúng xuống cuối).

Không dùng mô hình. Chỉ lấy CV đạt kiểm tra ở bước 3 (``dat = true``). Khi chọn CV,
ưu tiên CV đang được dùng ít nhất để mọi CV đều có mặt ở ít nhất một tin. Nhóm của
một cặp khi huấn luyện ``lambdarank`` là ``tin_id`` (tương ứng ``vi_tri_id``).

    python3 tools/du_lieu_local/b4_ghep.py              # ghi data/thu_local/b4_cap.jsonl
    python3 tools/du_lieu_local/b4_ghep.py --kiem-tra   # chỉ in phân bố

Kết quả mỗi dòng: ``cap_id``, ``tin_id``, ``cv_id``, ``nhom_nghe_tin``, ``nhom_nghe_cv``,
``trai_nganh``. Ghi đè toàn bộ mỗi lần chạy; cùng đầu vào thì ra cùng kết quả.
"""

from __future__ import annotations

import argparse
import json
import random
import statistics
import sys
from collections import Counter, defaultdict

from b2_tu_dien import FILE_VAO, GOC, THU_MUC, doc_jsonl
from b3_sinh_cv import FILE_RA as FILE_CV
from b3_sinh_cv import FILE_RA_V2

FILE_CAP = THU_MUC / "b4_cap.jsonl"
FILE_CAP_V2 = THU_MUC / "b4_cap_v2.jsonl"


def chon_it_dung(rd: random.Random, ung: list[str], k: int, da_dung: Counter) -> list[str]:
    """Chọn k CV, CV dùng ít hơn được ưu tiên; hoà thì ngẫu nhiên."""
    xep = sorted(ung, key=lambda c: (da_dung[c], rd.random()))
    chon = xep[:k]
    da_dung.update(chon)
    return chon


def ghep(a: argparse.Namespace) -> list[dict]:
    tin = doc_jsonl(FILE_VAO)
    cv = [d for d in doc_jsonl(FILE_CV) if d.get("dat")]
    if not cv:
        raise SystemExit(f"Chưa có CV đạt trong {FILE_CV.name} — chạy bước 3 trước.")
    cv_theo_nghe = defaultdict(list)
    for d in cv:
        cv_theo_nghe[d["nhom_nghe"]].append(d["cv_id"])

    rd = random.Random(a.hat_giong)
    da_dung = Counter()
    cap = []
    for t in sorted(tin, key=lambda t: t["tin_id"]):
        nghe = t["nhom_nghe"]
        cung = cv_theo_nghe.get(nghe, [])
        k = min(len(cung), rd.randint(a.toi_thieu, a.toi_da))
        chon = chon_it_dung(rd, cung, k, da_dung)
        khac = [c for n, ds in cv_theo_nghe.items() if n != nghe for c in ds]
        so_trai = round(k * a.ti_le_trai_nganh / (1 - a.ti_le_trai_nganh))
        trai = rd.sample(khac, min(so_trai, len(khac)))
        nghe_cv = {d["cv_id"]: d["nhom_nghe"] for d in cv}
        for c in chon + trai:
            cap.append({
                "cap_id": f"{t['tin_id']}|{c}",
                "tin_id": t["tin_id"], "cv_id": c,
                "nhom_nghe_tin": nghe, "nhom_nghe_cv": nghe_cv[c],
                "trai_nganh": nghe_cv[c] != nghe,
            })
    return cap


def bao_cao(cap: list[dict]) -> bool:
    cv_dat = {d["cv_id"] for d in doc_jsonl(FILE_CV) if d.get("dat")}
    theo_tin = Counter(c["tin_id"] for c in cap)
    so = list(theo_tin.values())
    trai = sum(c["trai_nganh"] for c in cap)
    dung = {c["cv_id"] for c in cap if not c["trai_nganh"]}
    print(f"{len(cap)} cặp, {len(theo_tin)} tin, {len(cv_dat)} CV đạt; trái ngành {trai} "
          f"({trai / len(cap):.1%})")
    print(f"  CV mỗi tin: ít nhất {min(so)}, nhiều nhất {max(so)}, trung bình "
          f"{statistics.mean(so):.1f}, trung vị {statistics.median(so)}")
    for n in sorted({c["nhom_nghe_tin"] for c in cap}):
        s = [v for t, v in theo_tin.items()
             if next(c["nhom_nghe_tin"] for c in cap if c["tin_id"] == t) == n]
        print(f"    {n:<11} {len(s)} tin, {min(s)}–{max(s)} CV/tin")
    chua = cv_dat - dung
    print(f"  CV chưa được ghép với tin cùng nghề: {len(chua)}")
    lap = Counter(c["cv_id"] for c in cap)
    print(f"  số tin mỗi CV: {dict(sorted(Counter(lap.values()).items()))}")
    trung = len(cap) - len({c["cap_id"] for c in cap})
    if trung:
        print(f"  LỖI: {trung} cặp trùng")
    return not trung


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--toi-thieu", type=int, default=20)
    ap.add_argument("--toi-da", type=int, default=40)
    ap.add_argument("--ti-le-trai-nganh", type=float, default=0.10,
                    help="tỷ lệ CV trái ngành trong các cặp của một tin")
    ap.add_argument("--hat-giong", type=int, default=70)
    ap.add_argument("--kiem-tra", action="store_true", help="in phân bố của file đã có")
    ap.add_argument("--vong2", action="store_true",
                    help=f"ghép CV vòng 2 ({FILE_RA_V2.name}) với mọi tin, ghi {FILE_CAP_V2.name}")
    a = ap.parse_args()
    global FILE_CV, FILE_CAP
    if a.vong2:
        FILE_CV, FILE_CAP = FILE_RA_V2, FILE_CAP_V2

    if a.kiem_tra:
        cap = doc_jsonl(FILE_CAP)
        if not cap:
            print(f"Chưa có {FILE_CAP.name}.")
            return 1
        return 0 if bao_cao(cap) else 1
    cap = ghep(a)
    with FILE_CAP.open("w", encoding="utf-8") as f:
        for c in cap:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    print(f"→ {FILE_CAP.relative_to(GOC)}")
    return 0 if bao_cao(cap) else 1


if __name__ == "__main__":
    sys.exit(main())
