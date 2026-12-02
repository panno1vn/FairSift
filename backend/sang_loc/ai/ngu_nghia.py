"""Vector ngữ nghĩa ``multilingual-e5-base`` (768 chiều) chạy TẠI CHỖ trên CPU.

Tiền tố giống hệt lúc huấn luyện (``tools/du_lieu_local/b7_ngu_nghia.py``): mô tả vị trí và tên kỹ
năng dùng ``query:``, CV (đã che danh tính) dùng ``passage:``. Vector chuẩn hoá độ dài 1 nên
cosine là tích vô hướng.

Trọng số mô hình nằm sẵn trong image Docker (tải lúc build). Lúc chạy nạp với ``local_files_only=True``
(và image đặt thêm ``HF_HUB_OFFLINE=1``): không bao giờ gọi ra mạng, kể cả trên máy phát triển.
"""
from __future__ import annotations

import hashlib
import threading
from pathlib import Path

import numpy as np

from ..nhat_ky import log

_log = log("ai.ngu_nghia")


class BoMaHoa:
    def __init__(self, ten_mo_hinh: str, thu_muc_dem: Path | None = None):
        self.ten_mo_hinh = ten_mo_hinh
        self._mo_hinh = None
        self._khoa = threading.Lock()
        self._dem: dict[str, np.ndarray] = {}
        self._tep_dem = (Path(thu_muc_dem) / f"vector-{hashlib.sha1(ten_mo_hinh.encode()).hexdigest()[:8]}.npz"
                         if thu_muc_dem else None)
        if self._tep_dem and self._tep_dem.exists():
            z = np.load(self._tep_dem)
            self._dem = dict(zip(z["khoa"].tolist(), z["mat"]))

    def _nap(self):
        with self._khoa:
            if self._mo_hinh is None:
                from sentence_transformers import SentenceTransformer
                _log.info("nạp mô hình %s", self.ten_mo_hinh)
                # local_files_only: chỉ đọc trọng số đã có trên máy (image Docker tải sẵn lúc build).
                # Thiếu thì báo lỗi — worker tắt nhóm ngữ nghĩa — chứ không tự tải từ mạng.
                self._mo_hinh = SentenceTransformer(self.ten_mo_hinh, device="cpu", local_files_only=True)
        return self._mo_hinh

    def ma_hoa(self, van_ban: list[str]) -> np.ndarray:
        """Văn bản ĐÃ có tiền tố → ma trận (n, 768) float32, mỗi dòng độ dài 1."""
        if not van_ban:
            return np.zeros((0, 768), dtype=np.float32)
        mat = self._nap().encode(van_ban, batch_size=32, normalize_embeddings=True, show_progress_bar=False)
        return np.asarray(mat, dtype=np.float32)

    def ma_hoa_co_dem(self, van_ban: list[str]) -> dict[str, np.ndarray]:
        """Như ``ma_hoa`` nhưng nhớ kết quả (dùng cho tên kỹ năng — ít, lặp lại nhiều)."""
        thieu = [v for v in dict.fromkeys(van_ban) if v not in self._dem]
        if thieu:
            for v, vec in zip(thieu, self.ma_hoa(thieu)):
                self._dem[v] = vec
            self._ghi_dem()
        return {v: self._dem[v] for v in van_ban}

    def _ghi_dem(self) -> None:
        if not self._tep_dem:
            return
        try:
            self._tep_dem.parent.mkdir(parents=True, exist_ok=True)
            khoa = sorted(self._dem)
            tam = self._tep_dem.with_suffix(".tam.npz")
            np.savez(tam, khoa=np.array(khoa), mat=np.stack([self._dem[k] for k in khoa]))
            tam.replace(self._tep_dem)
        except OSError as e:     # đệm hỏng không được làm hỏng việc chấm
            _log.warning("không ghi được đệm vector: %s", e)
