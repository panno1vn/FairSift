"""Lưu tệp CV gốc.

Đợt 1 lưu trên đĩa cục bộ (một volume Docker dùng chung giữa API và worker), quyền 0700 / 0600.
Khoá lưu trữ (``ho_so_cv.khoa_luu_tru``) là ``cv/<uuid>.<đuôi>`` — không chứa tên người hay tên
tệp gốc, nên lộ danh sách khoá cũng không lộ ai đã nộp. Muốn chuyển sang kho đối tượng (S3,
MinIO) thì viết thêm một lớp có ba hàm ``luu`` / ``doc`` / ``xoa`` như ``KhoTepCucBo``.
"""
from __future__ import annotations

import io
import os
import re
import tempfile
import uuid
import zipfile
from functools import lru_cache
from pathlib import Path

from .cau_hinh import cau_hinh

_KHOA = re.compile(r"^cv/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\.(pdf|docx|png|jpg)$")


def dinh_dang_tep(du_lieu: bytes) -> str | None:
    """pdf / docx / png / jpg theo chữ ký đầu tệp (không tin đuôi tên tệp); không nhận ra thì ``None``."""
    if du_lieu.startswith(b"%PDF-"):
        return "pdf"
    if du_lieu.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if du_lieu.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if du_lieu.startswith(b"PK\x03\x04"):
        try:
            with zipfile.ZipFile(io.BytesIO(du_lieu)) as z:
                if "word/document.xml" in z.namelist():
                    return "docx"
        except zipfile.BadZipFile:
            pass
    return None


def khoa_moi(duoi: str) -> str:
    return f"cv/{uuid.uuid4()}.{duoi}"


class KhoTepCucBo:
    def __init__(self, thu_muc: Path):
        self.goc = Path(thu_muc)

    def _duong_dan(self, khoa: str) -> Path:
        if not _KHOA.match(khoa):   # chặn ../ và mọi khoá không do hệ thống sinh
            raise ValueError("khoá lưu trữ không hợp lệ")
        return self.goc / khoa

    def luu(self, khoa: str, du_lieu: bytes) -> None:
        dich = self._duong_dan(khoa)
        dich.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        # Ghi vào tệp tạm rồi đổi tên: worker không bao giờ đọc phải tệp ghi dở.
        fd, tam = tempfile.mkstemp(dir=dich.parent, prefix=".tam-")
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(du_lieu)
                f.flush()
                os.fsync(f.fileno())
            os.chmod(tam, 0o600)
            os.replace(tam, dich)
        except BaseException:
            Path(tam).unlink(missing_ok=True)
            raise

    def doc(self, khoa: str) -> bytes:
        return self._duong_dan(khoa).read_bytes()

    def xoa(self, khoa: str) -> None:
        self._duong_dan(khoa).unlink(missing_ok=True)


@lru_cache
def kho_tep() -> KhoTepCucBo:
    return KhoTepCucBo(cau_hinh().thu_muc_tep)
