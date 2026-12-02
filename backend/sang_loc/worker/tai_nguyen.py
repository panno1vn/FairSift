"""Tài nguyên nạp một lần rồi dùng lại cho mọi hồ sơ (mục 6.2: "mô hình nạp một lần khi dịch vụ khởi động").

- Từ điển kỹ năng đọc từ ``danh_muc`` (chỉ kỹ năng đã duyệt, đang hoạt động), nạp lại mỗi vài phút để
  kỹ năng quản trị viên vừa duyệt có hiệu lực mà không phải khởi động lại.
- Gói mô hình chấm điểm và bộ mã hoá e5. Nạp hỏng thì worker vẫn chạy công thức (cột chính), chỉ thiếu
  cột gợi ý của mô hình — đúng thiết kế "mô hình gặp sự cố thì không có chức năng nào gãy" (mục 6.5).
"""
from __future__ import annotations

import collections
import time
import uuid
from dataclasses import dataclass

import numpy as np
import sqlalchemy as sa
from sqlalchemy.engine import Connection

from ..ai.mo_hinh import GoiMoHinh, nap_goi
from ..ai.ngu_nghia import BoMaHoa
from ..ai.trich_xuat import BoTrichXuat
from ..cau_hinh import CauHinh
from ..nhat_ky import log

_log = log("worker.tai_nguyen")
NAP_LAI_TU_DIEN_GIAY = 300


@dataclass
class TuDien:
    bo: BoTrichXuat
    id_theo_ten: dict[str, uuid.UUID]
    ten_theo_id: dict[uuid.UUID, str]
    so_luong: int


class TaiNguyen:
    def __init__(self, ch: CauHinh):
        self.ch = ch
        self._tu_dien: TuDien | None = None
        self._tu_dien_luc = 0.0
        self.goi: GoiMoHinh | None = None
        try:
            self.goi = nap_goi(ch.thu_muc_mo_hinh)
            _log.info("nạp gói mô hình %s (%d đặc trưng)", self.goi.ma_phien_ban, len(self.goi.dac_trung))
        except Exception as e:   # noqa: BLE001
            _log.error("không nạp được gói mô hình ở %s: %s — chỉ chấm bằng công thức", ch.thu_muc_mo_hinh, e)
        ten_e5 = self.goi.mo_hinh_e5 if self.goi else "intfloat/multilingual-e5-base"
        self.ma_hoa = BoMaHoa(ten_e5, ch.thu_muc_dem)
        self._e5_hong = False
        #: Vector CV theo trich_xuat_id (chưa có pgvector thì đây là chỗ nhớ duy nhất).
        self.vector_cv: collections.OrderedDict[uuid.UUID, np.ndarray] = collections.OrderedDict()

    # ---- từ điển
    def tu_dien(self, kn: Connection) -> TuDien:
        if self._tu_dien is None or time.monotonic() - self._tu_dien_luc > NAP_LAI_TU_DIEN_GIAY:
            kn_ds = kn.execute(sa.text("""
                SELECT ky_nang_id, ten_chuan FROM danh_muc.ky_nang
                 WHERE da_duyet AND dang_hoat_dong ORDER BY ten_chuan""")).all()
            dn = kn.execute(sa.text("""
                SELECT t.tu_dong_nghia, k.ten_chuan FROM danh_muc.tu_dong_nghia t
                  JOIN danh_muc.ky_nang k ON k.ky_nang_id = t.ky_nang_id
                 WHERE k.da_duyet AND k.dang_hoat_dong ORDER BY k.ten_chuan, t.tu_dong_nghia""")).all()
            cap = [(ten, ten) for _, ten in kn_ds] + [(c, ten) for c, ten in dn]
            self._tu_dien = TuDien(BoTrichXuat(cap), {ten: i for i, ten in kn_ds},
                                   {i: ten for i, ten in kn_ds}, len(kn_ds))
            self._tu_dien_luc = time.monotonic()
            _log.info("nạp từ điển: %d kỹ năng, %d từ đồng nghĩa", len(kn_ds), len(dn))
        return self._tu_dien

    # ---- phiên bản mô hình đang dùng
    @staticmethod
    def phien_ban(kn: Connection, loai: str) -> tuple[uuid.UUID, str] | None:
        r = kn.execute(sa.text("SELECT phien_ban_id, ma_phien_ban FROM danh_muc.phien_ban_mo_hinh "
                               "WHERE loai_mo_hinh = :l AND dang_su_dung"), {"l": loai}).first()
        return (r[0], r[1]) if r else None

    # ---- e5
    def ma_hoa_an_toan(self, van_ban: list[str], co_dem: bool = False) -> dict[str, np.ndarray] | None:
        """None nếu e5 không chạy được (thiếu trọng số, hết RAM…) — người gọi bỏ nhóm ngữ nghĩa."""
        if self._e5_hong:
            return None
        try:
            if co_dem:
                return self.ma_hoa.ma_hoa_co_dem(van_ban)
            return dict(zip(van_ban, self.ma_hoa.ma_hoa(van_ban)))
        except Exception as e:   # noqa: BLE001
            self._e5_hong = True
            _log.error("e5 không chạy được (%s) — tắt nhóm đặc trưng ngữ nghĩa và cột mô hình", e)
            return None

    def nho_vector_cv(self, trich_xuat_id: uuid.UUID, v: np.ndarray, toi_da: int = 5000) -> None:
        self.vector_cv[trich_xuat_id] = v
        self.vector_cv.move_to_end(trich_xuat_id)
        while len(self.vector_cv) > toi_da:
            self.vector_cv.popitem(last=False)
