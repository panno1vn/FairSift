"""Ghi log ra stdout (12-factor): JSON ở production để gom bằng Loki / ELK, chữ thường khi phát triển.

Không bao giờ ghi nội dung CV, mật khẩu hay token vào log. Log chỉ chứa mã định danh (uuid),
mã trạng thái và thời gian xử lý.
"""
from __future__ import annotations

import contextvars
import json
import logging
import sys
import time

#: Mã của request đang xử lý, gắn vào mọi dòng log để lần theo một lượt gọi.
ma_yeu_cau: contextvars.ContextVar[str] = contextvars.ContextVar("ma_yeu_cau", default="-")


class _DinhDangJson(logging.Formatter):
    def format(self, ban_ghi: logging.LogRecord) -> str:
        d = {
            "luc": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(ban_ghi.created))
                   + f".{int(ban_ghi.msecs):03d}Z",
            "muc": ban_ghi.levelname,
            "nguon": ban_ghi.name,
            "ma_yeu_cau": ma_yeu_cau.get(),
            "thong_diep": ban_ghi.getMessage(),
        }
        for k, v in getattr(ban_ghi, "them", {}).items():
            d.setdefault(k, v)      # không đè các trường chuẩn (luc, muc, nguon…)
        if ban_ghi.exc_info:
            d["loi"] = self.formatException(ban_ghi.exc_info)
        return json.dumps(d, ensure_ascii=False, default=str)


def cai_dat(muc: str = "INFO", json_log: bool = True) -> None:
    xu_ly = logging.StreamHandler(sys.stdout)
    xu_ly.setFormatter(_DinhDangJson() if json_log else logging.Formatter(
        "%(asctime)s %(levelname)-7s %(name)s: %(message)s"))
    goc = logging.getLogger()
    goc.handlers[:] = [xu_ly]
    goc.setLevel(muc.upper())
    # uvicorn tự ghi access log riêng; dùng middleware của mình thay thế để có ma_yeu_cau.
    logging.getLogger("uvicorn.access").disabled = True


def log(ten: str) -> logging.Logger:
    return logging.getLogger(f"sang_loc.{ten}")
