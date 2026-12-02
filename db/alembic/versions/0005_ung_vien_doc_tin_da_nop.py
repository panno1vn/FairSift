"""Ứng viên đọc được tin mình đã nộp sau khi tin đóng

Revision ID: 0005
Revises: 0004
Ngày tạo: 2026-10-11

Trước revision này RLS của ``dis_ung_vien`` trên ``vi_tri_tuyen_dung`` chỉ cho thấy tin
``dang_dang``, nên trang "Hồ sơ của tôi" (``v_ket_qua_cua_toi``, Hình 17) mất tên vị trí khi
tin tạm dừng hoặc đóng. Thêm chính sách ``vt_da_nop`` — phép thử phân quyền số 16.
Không đổi bảng; viết tay theo ``db/ddl/13_rls.sql``.
"""
from __future__ import annotations

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE POLICY vt_da_nop ON tuyen_dung.vi_tri_tuyen_dung
          FOR SELECT TO dis_ung_vien
          USING (EXISTS (SELECT 1 FROM tuyen_dung.don_ung_tuyen d
                          WHERE d.vi_tri_id = vi_tri_tuyen_dung.vi_tri_id
                            AND d.ung_vien_id = core.ung_vien_hien_tai()))
    """)


def downgrade() -> None:
    op.execute("DROP POLICY vt_da_nop ON tuyen_dung.vi_tri_tuyen_dung")
