"""Phép thử chạy trên database thử riêng, KHÔNG phải database thật:

    DB=sang_loc_cv_thu ./db/install.sh --lam-lai --co-du-lieu-mau     # từ thư mục gốc repo
    cd backend && ../.venv/bin/python -m pytest

Mỗi phép thử tự tạo dữ liệu riêng (email, mã tin ngẫu nhiên) nên chạy lại nhiều lần được mà
không cần dựng lại database. Kết nối quản trị (superuser qua socket, để dọn dữ liệu và kiểm tra
chéo) đọc từ SANG_LOC_THU_CSDL_QUAN_TRI.
"""
from __future__ import annotations

import io
import os
import sys
import tempfile
import uuid
from pathlib import Path

import pytest

DB_THU = os.environ.get("SANG_LOC_THU_DB", "sang_loc_cv_thu")
os.environ.setdefault("SANG_LOC_MOI_TRUONG", "kiem_thu")
os.environ.setdefault("SANG_LOC_CSDL_URL",
                      f"postgresql+psycopg://dis_app:doi_mat_khau_nay_khi_trien_khai@127.0.0.1:5432/{DB_THU}")
# Thư mục tệp cố định theo database thử: database giữ đơn của các lần chạy trước, tệp cũng phải còn.
os.environ.setdefault("SANG_LOC_THU_MUC_TEP", str(Path.home() / ".cache" / "sang_loc_thu" / DB_THU / "tep"))
os.environ.setdefault("SANG_LOC_COOKIE_AN_TOAN", "false")
os.environ.setdefault("SANG_LOC_LOG_JSON", "false")
os.environ.setdefault("SANG_LOC_MUC_LOG", "WARNING")
os.environ.setdefault("SANG_LOC_CSDL_POOL", "2")
os.environ.setdefault("SANG_LOC_CSDL_POOL_THEM", "2")
os.environ.setdefault("SANG_LOC_THU_MUC_MO_HINH",
                      str(Path(__file__).resolve().parents[1] / "mo_hinh" / "cham-diem-v3"))
os.environ.setdefault("SANG_LOC_THU_MUC_DEM", tempfile.mkdtemp(prefix="sang_loc_dem_"))
os.environ.setdefault("SANG_LOC_TEP_NHIP", str(Path(tempfile.mkdtemp(prefix="sang_loc_nhip_")) / "nhip"))
QUAN_TRI_URL = os.environ.get("SANG_LOC_THU_CSDL_QUAN_TRI", f"postgresql+psycopg:///{DB_THU}")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import sqlalchemy as sa  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

MAT_KHAU_MAU = "MatKhau@123"   # db/seed.py


@pytest.fixture(scope="session")
def quan_tri() -> sa.Engine:
    """Kết nối superuser để chuẩn bị / kiểm tra chéo. Không dùng thay cho API."""
    return sa.create_engine(QUAN_TRI_URL)


@pytest.fixture(scope="session")
def ung_dung():
    from sang_loc.api.ung_dung import ung_dung_api
    return ung_dung_api


@pytest.fixture
def client(ung_dung) -> TestClient:
    return TestClient(ung_dung)


@pytest.fixture(autouse=True)
def _xoa_dem_tan_suat():
    """Mọi yêu cầu của TestClient đến từ cùng một "máy": xoá bộ đếm giới hạn tần suất giữa các phép thử."""
    from sang_loc.api.tan_suat import xoa_dem
    xoa_dem()


def dang_nhap(client: TestClient, email: str, mat_khau: str = MAT_KHAU_MAU, vai_tro: str | None = None) -> dict:
    r = client.post("/xac-thuc/dang-nhap", json={"email": email, "mat_khau": mat_khau, "vai_tro": vai_tro})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def dang_ky(client: TestClient, ten: str = "Ứng Viên Thử") -> tuple[dict, str]:
    email = f"uv.{uuid.uuid4().hex[:10]}@email.vn"
    r = client.post("/xac-thuc/dang-ky", json={"ho_ten": ten, "email": email,
                                               "mat_khau": "MatKhauRatDai@2026", "dong_y_xu_ly_dlcn": True})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}, email


def tep_docx(van_ban: str) -> bytes:
    import docx
    d = docx.Document()
    for dong in van_ban.split("\n"):
        d.add_paragraph(dong)
    b = io.BytesIO()
    d.save(b)
    return b.getvalue()


@pytest.fixture
def cv_mau() -> bytes:
    return tep_docx("Lập trình viên Backend\nKinh nghiệm: 4 năm làm việc với Python, Django, PostgreSQL\n"
                    "Học vấn: Cử nhân Công nghệ thông tin, Đại học Bách khoa\nTOEIC 750\n"
                    "Kỹ năng: Python, Django, PostgreSQL, Docker, Git")
