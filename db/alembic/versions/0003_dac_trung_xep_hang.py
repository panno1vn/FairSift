"""Đặc trưng cho mô hình xếp hạng đọc qua hồ sơ khuyết danh

Revision ID: 0003
Revises: 0002
Ngày tạo: 2026-10-11

- ``ho_so.v_ho_so_khuyet_danh`` thêm cột ``diem_ngoai_ngu`` (điểm quy đổi thang 100
  cao nhất) — nhóm đặc trưng ngoại ngữ của Bảng 9b, mà dịch vụ AI không được đọc
  thẳng ``ho_so.ngoai_ngu_cv``.
- Hàm ``tuyen_dung.dac_trung_xep_hang(uuid)`` (BEGIN ATOMIC, SECURITY INVOKER) và
  ``GRANT EXECUTE`` cho ``dis_dich_vu_ai``. Phép thử phân quyền số 14 kiểm tra hàm
  chỉ phụ thuộc view khuyết danh.

Không có bảng hay chỉ mục nào đổi, nên autogenerate không thấy gì — toàn bộ viết tay
theo ``db/ddl/11_view.sql`` và ``db/ddl/12_phan_quyen.sql``.
"""
from __future__ import annotations

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

_VIEW_DAU = """
SELECT tx.trich_xuat_id,
       cv.cv_id,
       tx.tom_tat,
       tx.do_tin_cay,
       tx.can_kiem_tra_tay,
       tx.phien_ban_mo_hinh_id,
       round(ho_so.so_thang_kinh_nghiem(tx.trich_xuat_id) / 12.0, 1) AS so_nam_kinh_nghiem,
       (SELECT max(bhv.thu_bac)
          FROM ho_so.hoc_van hv
          JOIN danh_muc.bac_hoc_van bhv ON bhv.bac_id = hv.bac_id
         WHERE hv.trich_xuat_id = tx.trich_xuat_id) AS bac_hoc_cao_nhat,
       (SELECT array_agg(hv.chuyen_nganh) FILTER (WHERE hv.chuyen_nganh IS NOT NULL)
          FROM ho_so.hoc_van hv WHERE hv.trich_xuat_id = tx.trich_xuat_id) AS cac_chuyen_nganh,
       (SELECT array_agg(ck.ky_nang_id) FILTER (WHERE ck.ky_nang_id IS NOT NULL)
          FROM ho_so.cv_ky_nang ck WHERE ck.trich_xuat_id = tx.trich_xuat_id) AS cac_ky_nang"""

_VIEW_NGOAI_NGU = """,
       (SELECT max(qd.diem_thang_100)
          FROM ho_so.ngoai_ngu_cv nn
          JOIN danh_muc.quy_doi_ngoai_ngu qd
            ON qd.ngon_ngu_id = nn.ngon_ngu_id
           AND lower(qd.ten_chung_chi) = lower(nn.ten_chung_chi)
           AND nn.diem_chung_chi BETWEEN coalesce(qd.diem_tu, nn.diem_chung_chi)
                                     AND coalesce(qd.diem_den, nn.diem_chung_chi)
         WHERE nn.trich_xuat_id = tx.trich_xuat_id) AS diem_ngoai_ngu"""

_VIEW_CUOI = """
  FROM ho_so.thong_tin_trich_xuat tx
  JOIN ho_so.ho_so_cv cv ON cv.cv_id = tx.cv_id
 WHERE tx.la_ban_moi_nhat
   AND cv.ngay_xoa IS NULL"""

_HAM = """
CREATE FUNCTION tuyen_dung.dac_trung_xep_hang(p_vi_tri_id uuid)
RETURNS TABLE (
  don_id uuid, cv_id uuid, trich_xuat_id uuid,
  kn_yc_bb int, kn_yc_ut int, kn_khop_bb int, kn_khop_ut int, kn_thieu_bb int,
  ti_le_khop_bb numeric, ti_le_khop_ut numeric, ti_le_cv_lien_quan numeric,
  nam_khong_ro int, nam_yc numeric, ti_le_nam numeric, thieu_nam numeric,
  bac_cv numeric, bac_yc numeric, dat_bac int, diem_nn numeric, co_chung_chi int,
  trong_so_ky_nang numeric, trong_so_kinh_nghiem numeric,
  trong_so_hoc_van numeric, trong_so_ngoai_ngu numeric)
LANGUAGE sql STABLE
BEGIN ATOMIC
  WITH yc AS (
    SELECT coalesce(array_agg(t.ky_nang_id) FILTER (WHERE t.loai_tieu_chi = 'ky_nang' AND t.bat_buoc),
                    '{}'::uuid[]) AS bb,
           coalesce(array_agg(t.ky_nang_id) FILTER (WHERE t.loai_tieu_chi = 'ky_nang' AND NOT t.bat_buoc),
                    '{}'::uuid[]) AS ut,
           coalesce(max(t.muc_yeu_cau) FILTER (WHERE t.loai_tieu_chi = 'kinh_nghiem'), 0) AS nam,
           coalesce(max(b.diem_quy_doi) FILTER (WHERE t.loai_tieu_chi = 'hoc_van'), 0) AS bac,
           coalesce(sum(t.trong_so) FILTER (WHERE t.loai_tieu_chi = 'ky_nang'), 0) AS ts_kn,
           coalesce(sum(t.trong_so) FILTER (WHERE t.loai_tieu_chi = 'kinh_nghiem'), 0) AS ts_nam,
           coalesce(sum(t.trong_so) FILTER (WHERE t.loai_tieu_chi = 'hoc_van'), 0) AS ts_hoc,
           coalesce(sum(t.trong_so) FILTER (WHERE t.loai_tieu_chi = 'ngoai_ngu'), 0) AS ts_nn
      FROM tuyen_dung.tieu_chi_sang_loc t
      LEFT JOIN danh_muc.bac_hoc_van b ON b.bac_id = t.bac_id
     WHERE t.vi_tri_id = p_vi_tri_id
  ), hs AS (
    SELECT d.don_id, h.cv_id, h.trich_xuat_id, h.so_nam_kinh_nghiem, h.diem_ngoai_ngu,
           coalesce(bcv.diem_quy_doi, 0) AS bac_cv,
           coalesce(h.cac_ky_nang, '{}'::uuid[]) AS kn
      FROM tuyen_dung.don_ung_tuyen d
      JOIN ho_so.v_ho_so_khuyet_danh h ON h.cv_id = d.cv_id
      LEFT JOIN danh_muc.bac_hoc_van bcv ON bcv.thu_bac = h.bac_hoc_cao_nhat
     WHERE d.vi_tri_id = p_vi_tri_id
  ), dem AS (
    SELECT hs.*, yc.*,
           cardinality(ARRAY(SELECT unnest(hs.kn) INTERSECT SELECT unnest(yc.bb))) AS khop_bb,
           cardinality(ARRAY(SELECT unnest(hs.kn) INTERSECT SELECT unnest(yc.ut))) AS khop_ut,
           cardinality(ARRAY(SELECT unnest(hs.kn) INTERSECT SELECT unnest(yc.bb || yc.ut))) AS khop_tat_ca
      FROM hs CROSS JOIN yc
  )
  SELECT dem.don_id, dem.cv_id, dem.trich_xuat_id,
         cardinality(dem.bb), cardinality(dem.ut), dem.khop_bb, dem.khop_ut,
         cardinality(dem.bb) - dem.khop_bb,
         CASE WHEN cardinality(dem.bb) > 0 THEN dem.khop_bb::numeric / cardinality(dem.bb) ELSE -1 END,
         CASE WHEN cardinality(dem.ut) > 0 THEN dem.khop_ut::numeric / cardinality(dem.ut) ELSE -1 END,
         CASE WHEN cardinality(dem.kn) > 0 THEN dem.khop_tat_ca::numeric / cardinality(dem.kn) ELSE 0 END,
         (dem.so_nam_kinh_nghiem IS NULL)::int,
         dem.nam,
         CASE WHEN dem.nam > 0 THEN least(coalesce(dem.so_nam_kinh_nghiem, 0) / dem.nam, 1) ELSE 1 END,
         greatest(dem.nam - coalesce(dem.so_nam_kinh_nghiem, 0), 0),
         dem.bac_cv, dem.bac, (dem.bac_cv >= dem.bac)::int,
         coalesce(dem.diem_ngoai_ngu, 0), (dem.diem_ngoai_ngu IS NOT NULL)::int,
         dem.ts_kn, dem.ts_nam, dem.ts_hoc, dem.ts_nn
    FROM dem;
END
"""

_GHI_CHU_VIEW = ("COMMENT ON VIEW ho_so.v_ho_so_khuyet_danh IS 'Hồ sơ đã che thông tin nhân khẩu "
                 "học; dịch vụ AI chỉ được chấm điểm trên view này'")


def upgrade() -> None:
    # Thêm cột ở CUỐI nên CREATE OR REPLACE được, không phải xoá view.
    op.execute("CREATE OR REPLACE VIEW ho_so.v_ho_so_khuyet_danh AS"
               + _VIEW_DAU + _VIEW_NGOAI_NGU + _VIEW_CUOI)
    op.execute(_HAM)
    op.execute("COMMENT ON FUNCTION tuyen_dung.dac_trung_xep_hang(uuid) IS 'Đặc trưng Bảng 9b cho "
               "mỗi đơn của vị trí; chỉ đọc hồ sơ qua v_ho_so_khuyet_danh (phép thử phân quyền 14)'")
    op.execute("REVOKE ALL ON FUNCTION tuyen_dung.dac_trung_xep_hang(uuid) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION tuyen_dung.dac_trung_xep_hang(uuid) TO dis_dich_vu_ai")


def downgrade() -> None:
    op.execute("DROP FUNCTION tuyen_dung.dac_trung_xep_hang(uuid)")
    # Bỏ cột thì CREATE OR REPLACE không làm được — xoá view, dựng lại, cấp lại quyền.
    op.execute("DROP VIEW ho_so.v_ho_so_khuyet_danh")
    op.execute("CREATE VIEW ho_so.v_ho_so_khuyet_danh AS" + _VIEW_DAU + _VIEW_CUOI)
    op.execute(_GHI_CHU_VIEW)
    op.execute("GRANT SELECT ON ho_so.v_ho_so_khuyet_danh TO dis_dich_vu_ai")
