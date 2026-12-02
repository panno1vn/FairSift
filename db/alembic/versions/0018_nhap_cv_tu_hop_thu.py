"""Nhập CV từ hộp thư tuyển dụng

Revision ID: 0018
Revises: 0017
Ngày tạo: 2026-11-27

``tuyen_dung.nhan_cv_tu_hop_thu``: worker đọc hộp thư (IMAP), mỗi thư có mã tin trong tiêu đề thành một lô nhập nguồn
``email`` đứng tên người tạo tin, bỏ tệp đã nhận ở tin đó, báo người tạo tin. Chỉ ``dis_dich_vu_ai`` được gọi. Phép thử
phân quyền 37.
"""
from __future__ import annotations

from alembic import op

revision = "0018"
down_revision = "0017"
branch_labels = None
depends_on = None

HAM = r"""
CREATE OR REPLACE FUNCTION tuyen_dung.nhan_cv_tu_hop_thu(p_ma_vi_tri text, p_ngay_thu timestamptz, p_tep jsonb)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = tuyen_dung, core, pg_catalog
AS $$
DECLARE
  vt record;
  v_lo uuid;
  v_moi jsonb;
  v_trung jsonb;
  v_n int;
BEGIN
  SELECT v.vi_tri_id, v.tieu_de, v.trang_thai, v.nguoi_tao_id INTO vt
    FROM tuyen_dung.vi_tri_tuyen_dung v WHERE upper(v.ma_vi_tri) = upper(btrim(p_ma_vi_tri));
  IF NOT FOUND THEN
    RETURN jsonb_build_object('loi', 'khong_tim_thay_tin');
  END IF;
  IF vt.trang_thai NOT IN ('dang_dang', 'tam_dung') THEN
    RETURN jsonb_build_object('loi', 'tin_khong_nhan_ho_so', 'vi_tri_id', vt.vi_tri_id);
  END IF;
  IF jsonb_typeof(p_tep) <> 'array' OR jsonb_array_length(p_tep) = 0 THEN
    RETURN jsonb_build_object('loi', 'khong_co_tep', 'vi_tri_id', vt.vi_tri_id);
  END IF;
  -- Tách tệp mới / tệp đã nhận ở tin này (còn giữ tệp). Trong cùng một thư worker đã bỏ trùng.
  SELECT coalesce(jsonb_agg(t.x ORDER BY t.i) FILTER (WHERE NOT t.trung), '[]'),
         coalesce(jsonb_agg(t.x ->> 'khoa_luu_tru') FILTER (WHERE t.trung), '[]')
    INTO v_moi, v_trung
    FROM (SELECT e.x, e.i,
                 EXISTS (SELECT 1 FROM tuyen_dung.dong_lo_nhap d
                           JOIN tuyen_dung.lo_nhap_cv lo ON lo.lo_id = d.lo_id
                          WHERE lo.vi_tri_id = vt.vi_tri_id AND d.ngay_xoa_tep IS NULL
                            AND d.ma_bam_tep = decode(e.x ->> 'ma_bam_tep', 'hex')) AS trung
            FROM jsonb_array_elements(p_tep) WITH ORDINALITY e(x, i)) t;
  v_n := jsonb_array_length(v_moi);
  IF v_n = 0 THEN
    RETURN jsonb_build_object('loi', 'trung_tep', 'vi_tri_id', vt.vi_tri_id, 'tep_trung', v_trung);
  END IF;

  INSERT INTO tuyen_dung.lo_nhap_cv (vi_tri_id, nguon_ung_tuyen, nguoi_nhap_id, so_tep, ghi_chu)
  VALUES (vt.vi_tri_id, 'email', vt.nguoi_tao_id, v_n,
          'Hộp thư tuyển dụng — thư nhận lúc '
          || to_char(p_ngay_thu AT TIME ZONE 'Asia/Ho_Chi_Minh', 'HH24:MI DD/MM/YYYY'))
  RETURNING lo_id INTO v_lo;
  INSERT INTO tuyen_dung.dong_lo_nhap (lo_id, thu_tu, ten_tep, khoa_luu_tru, dinh_dang, kich_thuoc_byte, ma_bam_tep)
  SELECT v_lo, e.i, left(e.x ->> 'ten_tep', 200), e.x ->> 'khoa_luu_tru',
         (e.x ->> 'dinh_dang')::ho_so.e_dinh_dang_cv, (e.x ->> 'kich_thuoc_byte')::int, decode(e.x ->> 'ma_bam_tep', 'hex')
    FROM jsonb_array_elements(v_moi) WITH ORDINALITY e(x, i);

  INSERT INTO core.thong_bao (nguoi_dung_id, loai_thong_bao, tieu_de, noi_dung, lien_ket)
  VALUES (vt.nguoi_tao_id, 'ho_so', 'CV mới từ hộp thư — ' || vt.tieu_de,
          format('%s tệp đính kèm đang được đọc. Xem, sửa liên hệ rồi xác nhận ở thẻ Nhập CV.', v_n),
          '/tin/' || vt.vi_tri_id || '/nhap-cv');
  RETURN jsonb_build_object('lo_id', v_lo, 'vi_tri_id', vt.vi_tri_id, 'so_tep', v_n, 'tep_trung', v_trung);
END $$;

COMMENT ON FUNCTION tuyen_dung.nhan_cv_tu_hop_thu(text, timestamptz, jsonb) IS
  'Worker đọc hộp thư: một thư có mã tin → một lô nhập nguồn email đứng tên người tạo tin, bỏ tệp đã nhận, báo người tạo tin';
"""

CHU_KY = "tuyen_dung.nhan_cv_tu_hop_thu(text, timestamptz, jsonb)"


def upgrade() -> None:
    op.execute(HAM)
    op.execute(f"REVOKE ALL ON FUNCTION {CHU_KY} FROM PUBLIC")
    op.execute(f"GRANT EXECUTE ON FUNCTION {CHU_KY} TO dis_dich_vu_ai")


def downgrade() -> None:
    op.execute(f"DROP FUNCTION {CHU_KY}")
