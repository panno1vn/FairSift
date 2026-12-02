"""Lớp truy cập database: role và danh tính không rò sang request sau trên cùng kết nối."""
from __future__ import annotations

import uuid

import pytest
import sqlalchemy as sa

from sang_loc.csdl import dong_co, giao_dich


def _id(quan_tri, email: str) -> uuid.UUID:
    with quan_tri.connect() as kn:
        return kn.execute(sa.text("SELECT nguoi_dung_id FROM core.nguoi_dung WHERE email = :e"), {"e": email}).scalar_one()


def test_hai_request_lien_tiep_tren_cung_ket_noi_khong_lan_quyen(quan_tri):
    """Phép thử ở phần 4 của docs/ke-hoach-backend.md: Hà rồi Nam trên cùng một kết nối."""
    ha, nam = _id(quan_tri, "ha.pham@email.vn"), _id(quan_tri, "nam.do@email.vn")
    pid = set()
    with giao_dich("dis_ung_vien", ha) as kn:
        pid.add(kn.execute(sa.text("SELECT pg_backend_pid()")).scalar())
        assert kn.execute(sa.text("SELECT count(*) FROM tuyen_dung.don_ung_tuyen")).scalar() >= 1
    with giao_dich("dis_ung_vien", nam) as kn:
        pid.add(kn.execute(sa.text("SELECT pg_backend_pid()")).scalar())
        ids = kn.execute(sa.text("SELECT DISTINCT ung_vien_id FROM tuyen_dung.don_ung_tuyen")).scalars().all()
        assert all(i == kn.execute(sa.text("SELECT core.ung_vien_hien_tai()")).scalar() for i in ids)
        assert kn.execute(sa.text("SELECT count(*) FROM tuyen_dung.don_ung_tuyen d JOIN core.ung_vien u "
                                  "USING (ung_vien_id) WHERE u.nguoi_dung_id = :ha"), {"ha": ha}).scalar() == 0
    # Hết giao dịch: kết nối về lại dis_app trắng quyền, không còn danh tính.
    with dong_co().connect() as kn:
        pid.add(kn.execute(sa.text("SELECT pg_backend_pid()")).scalar())
        assert kn.execute(sa.text("SELECT current_user")).scalar() == "dis_app"
        assert kn.execute(sa.text("SELECT coalesce(current_setting('app.nguoi_dung_id', true), '')")).scalar() == ""
        with pytest.raises(sa.exc.ProgrammingError):
            kn.execute(sa.text("SELECT count(*) FROM tuyen_dung.don_ung_tuyen"))
        kn.rollback()
    assert len(pid) == 1, "phép thử phải chạy trên cùng một kết nối của pool mới có nghĩa"


def test_loi_giua_giao_dich_thi_rollback_va_khong_lo_role(quan_tri):
    ha = _id(quan_tri, "ha.pham@email.vn")
    with pytest.raises(RuntimeError):
        with giao_dich("dis_ung_vien", ha):
            raise RuntimeError("lỗi giữa chừng")
    with dong_co().connect() as kn:
        assert kn.execute(sa.text("SELECT current_user")).scalar() == "dis_app"


def test_role_ngoai_danh_sach_bi_tu_choi():
    for role in ("dis_owner", "postgres", 'dis_app"; DROP TABLE x; --'):
        with pytest.raises(ValueError):
            with giao_dich(role):
                pass
