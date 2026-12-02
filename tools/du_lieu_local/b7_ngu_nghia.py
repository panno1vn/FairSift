#!/usr/bin/env python3
"""Bước 7c — vector ngữ nghĩa ``multilingual-e5-base`` (768 chiều, chạy tại chỗ) cho mô hình xếp hạng.

Bổ sung nhóm đặc trưng "Ngữ nghĩa" của Bảng 9b và nhánh "tương đồng ngữ nghĩa" của thành
phần kỹ năng trong Bảng 9:

- ``cos_cv_tin``: cosine giữa toàn văn CV (**đã che danh tính** bằng ``b8_ocr.che`` — giống
  ``ho_so.v_ho_so_khuyet_danh``) và mô tả vị trí (``b6_gan_nhan.mo_ta_vi_tri``, đã gỡ câu nhắc
  tuổi / giới tính). E5 cần tiền tố: tin là ``query:``, CV là ``passage:``.
- Khớp kỹ năng ngữ nghĩa: kỹ năng yêu cầu không khớp tên chuẩn / từ đồng nghĩa nhưng có kỹ
  năng trong CV với cosine ≥ ngưỡng thì tính mức khớp = cosine (chặn trên 0,9 để không vượt
  khớp từ đồng nghĩa). Ngưỡng chọn theo dữ liệu: phân vị ``PHAN_VI_NGUONG`` của cosine giữa
  các cặp tên chuẩn **khác nhau** trong từ điển. Phải là 99,9 chứ không phải 99: mỗi kỹ năng yêu
  cầu (~16 mỗi tin) được so với *mọi* kỹ năng của CV (~7) rồi lấy max, nên ở phân vị 99 mỗi
  cặp có ~16 × 7 × 1% ≈ 1,1 khớp nhầm — thử thật: 87% số cặp có khớp ngữ nghĩa.

- ``cos_chuc_danh`` (việc 0.2 của ``docs/ke-hoach-cai-tien-mo-hinh.md``): cosine giữa tiêu đề tin
  và **dòng ngắn khớp nhất** của CV đã che (``dong_ngan``). Dòng ngắn thường là chức danh ("Backend
  Developer") hoặc ngành học ("Cử nhân Kế toán") — đúng hai thứ hệ số "liên quan chức danh /
  chuyên ngành" của Bảng 9 cần, mà không phải viết luật nhận chức danh cho từng kiểu CV.

Vector lưu đệm ở ``data/thu_local/b7_vector.npz`` (khoá ``cv:…``, ``tin:…``, ``kn:…``); chỉ mã
hoá phần còn thiếu. Gọi từ ``b7_huan_luyen.py``, ``b7_thien_lech.py``, ``b8_danh_gia.py``.

    .venv/bin/python tools/du_lieu_local/b7_ngu_nghia.py     # dựng đệm + in ngưỡng
"""

from __future__ import annotations

import re
import sys

import numpy as np

from b2_tu_dien import FILE_CSV, FILE_VAO, THU_MUC, doc_jsonl
from b3_sinh_cv import FILE_RA as FILE_CV, FILE_RA_V2 as FILE_CV_V2
from b5_trich_xuat import doc_tu_dien_csv
from b6_gan_nhan import mo_ta_vi_tri
from b8_ocr import che

MO_HINH_NN = "intfloat/multilingual-e5-base"
FILE_VEC = THU_MUC / "b7_vector.npz"
PHAN_VI_NGUONG = 99.9
TRAN_NGU_NGHIA = 0.9
#: Dòng ứng viên cho chức danh / ngành học: 1–8 từ, có chữ, bỏ ngày tháng và ký hiệu đầu dòng.
TOI_DA_TU_DONG = 8
TOI_DA_DONG = 60
_NGAY = re.compile(r"\b(?:\d{1,2}[/.-])?\d{4}\b|\b(?:nay|hiện tại|present|current|now)\b|"
                   r"\b(?:t|th|tháng)\s?\d{1,2}\b|\[[^\]]*\]", re.I)


def dong_ngan(van_ban: str) -> list[str]:
    """Các dòng ngắn (đã bỏ ngày tháng, gạch đầu dòng) — ứng viên chức danh / ngành học."""
    ra = []
    for d in van_ban.splitlines():
        d = _NGAY.sub(" ", d)
        d = re.sub(r"[|•\-–—:()*#+>]+", " ", d)
        d = re.sub(r"\s+", " ", d).strip(" .,;")
        tu = d.split()
        if not 1 <= len(tu) <= TOI_DA_TU_DONG or "@" in d or not re.search(r"[^\W\d_]{3}", d):
            continue
        if d.lower() not in (x.lower() for x in ra):
            ra.append(d)
    return ra[:TOI_DA_DONG]


def _nap_dem() -> dict[str, np.ndarray]:
    if not FILE_VEC.exists():
        return {}
    z = np.load(FILE_VEC)
    return dict(zip(z["khoa"].tolist(), z["mat"]))


def _ghi_dem(vec: dict[str, np.ndarray]) -> None:
    khoa = sorted(vec)
    np.savez(FILE_VEC, khoa=np.array(khoa), mat=np.stack([vec[k] for k in khoa]))


def ma_hoa(can: dict[str, str]) -> dict[str, np.ndarray]:
    """``can``: khoá → văn bản đã có tiền tố. Trả vector đã chuẩn hoá độ dài 1."""
    from sentence_transformers import SentenceTransformer

    m = SentenceTransformer(MO_HINH_NN, device="cpu")
    khoa = list(can)
    mat = m.encode([can[k] for k in khoa], batch_size=32, normalize_embeddings=True,
                   show_progress_bar=False)
    return dict(zip(khoa, mat.astype(np.float32)))


class NguNghia:
    def __init__(self, vec: dict[str, np.ndarray], nguong: float, dong: dict[str, list[str]] | None = None):
        self.vec, self.nguong, self.dong = vec, nguong, dong or {}

    def cos_chuc_danh(self, cv_id: str, tin_id: str) -> float:
        ds = self.dong.get(cv_id)
        if not ds:
            return 0.0
        v = self.vec[f"td:{tin_id}"]
        return max(float(v @ self.vec[f"dong:{d}"]) for d in ds)

    def cos_cv_tin(self, cv_id: str, tin_id: str) -> float:
        return float(self.vec[f"cv:{cv_id}"] @ self.vec[f"tin:{tin_id}"])

    def khop_kn(self, kn_yc: str, kn_cv: set[str]) -> float:
        """Mức khớp ngữ nghĩa tốt nhất của một kỹ năng yêu cầu với kỹ năng của CV; 0 nếu dưới ngưỡng."""
        v = self.vec.get(f"kn:{kn_yc}")
        if v is None or not kn_cv:
            return 0.0
        tot = max(float(v @ self.vec[f"kn:{k}"]) for k in kn_cv if f"kn:{k}" in self.vec)
        return min(tot, TRAN_NGU_NGHIA) if tot >= self.nguong else 0.0


def chon_nguong(vec: dict[str, np.ndarray], ten_chuan: list[str], dong_nghia: list[tuple[str, str]]) -> dict:
    M = np.stack([vec[f"kn:{t}"] for t in ten_chuan])
    S = M @ M.T
    khac = S[np.triu_indices(len(ten_chuan), 1)]
    nguong = float(np.percentile(khac, PHAN_VI_NGUONG))
    # Cách kiểm: cặp (từ đồng nghĩa, tên chuẩn) có vượt ngưỡng không — mã hoá thêm từ đồng nghĩa.
    tu = sorted({c for c, _ in dong_nghia})
    thieu = {f"kn:{c}": f"query: {c}" for c in tu if f"kn:{c}" not in vec}
    if thieu:
        vec.update(ma_hoa(thieu))
    cos_dn = np.array([float(vec[f"kn:{c}"] @ vec[f"kn:{t}"]) for c, t in dong_nghia])
    return {"nguong": nguong, "so_cap_khac": int(khac.size), "cos_khac_tb": float(khac.mean()),
            "so_cap_dong_nghia": int(cos_dn.size), "cos_dong_nghia_tb": float(cos_dn.mean()),
            "ti_le_dong_nghia_qua_nguong": float((cos_dn >= nguong).mean())}


def chuan_bi(cv_van_ban: dict[str, str] | None = None, in_ra: bool = False) -> NguNghia:
    """Dựng / nạp đệm cho CV tổng hợp (lần 1 và lần 2), mọi tin, mọi tên chuẩn, cộng ``cv_van_ban`` (CV
    thật, đã che)."""
    vec = _nap_dem()
    can: dict[str, str] = {}
    dong: dict[str, list[str]] = {}
    # CV tổng hợp lần 2 (``cv2-…``) có thì mã hoá luôn; khoá khác nhau nên không đè lần 1.
    for cv in (*doc_jsonl(FILE_CV), *(doc_jsonl(FILE_CV_V2) if FILE_CV_V2.exists() else [])):
        if not cv.get("dat"):
            continue
        da_che = che(cv["van_ban"])
        dong[cv["cv_id"]] = dong_ngan(da_che)
        if f"cv:{cv['cv_id']}" not in vec:
            can[f"cv:{cv['cv_id']}"] = "passage: " + da_che
    for k, v in (cv_van_ban or {}).items():
        dong[k] = dong_ngan(v)
        if f"cv:{k}" not in vec:
            can[f"cv:{k}"] = "passage: " + v
    for t in doc_jsonl(FILE_VAO):
        if f"tin:{t['tin_id']}" not in vec:
            can[f"tin:{t['tin_id']}"] = "query: " + mo_ta_vi_tri(t)
        if f"td:{t['tin_id']}" not in vec:
            can[f"td:{t['tin_id']}"] = "query: " + t["tieu_de"]
    for ds in dong.values():
        for d in ds:
            if f"dong:{d}" not in vec:
                can[f"dong:{d}"] = "query: " + d
    tu_dien = doc_tu_dien_csv(FILE_CSV)
    ten_chuan = sorted({t for _, t in tu_dien})
    for t in ten_chuan:
        if f"kn:{t}" not in vec:
            # Tên kỹ năng ngắn, so với nhau đối xứng → cùng tiền tố "query:".
            can[f"kn:{t}"] = f"query: {t}"
    if can:
        if in_ra:
            print(f"Mã hoá {len(can)} văn bản bằng {MO_HINH_NN} (CPU)…")
        vec.update(ma_hoa(can))
    dong_nghia = [(c, t) for c, t in tu_dien if c.lower() != t.lower()]
    tk = chon_nguong(vec, ten_chuan, dong_nghia)
    _ghi_dem(vec)
    if in_ra:
        print(f"Ngưỡng khớp ngữ nghĩa = phân vị {PHAN_VI_NGUONG} của {tk['so_cap_khac']} cặp tên chuẩn khác "
              f"nhau: {tk['nguong']:.3f} (cos TB {tk['cos_khac_tb']:.3f}). Từ đồng nghĩa: cos TB "
              f"{tk['cos_dong_nghia_tb']:.3f}, {tk['ti_le_dong_nghia_qua_nguong']:.0%} qua ngưỡng "
              f"({tk['so_cap_dong_nghia']} cặp).")
    return NguNghia(vec, tk["nguong"], dong)


if __name__ == "__main__":
    sys.stdout.reconfigure(line_buffering=True)
    chuan_bi(in_ra=True)
