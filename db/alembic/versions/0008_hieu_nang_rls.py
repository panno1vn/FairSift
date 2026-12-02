"""Hiệu năng RLS: phạm vi phòng ban tính một lần; hàm hỗ trợ RLS thuộc dis_owner

Revision ID: 0008
Revises: 0007
Ngày tạo: 2026-10-15

Đo bảng xếp hạng 1.000 hồ sơ bằng role chuyên viên: 11 giây (bỏ qua RLS: 10 ms). Nguyên nhân: trong
``don_trong_pham_vi`` / ``co_the_xem_ung_vien`` / ``co_the_xem_cv``, bộ lập kế hoạch đặt
``core.trong_pham_vi(vt.phong_ban_id)`` lên phép quét TOÀN BỘ bảng vị trí trước khi join — kiểm một
đơn là chạy hàm cho mọi tin (1.026 lần gọi ``don_trong_pham_vi`` kéo theo 29.390 lần
``trong_pham_vi``). Chi phí tăng theo số đơn × số tin.

Sửa: ``core.pham_vi_mang()`` trả phạm vi thành MỘT mảng (NULL = không giới hạn), các hàm hỗ trợ tính
mảng đó một lần rồi so ``= ANY``. Cùng ngữ nghĩa, cùng chữ ký; 24 phép thử phân quyền không đổi.
Kết quả: truy vấn ~0,9 giây, API trả 1.000 dòng ~1,0 giây (yêu cầu phi chức năng: dưới 2 giây).

Kèm theo: 8 hàm hỗ trợ RLS trước đây thuộc superuser chạy cài đặt (``13_rls.sql`` chạy bằng
superuser) — hàm SECURITY DEFINER thì chạy với toàn quyền của chủ hàm. Chuyển chủ sang ``dis_owner``
(chủ các bảng: vẫn đọc được mọi dòng, không hơn). Hạ cấp không trả chủ về superuser.
"""
from __future__ import annotations

from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

HAM_HO_TRO = ("trong_pham_vi(uuid)", "co_the_xem_ung_vien(uuid)", "co_the_xem_cv(uuid)", "cv_cua_toi(uuid)",
              "trich_xuat_cua_toi(uuid)", "trich_xuat_trong_pham_vi(uuid)", "don_cua_toi(uuid)",
              "don_trong_pham_vi(uuid)")
ROLE_GOI = "dis_ung_vien, dis_tuyen_dung, dis_truong_bo_phan, dis_quan_tri, dis_dich_vu_ai, dis_bao_cao"


def upgrade() -> None:
    # env.py chạy migration bằng dis_owner; đổi chủ hàm của superuser thì phải là superuser.
    op.execute("RESET ROLE")
    for ham in HAM_HO_TRO:
        op.execute(f"ALTER FUNCTION core.{ham} OWNER TO dis_owner")
    op.execute("SET ROLE dis_owner")
    op.execute(r"""
CREATE OR REPLACE FUNCTION core.pham_vi_mang()
RETURNS uuid[]
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = core, pg_catalog
AS $$
  SELECT array_agg(DISTINCT ndvt.pham_vi_phong_ban_id)
    FROM core.nguoi_dung_vai_tro ndvt
   WHERE ndvt.nguoi_dung_id = core.nguoi_dung_hien_tai()
     AND ndvt.pham_vi_phong_ban_id IS NOT NULL
     AND ndvt.hieu_luc_tu <= now()
     AND (ndvt.hieu_luc_den IS NULL OR ndvt.hieu_luc_den > now())
$$;

CREATE OR REPLACE FUNCTION core.trong_pham_vi(p_phong_ban_id uuid)
RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = core, pg_catalog
AS $$
  SELECT s.pv IS NULL OR p_phong_ban_id = ANY (s.pv) FROM (SELECT core.pham_vi_mang() AS pv) s
$$;

CREATE OR REPLACE FUNCTION core.co_the_xem_ung_vien(p_ung_vien_id uuid)
RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = core, tuyen_dung, pg_catalog
AS $$
  SELECT EXISTS (
    SELECT 1
      FROM tuyen_dung.don_ung_tuyen d
      JOIN tuyen_dung.vi_tri_tuyen_dung vt ON vt.vi_tri_id = d.vi_tri_id
     WHERE d.ung_vien_id = p_ung_vien_id
       AND (s.pv IS NULL OR vt.phong_ban_id = ANY (s.pv)))
    FROM (SELECT core.pham_vi_mang() AS pv) s
$$;

CREATE OR REPLACE FUNCTION core.co_the_xem_cv(p_cv_id uuid)
RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = core, tuyen_dung, pg_catalog
AS $$
  SELECT EXISTS (
    SELECT 1
      FROM tuyen_dung.don_ung_tuyen d
      JOIN tuyen_dung.vi_tri_tuyen_dung vt ON vt.vi_tri_id = d.vi_tri_id
     WHERE d.cv_id = p_cv_id
       AND (s.pv IS NULL OR vt.phong_ban_id = ANY (s.pv)))
    FROM (SELECT core.pham_vi_mang() AS pv) s
$$;

CREATE OR REPLACE FUNCTION core.don_trong_pham_vi(p_don_id uuid)
RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = core, tuyen_dung, pg_catalog
AS $$
  SELECT EXISTS (SELECT 1
                   FROM tuyen_dung.don_ung_tuyen d
                   JOIN tuyen_dung.vi_tri_tuyen_dung vt ON vt.vi_tri_id = d.vi_tri_id
                  WHERE d.don_id = p_don_id
                    AND (s.pv IS NULL OR vt.phong_ban_id = ANY (s.pv)))
    FROM (SELECT core.pham_vi_mang() AS pv) s
$$;
""")
    op.execute("REVOKE ALL ON FUNCTION core.pham_vi_mang() FROM PUBLIC")
    op.execute(f"GRANT EXECUTE ON FUNCTION core.pham_vi_mang() TO {ROLE_GOI}")


def downgrade() -> None:
    op.execute(r"""
CREATE OR REPLACE FUNCTION core.trong_pham_vi(p_phong_ban_id uuid)
RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = core, pg_catalog
AS $$
  SELECT NOT EXISTS (SELECT 1 FROM core.pham_vi_phong_ban())
      OR p_phong_ban_id IN (SELECT * FROM core.pham_vi_phong_ban())
$$;

CREATE OR REPLACE FUNCTION core.co_the_xem_ung_vien(p_ung_vien_id uuid)
RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = core, tuyen_dung, pg_catalog
AS $$
  SELECT EXISTS (
    SELECT 1
      FROM tuyen_dung.don_ung_tuyen d
      JOIN tuyen_dung.vi_tri_tuyen_dung vt ON vt.vi_tri_id = d.vi_tri_id
     WHERE d.ung_vien_id = p_ung_vien_id
       AND core.trong_pham_vi(vt.phong_ban_id))
$$;

CREATE OR REPLACE FUNCTION core.co_the_xem_cv(p_cv_id uuid)
RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = core, tuyen_dung, pg_catalog
AS $$
  SELECT EXISTS (
    SELECT 1
      FROM tuyen_dung.don_ung_tuyen d
      JOIN tuyen_dung.vi_tri_tuyen_dung vt ON vt.vi_tri_id = d.vi_tri_id
     WHERE d.cv_id = p_cv_id
       AND core.trong_pham_vi(vt.phong_ban_id))
$$;

CREATE OR REPLACE FUNCTION core.don_trong_pham_vi(p_don_id uuid)
RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = core, tuyen_dung, pg_catalog
AS $$
  SELECT EXISTS (SELECT 1
                   FROM tuyen_dung.don_ung_tuyen d
                   JOIN tuyen_dung.vi_tri_tuyen_dung vt ON vt.vi_tri_id = d.vi_tri_id
                  WHERE d.don_id = p_don_id
                    AND core.trong_pham_vi(vt.phong_ban_id))
$$;
""")
    op.execute("DROP FUNCTION core.pham_vi_mang()")
