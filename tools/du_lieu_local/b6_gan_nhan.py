#!/usr/bin/env python3
"""Bước 6 — gán nhãn mức phù hợp 0–4 cho từng cặp CV × tin tuyển dụng bằng mô hình tại chỗ.

Xem ``docs/ke-hoach-du-lieu-local.md`` mục 4 và ràng buộc chống rò rỉ ở mục 6.12.3:

- Mô hình chỉ thấy **mô tả vị trí** (tiêu đề, mô tả, yêu cầu, kinh nghiệm, bằng cấp
  của tin; câu nhắc tuổi / giới tính bị gỡ) và **đầu ra bước 5** (kỹ năng chuẩn hoá,
  số năm kinh nghiệm, bậc học, chứng chỉ ngoại ngữ). Không thấy văn bản CV, họ tên,
  năm sinh, giới tính, cũng không thấy ``muc`` mà bước 3 dùng để lấy mẫu.
- Mỗi lần gọi là một phiên mới. Mỗi cặp gán ``SO_LAN`` lần, mỗi lần đổi thứ tự trình
  bày (thứ tự các mục, thứ tự kỹ năng), lấy **trung vị**. ``temperature = 0`` — khác
  biệt giữa các lần chỉ đến từ thứ tự trình bày, đúng thứ phép đo nhất quán muốn đo.
- Tin tuyển dụng đặt ở đầu lời nhắn, các cặp chạy theo từng tin: Ollama dùng lại bộ đệm
  của phần đầu giống nhau nên nhanh hơn.

AI ở đây chỉ dựng **nhãn huấn luyện** ngoại tuyến; hệ thống vận hành không gọi mô hình
này, và điểm của mô hình xếp hạng vẫn chỉ là đề xuất (không tự loại ứng viên).

    python3 tools/du_lieu_local/b6_gan_nhan.py --thu-nho 20     # 20 cặp đầu
    python3 tools/du_lieu_local/b6_gan_nhan.py                  # mọi cặp của bước 4
    python3 tools/du_lieu_local/b6_gan_nhan.py --tao-mau-gan-tay 50
    python3 tools/du_lieu_local/b6_gan_nhan.py --kiem-tra

Kết quả: ``data/thu_local/b6_nhan.jsonl`` (mỗi cặp một dòng, có từng lần gán và trung vị);
``b6_gan_tay.csv`` để người gán tay điền cột ``bac_tay`` (0–4) cho phép đo kappa.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import re
import statistics
import sys
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime, timezone

from b2_tu_dien import FILE_VAO, GOC, MAY_OLLAMA, MO_HINH, NUM_CTX, THU_MUC, doc_jsonl
from b4_ghep import FILE_CAP

FILE_TRICH = THU_MUC / "b5_trich_xuat.jsonl"
FILE_NHAN = THU_MUC / "b6_nhan.jsonl"
FILE_GAN_TAY = THU_MUC / "b6_gan_tay.csv"

SO_LAN = 3
NUM_PREDICT = 800  # 400 cắt cụt JSON với tin có danh sách yêu cầu dài (35C832AA)
DAI_TIN = 3000          # ký tự tối đa của phần mô tả + yêu cầu
# Tiêu chí mục 5 của kế hoạch.
DAT_TRUNG = 0.70
DAT_LECH1 = 0.95
DAT_KAPPA = 0.6

TEN_BAC_HOC = {"trung_hoc": "THPT", "trung_cap": "Trung cấp", "cao_dang": "Cao đẳng",
               "dai_hoc": "Đại học", "thac_si": "Thạc sĩ", "tien_si": "Tiến sĩ"}

# v3: kỹ năng cốt lõi của vị trí xác định MỘT lần cho mỗi tin rồi dùng chung. Ở v2 mô hình
# tự liệt kê lại cot_loi ở mỗi lần gọi và danh sách đổi theo thứ tự trình bày — đó là
# nguồn dao động chính (220 cặp: chỉ 50% trùng bậc cả 3 lần).
HE_THONG_COT_LOI = """Bạn là chuyên viên tuyển dụng. Đọc mô tả vị trí và trả về:
- "cot_loi": 4–8 kỹ năng / kiến thức chuyên môn CỐT LÕI mà vị trí bắt buộc phải có, mỗi mục ngắn gọn (vài từ), lấy từ phần yêu cầu. Không lấy kỹ năng mềm chung chung (giao tiếp, làm việc nhóm, chịu áp lực), không lấy phẩm chất tính cách.
- "linh_vuc": lĩnh vực nghề của vị trí trong vài từ (ví dụ "lập trình backend", "kế toán", "kinh doanh / bán hàng")."""

SCHEMA_COT_LOI = {
    "type": "object",
    "properties": {"cot_loi": {"type": "array", "items": {"type": "string"}},
                   "linh_vuc": {"type": "string"}},
    "required": ["cot_loi", "linh_vuc"],
}

HE_THONG = """Bạn là chuyên viên tuyển dụng. Đánh giá MỘT ứng viên với MỘT vị trí, chỉ dựa trên thông tin được cho. Danh sách kỹ năng cốt lõi của vị trí đã được xác định sẵn — dùng đúng danh sách đó, không thêm bớt.
1. "co": chép lại những mục trong danh sách cốt lõi mà kỹ năng của ứng viên thể hiện (cùng tên, hoặc rõ ràng tương đương / là một công cụ cụ thể của mục đó, ví dụ Golang = Go, MISA thuộc "phần mềm kế toán"). Chép đúng nguyên văn mục cốt lõi.
2. "kinh_nghiem_du": số năm kinh nghiệm của ứng viên đạt yêu cầu không (không rõ thì false; vị trí không yêu cầu thì true).
3. "cung_linh_vuc": kỹ năng của ứng viên có thuộc cùng lĩnh vực nghề với vị trí không.
4. "bac" theo tỷ lệ r = số mục co / số mục cốt lõi:
   4 = r ≥ 0,75 và kinh_nghiem_du.  3 = r ≥ 0,5 (hoặc r ≥ 0,75 nhưng thiếu kinh nghiệm).
   2 = 0,25 ≤ r < 0,5.  1 = 0 < r < 0,25, hoặc r = 0 nhưng cung_linh_vuc.  0 = r = 0 và không cung_linh_vuc.
Kỹ năng không có trong danh sách của ứng viên coi như chưa thể hiện. Không suy đoán thêm."""

SCHEMA = {
    "type": "object",
    "properties": {
        "co": {"type": "array", "items": {"type": "string"}},
        "kinh_nghiem_du": {"type": "boolean"},
        "cung_linh_vuc": {"type": "boolean"},
        "ly_do": {"type": "string"},
        "bac": {"type": "integer", "enum": [0, 1, 2, 3, 4]},
    },
    "required": ["co", "kinh_nghiem_du", "cung_linh_vuc", "ly_do", "bac"],
}

FILE_COT_LOI = THU_MUC / "b6_cot_loi.json"

# v2 — bản đang dùng. Mô hình tự liệt kê cot_loi rồi chấm. Thử v3 (cot_loi cố định mỗi tin)
# trên cùng 60 cặp: v2 trùng bậc 61,7% / lệch ≤ 1 96,7%; v3 46,7% / 80,0%. Dao động của v3
# nằm ở bước đối chiếu "co" (30/32 cặp lệch), không phải ở danh sách cốt lõi.
HE_THONG_V2 = """Bạn là chuyên viên tuyển dụng. Đánh giá mức phù hợp của MỘT ứng viên với MỘT vị trí, chỉ dựa trên thông tin được cho. Làm tuần tự:
1. "cot_loi": liệt kê 3–8 kỹ năng / kiến thức CỐT LÕI mà vị trí đòi hỏi (lấy từ yêu cầu, không lấy kỹ năng mềm chung chung như giao tiếp, làm việc nhóm).
2. "co": những mục trong cot_loi mà danh sách kỹ năng của ứng viên thể hiện (cùng tên, hoặc rõ ràng tương đương, ví dụ Golang = Go).
3. "kinh_nghiem_du": ứng viên có đủ số năm kinh nghiệm yêu cầu không (không rõ thì false).
4. "bac" theo tỷ lệ r = số mục co / số mục cot_loi:
   4 = r ≥ 0,75 và kinh_nghiem_du.
   3 = r ≥ 0,5 (nếu r ≥ 0,75 nhưng thiếu kinh nghiệm cũng là 3).
   2 = 0,25 ≤ r < 0,5.
   1 = 0 < r < 0,25, hoặc r = 0 nhưng cùng lĩnh vực nghề.
   0 = r = 0 và khác lĩnh vực nghề (trái ngành).
Kỹ năng không có trong danh sách của ứng viên coi như chưa thể hiện. Không suy đoán thêm.
Trả về JSON: {"cot_loi": [...], "co": [...], "kinh_nghiem_du": true/false, "ly_do": "<1 câu>", "bac": <0-4>}."""

SCHEMA_V2 = {
    "type": "object",
    "properties": {
        "cot_loi": {"type": "array", "items": {"type": "string"}},
        "co": {"type": "array", "items": {"type": "string"}},
        "kinh_nghiem_du": {"type": "boolean"},
        "ly_do": {"type": "string"},
        "bac": {"type": "integer", "enum": [0, 1, 2, 3, 4]},
    },
    "required": ["cot_loi", "co", "kinh_nghiem_du", "ly_do", "bac"],
}


def bac_theo_luat(so_co: int, so_cot_loi: int, kinh_nghiem_du: bool, cung_linh_vuc: bool) -> int:
    """Đúng thang trong lời dặn, tính bằng code từ các câu trả lời của mô hình."""
    r = so_co / so_cot_loi if so_cot_loi else 0.0
    if r >= 0.75:
        return 4 if kinh_nghiem_du else 3
    if r >= 0.5:
        return 3
    if r >= 0.25:
        return 2
    return 1 if r > 0 or cung_linh_vuc else 0


# Câu nhắc tuổi / giới tính trong tin: gỡ cả câu để nhãn không phụ thuộc thứ hệ thống
# không được dùng.
_NHAY_CAM = re.compile(r"\btuổi\b|độ\s*tuổi|giới\s*tính|\bnam\s*/\s*nữ\b|\bnữ\s*/\s*nam\b|\bage\b|\bgender\b",
                       re.I)


def mo_ta_vi_tri(tin: dict) -> str:
    def sach(s: str) -> str:
        cau = re.split(r"(?<=[.;!?])\s+|\n|(?=\s[-•]\s)", s or "")
        return " ".join(c.strip() for c in cau if c.strip() and not _NHAY_CAM.search(c))

    than = f"Mô tả công việc: {sach(tin.get('mo_ta'))}\nYêu cầu: {sach(tin.get('yeu_cau'))}"
    return (f"VỊ TRÍ: {tin['tieu_de']}\n"
            f"Kinh nghiệm yêu cầu: {tin.get('kinh_nghiem_mo_ta') or 'không ghi'}\n"
            f"Bằng cấp yêu cầu: {tin.get('bang_cap') or 'không ghi'}\n"
            f"{than[:DAI_TIN]}")


def mo_ta_ung_vien(tx: dict, lan: int, cap_id: str) -> tuple[str, list[str]]:
    """Trình bày đầu ra bước 5. Lần 1 giữ thứ tự gốc; lần sau xáo thứ tự mục và kỹ năng."""
    kn = list(tx["ky_nang"])
    nn = ", ".join(f"{x['chung_chi']} {x['diem']:g}" if "diem" in x else x["chung_chi"]
                   for x in tx["ngoai_ngu"]) or "không ghi"
    nam = tx["so_nam_kinh_nghiem"]
    muc = {
        "kn": "Kỹ năng: " + (", ".join(kn) if kn else "không trích được kỹ năng nào"),
        "nam": "Số năm kinh nghiệm: " + (f"{nam:g}" if nam is not None else "không rõ"),
        "hoc": "Học vấn: " + TEN_BAC_HOC.get(tx["bac_hoc"] or "", "không rõ"),
        "nn": "Ngoại ngữ: " + nn,
    }
    thu_tu = list(muc)
    if lan > 1:
        rd = random.Random(f"{cap_id}:{lan}")
        rd.shuffle(thu_tu)
        rd.shuffle(kn)
        muc["kn"] = "Kỹ năng: " + (", ".join(kn) if kn else "không trích được kỹ năng nào")
    return "ỨNG VIÊN:\n" + "\n".join(muc[m] for m in thu_tu), thu_tu


def goi(may: str, mo_hinh: str, noi_dung: str, het_gio: float,
        he_thong: str = HE_THONG, schema: dict = SCHEMA) -> tuple[dict, dict]:
    than = {
        "model": mo_hinh,
        "messages": [{"role": "system", "content": he_thong}, {"role": "user", "content": noi_dung}],
        "format": schema, "stream": False, "think": False,
        "options": {"temperature": 0, "num_ctx": NUM_CTX, "num_predict": NUM_PREDICT},
    }
    yc = urllib.request.Request(f"{may}/api/chat", data=json.dumps(than).encode(),
                                headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(yc, timeout=het_gio) as r:
        kq = json.load(r)
    ts = {"giay": round(kq.get("total_duration", 0) / 1e9, 2), "token_vao": kq.get("prompt_eval_count"),
          "token_ra": kq.get("eval_count")}
    return json.loads(kq["message"]["content"]), ts


def lay_cot_loi(a: argparse.Namespace, tin: dict, can: set[str]) -> dict:
    """Kỹ năng cốt lõi của từng tin — gọi mô hình một lần mỗi tin, lưu lại để dùng mãi."""
    kq = json.loads(FILE_COT_LOI.read_text(encoding="utf-8")) if FILE_COT_LOI.exists() else {}
    for tid in sorted(can - kq.keys()):
        for _ in range(3):
            try:
                x, ts = goi(a.may, a.mo_hinh, mo_ta_vi_tri(tin[tid]), a.het_gio,
                            HE_THONG_COT_LOI, SCHEMA_COT_LOI)
                ds = [s.strip() for s in x["cot_loi"] if s.strip()][:8]
                if ds:
                    kq[tid] = {"cot_loi": ds, "linh_vuc": x["linh_vuc"].strip(), **ts}
                    break
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError) as e:
                print(f"  cốt lõi {tid}: {e}")
        FILE_COT_LOI.write_text(json.dumps(kq, ensure_ascii=False, indent=1), encoding="utf-8")
        if tid in kq:
            print(f"  cốt lõi {tin[tid]['tieu_de'][:40]}: {'; '.join(kq[tid]['cot_loi'])}")
    return kq


def chay(a: argparse.Namespace) -> None:
    tin = {t["tin_id"]: t for t in doc_jsonl(FILE_VAO)}
    trich = {d["cv_id"]: d for d in doc_jsonl(FILE_TRICH)}
    cap = [c for c in doc_jsonl(FILE_CAP) if c["cv_id"] in trich]
    if not cap:
        raise SystemExit("Chưa có cặp (bước 4) hoặc kết quả trích xuất (bước 5).")
    cap.sort(key=lambda c: (c["tin_id"], c["cv_id"]))   # theo tin để dùng lại bộ đệm
    if a.thu_nho:
        cap = cap[:a.thu_nho]
    # Cặp có lần gán bị lỗi mạng (máy ngủ, Ollama tắt) thì làm lại cả cặp.
    cu = doc_jsonl(FILE_NHAN)
    tot = [d for d in cu if not any("loi" in x for x in d["lan_gan"])]
    if len(tot) < len(cu):
        FILE_NHAN.write_text("".join(json.dumps(d, ensure_ascii=False) + "\n" for d in tot),
                             encoding="utf-8")
        print(f"Bỏ {len(cu) - len(tot)} cặp có lần gán lỗi — làm lại.")
    da_co = {d["cap_id"] for d in tot}
    viec = [c for c in cap if c["cap_id"] not in da_co]
    print(f"Bước 6: {len(cap)} cặp, đã có {len(cap) - len(viec)}, còn {len(viec)} — {a.mo_hinh}, "
          f"{SO_LAN} lần mỗi cặp")
    v3 = a.phien_ban == "v3"
    cot_loi = lay_cot_loi(a, tin, {c["tin_id"] for c in viec}) if v3 else {}
    with FILE_NHAN.open("a", encoding="utf-8") as f:
        for i, c in enumerate(viec, 1):
            vt = mo_ta_vi_tri(tin[c["tin_id"]])
            if v3:
                cl = cot_loi[c["tin_id"]]
                vt += ("\n\nLĩnh vực nghề của vị trí: " + cl["linh_vuc"] + "\nKỹ năng cốt lõi ("
                       + str(len(cl["cot_loi"])) + " mục): " + "; ".join(cl["cot_loi"]))
            lan_gan = []
            for lan in range(1, SO_LAN + 1):
                uv, thu_tu = mo_ta_ung_vien(trich[c["cv_id"]], lan, c["cap_id"])
                for thu in range(3):
                    try:
                        if not v3:
                            kq, ts = goi(a.may, a.mo_hinh, f"{vt}\n\n{uv}", a.het_gio,
                                         HE_THONG_V2, SCHEMA_V2)
                            lan_gan.append({"lan": lan, "thu_tu": thu_tu, "bac": int(kq["bac"]),
                                            "ly_do": kq.get("ly_do", ""), "cot_loi": kq.get("cot_loi"),
                                            "co": kq.get("co"), "kinh_nghiem_du": kq.get("kinh_nghiem_du"),
                                            **ts})
                            break
                        kq, ts = goi(a.may, a.mo_hinh, f"{vt}\n\n{uv}", a.het_gio)
                        # Chỉ tính mục chép đúng từ danh sách cốt lõi (mô hình đôi khi bịa thêm).
                        tap = {s.lower() for s in cl["cot_loi"]}
                        co = sorted({s.strip() for s in kq.get("co", []) if s.strip().lower() in tap})
                        lan_gan.append({
                            "lan": lan, "thu_tu": thu_tu, "bac_mo_hinh": int(kq["bac"]),
                            "bac": bac_theo_luat(len(co), len(cl["cot_loi"]),
                                                 bool(kq["kinh_nghiem_du"]), bool(kq["cung_linh_vuc"])),
                            "co": co, "kinh_nghiem_du": kq["kinh_nghiem_du"],
                            "cung_linh_vuc": kq["cung_linh_vuc"], "ly_do": kq.get("ly_do", ""), **ts})
                        break
                    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError,
                            ValueError) as e:
                        loi = str(e)
                else:
                    lan_gan.append({"lan": lan, "loi": loi})
            bac = [x["bac"] for x in lan_gan if "bac" in x]
            ban_ghi = {**c, "mo_hinh": a.mo_hinh, "lan_gan": lan_gan,
                       "bac": int(statistics.median(bac)) if bac else None,
                       "luc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
            f.write(json.dumps(ban_ghi, ensure_ascii=False) + "\n")
            f.flush()
            giay = sum(x.get("giay", 0) for x in lan_gan)
            print(f"[{i}/{len(viec)}] {c['cap_id']} {'trái ngành ' if c['trai_nganh'] else ''}"
                  f"bậc {bac} → {ban_ghi['bac']} ({giay:.1f} s)")


# ------------------------------------------------------------- kiểm tra ----

def kappa_trong_so(x: list[int], y: list[int], k: int = 5) -> float:
    """Cohen's kappa trọng số bậc hai cho thang 0..k-1."""
    n = len(x)
    if n == 0:
        return float("nan")
    qs = [[0.0] * k for _ in range(k)]
    for a, b in zip(x, y):
        qs[a][b] += 1
    hx, hy = Counter(x), Counter(y)
    w = lambda i, j: (i - j) ** 2 / (k - 1) ** 2  # noqa: E731
    quan_sat = sum(w(i, j) * qs[i][j] for i in range(k) for j in range(k)) / n
    ky_vong = sum(w(i, j) * hx[i] * hy[j] for i in range(k) for j in range(k)) / n / n
    return 1 - quan_sat / ky_vong if ky_vong else float("nan")


def kiem_tra() -> bool:
    ds = [d for d in doc_jsonl(FILE_NHAN) if d["bac"] is not None]
    if not ds:
        print(f"Chưa có {FILE_NHAN.name}.")
        return False
    du = [d for d in ds if sum("bac" in x for x in d["lan_gan"]) == SO_LAN]
    trung = sum(len({x["bac"] for x in d["lan_gan"]}) == 1 for d in du) / len(du)
    lech1 = sum(max(x["bac"] for x in d["lan_gan"]) - min(x["bac"] for x in d["lan_gan"]) <= 1
                for d in du) / len(du)
    giay = [x["giay"] for d in ds for x in d["lan_gan"] if "giay" in x]
    print(f"{len(ds)} cặp có nhãn ({len(du)} đủ {SO_LAN} lần); {statistics.mean(giay):.2f} s/lần gọi")
    print(f"  cả {SO_LAN} lần trùng bậc: {trung:.1%} (cần ≥ {DAT_TRUNG:.0%}); "
          f"lệch ≤ 1 bậc: {lech1:.1%} (cần ≥ {DAT_LECH1:.0%})")
    print("  phân bố bậc (trung vị): " + ", ".join(
        f"{b}: {c}" for b, c in sorted(Counter(d["bac"] for d in ds).items())))
    trai = [d["bac"] for d in ds if d["trai_nganh"]]
    if trai:
        print(f"  CV trái ngành: bậc trung bình {statistics.mean(trai):.2f} "
              f"(cùng ngành {statistics.mean(d['bac'] for d in ds if not d['trai_nganh']):.2f})")
    # Mức lấy mẫu của bước 3 không đưa cho mô hình — dùng để soát nhãn có hợp lý không.
    cv = {d["cv_id"]: d["nhan"]["muc"] for d in doc_jsonl(THU_MUC / "b3_cv.jsonl")}
    theo_muc = {}
    for d in ds:
        if not d["trai_nganh"] and d["cv_id"] in cv:
            theo_muc.setdefault(cv[d["cv_id"]], []).append(d["bac"])
    if theo_muc:
        print("  bậc trung bình theo mức lấy mẫu bước 3 (cùng ngành): " + ", ".join(
            f"{m} {statistics.mean(v):.2f}" for m, v in sorted(theo_muc.items())))
    dat = trung >= DAT_TRUNG and lech1 >= DAT_LECH1

    if FILE_GAN_TAY.exists():
        nhan = {d["cap_id"]: d["bac"] for d in ds}
        with FILE_GAN_TAY.open(encoding="utf-8-sig", newline="") as f:
            tay = [(r["cap_id"], r["bac_tay"].strip()) for r in csv.DictReader(f)]
        cap = [(int(b), nhan[c]) for c, b in tay if b.isdigit() and c in nhan]
        if cap:
            k = kappa_trong_so([a for a, _ in cap], [b for _, b in cap])
            print(f"  gán tay: {len(cap)} cặp — weighted kappa {k:.3f} (cần ≥ {DAT_KAPPA}); "
                  f"trùng bậc {sum(a == b for a, b in cap) / len(cap):.1%}")
            dat = dat and k >= DAT_KAPPA
        else:
            print(f"  {FILE_GAN_TAY.name}: chưa điền cột bac_tay")
            dat = False
    else:
        print(f"  chưa có {FILE_GAN_TAY.name} (--tao-mau-gan-tay 50) — chưa đo kappa")
    print(f"  → {'ĐẠT' if dat else 'CHƯA ĐẠT'}")
    return dat


def tao_mau_gan_tay(n: int) -> None:
    """Chọn n cặp trải đều các tin, ghi CSV để người gán tay. Không ghi đè file đã điền."""
    if FILE_GAN_TAY.exists():
        raise SystemExit(f"{FILE_GAN_TAY.name} đã có — xoá đi nếu muốn tạo lại.")
    tin = {t["tin_id"]: t for t in doc_jsonl(FILE_VAO)}
    trich = {d["cv_id"]: d for d in doc_jsonl(FILE_TRICH)}
    cap = [c for c in doc_jsonl(FILE_CAP) if c["cv_id"] in trich]
    rd = random.Random(6)
    rd.shuffle(cap)
    chon, dem = [], Counter()
    for c in cap:                         # mỗi tin tối đa 2 cặp để trải đều
        if dem[c["tin_id"]] < 2:
            chon.append(c)
            dem[c["tin_id"]] += 1
        if len(chon) == n:
            break
    with FILE_GAN_TAY.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["cap_id", "bac_tay", "vi_tri", "kinh_nghiem_yeu_cau",
                                          "yeu_cau", "ung_vien", "ghi_chu"])
        w.writeheader()
        for c in chon:
            t = tin[c["tin_id"]]
            w.writerow({"cap_id": c["cap_id"], "bac_tay": "", "vi_tri": t["tieu_de"],
                        "kinh_nghiem_yeu_cau": t.get("kinh_nghiem_mo_ta") or "",
                        "yeu_cau": re.sub(r"\s+", " ", t.get("yeu_cau") or "")[:600],
                        "ung_vien": mo_ta_ung_vien(trich[c["cv_id"]], 1, c["cap_id"])[0],
                        "ghi_chu": ""})
    print(f"→ {FILE_GAN_TAY.relative_to(GOC)}: {len(chon)} cặp. Điền cột bac_tay (0–4) theo "
          "đúng thang trong lời dặn ở đầu script, KHÔNG xem nhãn của mô hình trước.")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--mo-hinh", default=MO_HINH)
    ap.add_argument("--may", default=MAY_OLLAMA)
    ap.add_argument("--het-gio", type=float, default=120)
    ap.add_argument("--thu-nho", type=int, metavar="N", help="chỉ N cặp đầu")
    ap.add_argument("--kiem-tra", action="store_true")
    ap.add_argument("--phien-ban", choices=["v2", "v3"], default="v2",
                    help="lời dặn: v2 (mặc định, mô hình tự nêu cốt lõi) hoặc v3 (cốt lõi cố định mỗi tin)")
    ap.add_argument("--tao-mau-gan-tay", type=int, metavar="N")
    a = ap.parse_args()
    sys.stdout.reconfigure(line_buffering=True)
    if a.kiem_tra:
        return 0 if kiem_tra() else 1
    if a.tao_mau_gan_tay:
        tao_mau_gan_tay(a.tao_mau_gan_tay)
        return 0
    chay(a)
    kiem_tra()
    return 0


if __name__ == "__main__":
    sys.exit(main())
