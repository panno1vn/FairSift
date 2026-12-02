"""Role sao lưu đọc được bảng có RLS — pg_dump chạy được

Revision ID: 0013
Revises: 0012
Ngày tạo: 2026-10-19

``dis_sao_luu`` có ``pg_read_all_data`` nhưng role đó không vượt Row Level Security: pg_dump (mặc định
``row_security = off``) dừng ở bảng có chính sách đầu tiên — "query would be affected by row-level security policy for
table ma_xac_thuc". Thêm ``BYPASSRLS``; quyền vẫn chỉ đọc (phép thử phân quyền 29). Thuộc tính của role cấp cụm, chỉ
superuser đặt được (như 0009, 0011: ``RESET ROLE`` rồi trả về ``dis_owner``).
"""
from __future__ import annotations

from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("RESET ROLE")
    op.execute("ALTER ROLE dis_sao_luu BYPASSRLS")
    op.execute("SET ROLE dis_owner")


def downgrade() -> None:
    op.execute("RESET ROLE")
    op.execute("ALTER ROLE dis_sao_luu NOBYPASSRLS")
    op.execute("SET ROLE dis_owner")
