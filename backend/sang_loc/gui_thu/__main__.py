"""Tiến trình gửi thư:  ``python -m sang_loc.gui_thu``

Vòng lặp như worker AI: gửi hết thư đến hạn → nghỉ. SIGTERM / SIGINT: gửi xong thư đang dở rồi thoát. Mỗi vòng ghi
nhịp tim vào ``SANG_LOC_TEP_NHIP_THU``; ``python -m sang_loc.gui_thu --kiem-tra-nhip`` dùng cho healthcheck.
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
from . import mot_vong

_log = log("gui_thu")
TEP_NHIP = Path(os.environ.get("SANG_LOC_TEP_NHIP_THU", "/tmp/sang_loc_gui_thu.nhip"))
_dung = False


def _bat_tin_hieu(*_):
    global _dung
    _dung = True
    _log.info("nhận tín hiệu dừng — gửi xong thư đang dở rồi thoát")


def main() -> int:
    ap = argparse.ArgumentParser(description="Tiến trình gửi thư của hệ thống sàng lọc CV")
    ap.add_argument("--mot-lan", action="store_true", help="chạy một vòng rồi thoát (dùng khi thử)")
    ap.add_argument("--kiem-tra-nhip", action="store_true", help="healthcheck: nhịp tim gần đây không")
    a = ap.parse_args()
    if a.kiem_tra_nhip:
        try:
            return 0 if time.time() - TEP_NHIP.stat().st_mtime < 120 else 1
        except FileNotFoundError:
            return 1

    ch = cau_hinh()
    cai_dat(ch.muc_log, ch.log_json)
    signal.signal(signal.SIGTERM, _bat_tin_hieu)
    signal.signal(signal.SIGINT, _bat_tin_hieu)
    if not ch.smtp_host:
        _log.warning("chưa đặt SANG_LOC_SMTP_HOST — thư nằm lại hàng đợi, không gửi")
    _log.info("tiến trình gửi thư bắt đầu")
    while not _dung:
        try:
            so = mot_vong(ch, dung=lambda: _dung)
        except Exception:   # noqa: BLE001 — mất kết nối database…: nghỉ rồi thử lại
            _log.exception("vòng gửi thư lỗi")
            so = 0
        TEP_NHIP.touch()
        if a.mot_lan:
            break
        if so == 0:
            time.sleep(ch.gui_thu_nghi_giay)
    _log.info("tiến trình gửi thư dừng")
    return 0


if __name__ == "__main__":
    sys.exit(main())
