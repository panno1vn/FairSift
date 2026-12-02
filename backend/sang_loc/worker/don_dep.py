"""Dọn dữ liệu hết hạn lưu (Luật Bảo vệ dữ liệu cá nhân 2025, Nghị định 356/2025/NĐ-CP) — UC-20, migration 0016, 0017.

Mỗi 24 giờ ``core.don_dep_het_han()``: tính lại hạn lưu (lần hoạt động cuối + ``luu_tru.so_thang_luu_ho_so`` tháng; đang có
đơn chưa khép thì không có hạn), ẩn danh hồ sơ quá hạn, bỏ qua dòng lô nhập để quá hạn chưa xác nhận.

Mỗi 10 phút ``xoa_tep()``: xoá tệp CV gốc của hồ sơ đã ẩn danh (``ho_so.tep_can_xoa`` — gồm cả ứng viên vừa tự yêu cầu
xoá dữ liệu) và tệp lô nhập không thành CV đã quá hạn giữ (``tuyen_dung.tep_lo_nhap_can_xoa``), rồi đánh dấu. Worker chỉ
thấy khoá tệp, không thấy ứng viên là ai. Nhiều worker cùng chạy thì database chỉ cho một cái dọn (advisory lock); xoá
tệp lặp lại vô hại.
"""
from __future__ import annotations

import time

import sqlalchemy as sa

from ..csdl import ROLE_DICH_VU_AI, giao_dich
from ..luu_tru import kho_tep
from ..nhat_ky import log

_log = log("worker.don_dep")
CHU_KY_GIAY = 24 * 3600
CHU_KY_XOA_TEP_GIAY = 600
_lan_cuoi: float | None = None
_lan_xoa_tep: float | None = None


def _xoa_theo(ham_ds: str, ham_danh_dau: str) -> int:
    so = 0
    while True:
        with giao_dich(ROLE_DICH_VU_AI) as kn:
            ds = kn.execute(sa.text(f"SELECT * FROM {ham_ds}(100)")).all()
        if not ds:
            return so
        for id_, khoa in ds:
            # Xoá trước, đánh dấu sau: lỗi giữa chừng thì lượt sau xoá lại (unlink thiếu tệp không lỗi).
            kho_tep().xoa(khoa)
            with giao_dich(ROLE_DICH_VU_AI) as kn:
                kn.execute(sa.text(f"SELECT {ham_danh_dau}(:id)"), {"id": id_})
            so += 1


def xoa_tep() -> dict:
    """Xoá tệp CV của hồ sơ đã ẩn danh và tệp lô nhập hết hạn giữ; trả số tệp đã xoá."""
    kq = {"so_tep_da_xoa": _xoa_theo("ho_so.tep_can_xoa", "ho_so.danh_dau_da_xoa_tep"),
          "so_tep_lo_nhap_da_xoa": _xoa_theo("tuyen_dung.tep_lo_nhap_can_xoa", "tuyen_dung.danh_dau_da_xoa_tep_lo")}
    if any(kq.values()):
        _log.info("xoá tệp hết hạn lưu", extra={"them": kq})
    return kq


def chay() -> dict:
    """Một lượt dọn đầy đủ; trả số đếm để ghi log / phép thử."""
    with giao_dich(ROLE_DICH_VU_AI) as kn:
        r = kn.execute(sa.text("SELECT * FROM core.don_dep_het_han()")).mappings().one()
    kq = {**dict(r), **xoa_tep()}
    if any(kq.values()):
        _log.info("dọn hồ sơ hết hạn lưu", extra={"them": kq})
    return kq


def chay_neu_den_han() -> None:
    """Gọi trong mỗi vòng worker: dọn đầy đủ lúc khởi động rồi mỗi 24 giờ, xoá tệp mỗi 10 phút. Lỗi không làm dừng worker."""
    global _lan_cuoi, _lan_xoa_tep
    bay_gio = time.monotonic()
    try:
        if _lan_cuoi is None or bay_gio - _lan_cuoi >= CHU_KY_GIAY:
            _lan_cuoi = _lan_xoa_tep = bay_gio
            chay()
        elif _lan_xoa_tep is None or bay_gio - _lan_xoa_tep >= CHU_KY_XOA_TEP_GIAY:
            _lan_xoa_tep = bay_gio
            xoa_tep()
    except Exception:   # noqa: BLE001 — dọn lỗi thì lần sau thử lại, không chặn bóc tách / chấm điểm
        _log.exception("lỗi khi dọn hồ sơ hết hạn lưu")
