"""Gói mô hình chấm điểm: ``mo_hinh.txt`` (LightGBM) + ``meta.json``.

``meta.json`` ghi những thứ mà lúc chấm phải dùng ĐÚNG như lúc huấn luyện: danh sách và thứ tự
đặc trưng, ngưỡng khớp ngữ nghĩa, tên mô hình e5, cách ánh xạ điểm thô về thang 0–100, và sha256
của tệp mô hình. Nạp gói mà sha256 lệch thì từ chối — thà không có cột gợi ý còn hơn chấm bằng một
tệp không ai biết là gì.

Worker chỉ dùng gói có ``ma_phien_ban`` trùng phiên bản ``cham_diem`` đang ``dang_su_dung`` trong
``danh_muc.phien_ban_mo_hinh`` (cổng thăng cấp, mục 6.5). Đăng ký gói vào bảng đó bằng
``python -m sang_loc.quan_ly dang-ky-mo-hinh``.
"""
from __future__ import annotations

import ctypes
import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np


def _nap_lightgbm():
    try:
        import lightgbm
    except OSError:   # máy dev thiếu libgomp hệ thống: dùng bản giải nén sẵn (như b7_huan_luyen.py)
        ctypes.CDLL(os.path.expanduser("~/.local/lib/libgomp.so.1"), mode=ctypes.RTLD_GLOBAL)
        import lightgbm
    return lightgbm


@dataclass
class GoiMoHinh:
    ma_phien_ban: str
    ten_mo_hinh: str
    dac_trung: list[str]
    nguong_ngu_nghia: float
    tran_ngu_nghia: float
    mo_hinh_e5: str
    phan_vi: np.ndarray          # 101 mốc phân vị của điểm thô trên dữ liệu huấn luyện
    meta: dict
    _booster: object

    def du_doan(self, X: np.ndarray) -> np.ndarray:
        return self._booster.predict(X, num_threads=1)

    def dong_gop(self, X: np.ndarray) -> np.ndarray:
        """Đóng góp từng đặc trưng (SHAP của cây), cột cuối là hằng số gốc."""
        return self._booster.predict(X, pred_contrib=True, num_threads=1)

    def thang_100(self, diem_tho: np.ndarray) -> np.ndarray:
        """Ánh xạ đơn điệu điểm thô → 0–100 theo phân vị trên dữ liệu huấn luyện: giữ đúng thứ tự
        (thứ hạng không đổi), và con số đọc được là "cao hơn khoảng x% cặp đã thấy lúc huấn luyện"."""
        return np.interp(diem_tho, self.phan_vi, np.linspace(0, 100, len(self.phan_vi)))


def nap_goi(thu_muc: Path) -> GoiMoHinh:
    thu_muc = Path(thu_muc)
    meta = json.loads((thu_muc / "meta.json").read_text(encoding="utf-8"))
    tep = thu_muc / "mo_hinh.txt"
    sha = hashlib.sha256(tep.read_bytes()).hexdigest()
    if sha != meta["sha256_mo_hinh"]:
        raise ValueError(f"sha256 của {tep} không khớp meta.json ({sha[:12]} ≠ {meta['sha256_mo_hinh'][:12]})")
    lgb = _nap_lightgbm()
    b = lgb.Booster(model_file=str(tep))
    if b.feature_name() != meta["dac_trung"]:
        raise ValueError("thứ tự đặc trưng trong mô hình khác meta.json")
    return GoiMoHinh(meta["ma_phien_ban"], meta["ten_mo_hinh"], meta["dac_trung"],
                     float(meta["nguong_ngu_nghia"]), float(meta["tran_ngu_nghia"]), meta["mo_hinh_e5"],
                     np.asarray(meta["phan_vi_diem_tho"], dtype=float), meta, b)
