"""Worker AI chạy nền:  ``python -m sang_loc.worker``

Vòng lặp: đọc hộp thư tuyển dụng (nếu cấu hình, mỗi 2 phút) → trả lại việc quá hạn → đọc liên hệ các tệp của lô nhập CV → bóc tách hết tệp trong hàng đợi → chấm các
vị trí có đơn đang chờ → nghỉ. Hàng đợi là chính các bảng PostgreSQL (``FOR UPDATE SKIP LOCKED``), không cần Redis/RabbitMQ;
chạy nhiều bản sao worker song song được.

SIGTERM / SIGINT: làm xong việc đang dở rồi thoát (Docker ``stop`` chờ mặc định 10 giây — đặt
``stop_grace_period`` dài hơn thời gian OCR một CV). Mỗi vòng ghi nhịp tim vào ``SANG_LOC_TEP_NHIP``;
``python -m sang_loc.worker --kiem-tra-nhip`` dùng cho healthcheck.
"""
from __future__ import annotations

import argparse
import os
import signal
import sys
import time
from pathlib import Path

from ..cau_hinh import cau_hinh
from ..nhat_ky import cai_dat, log

_log = log("worker")
TEP_NHIP = Path(os.environ.get("SANG_LOC_TEP_NHIP", "/tmp/sang_loc_worker.nhip"))
_dung = False


def _bat_tin_hieu(*_):
    global _dung
    _dung = True
    _log.info("nhận tín hiệu dừng — làm xong việc đang dở rồi thoát")


def mot_vong(tn) -> int:
    """Một vòng làm việc; trả số việc đã làm (0 = hàng đợi rỗng)."""
    from . import doc_hop_thu, doc_lien_he, don_dep
    from .boc_tach import nhan_viec, tra_lai_qua_han, xu_ly
    from .cham_diem import cham_vi_tri, vi_tri_can_cham

    don_dep.chay_neu_den_han()        # Luật BVDLCN 2025: hồ sơ hết hạn lưu — mỗi 24 giờ một lần
    doc_hop_thu.chay_neu_den_han()    # thư có mã tin → lô nhập CV (chưa đặt SANG_LOC_IMAP_HOST thì bỏ qua)
    viec_lam = 0
    tra_lai_qua_han(tn.ch.worker_qua_han_phut)
    doc_lien_he.tra_lai_qua_han(tn.ch.worker_qua_han_phut)
    # Lô nhập CV trước: chuyên viên đang chờ trên màn hình kết quả lô, và chỉ cần đọc liên hệ (nhanh hơn bóc tách).
    while not _dung:
        dong = doc_lien_he.nhan_viec()
        if dong is None:
            break
        doc_lien_he.xu_ly(tn, dong)
        viec_lam += 1
    while not _dung:
        viec = nhan_viec()
        if viec is None:
            break
        xu_ly(tn, viec)
        viec_lam += 1
    for vi_tri_id in vi_tri_can_cham():
        if _dung:
            break
        try:
            viec_lam += cham_vi_tri(tn, vi_tri_id)
        except Exception:   # noqa: BLE001 — một vị trí lỗi không được chặn các vị trí khác
            _log.exception("lỗi khi chấm vị trí %s", vi_tri_id)
    return viec_lam


def main() -> int:
    ap = argparse.ArgumentParser(description="Worker AI của hệ thống sàng lọc CV")
    ap.add_argument("--mot-lan", action="store_true", help="chạy một vòng rồi thoát (dùng khi thử)")
    ap.add_argument("--kiem-tra-nhip", action="store_true", help="healthcheck: nhịp tim gần đây không")
    a = ap.parse_args()
    if a.kiem_tra_nhip:
        try:
            con_song = time.time() - TEP_NHIP.stat().st_mtime < 300
        except FileNotFoundError:
            con_song = False
        return 0 if con_song else 1

    ch = cau_hinh()
    cai_dat(ch.muc_log, ch.log_json)
    signal.signal(signal.SIGTERM, _bat_tin_hieu)
    signal.signal(signal.SIGINT, _bat_tin_hieu)
    from .tai_nguyen import TaiNguyen
    tn = TaiNguyen(ch)
    _log.info("worker bắt đầu")
    while not _dung:
        try:
            so = mot_vong(tn)
        except Exception:   # noqa: BLE001 — mất kết nối database…: nghỉ rồi thử lại, không chết hẳn
            _log.exception("vòng làm việc lỗi")
            so = 0
        TEP_NHIP.touch()
        if a.mot_lan:
            break
        if so == 0:
            time.sleep(ch.worker_nghi_giay)
    _log.info("worker dừng")
    return 0


if __name__ == "__main__":
    sys.exit(main())
