"""Kết quả sau phỏng vấn chỉ qua quyết định tuyển dụng; căn cứ Luật Bảo vệ dữ liệu cá nhân 2025

Revision ID: 0019
Revises: 0018
Ngày tạo: 2026-11-30

Rà soát nghiệp vụ trước buổi bảo vệ (``docs/Ra_soat_nghiep_vu.md``, L3): chuyên viên chuyển được đơn
``da_phong_van → khong_trung_tuyen`` bằng một cú bấm, không quyết định, không lý do — trong khi trưởng bộ phận phải ra
quyết định. Bỏ mũi tên đó khỏi quyền chuyên viên, và trigger ``tuyen_dung.kiem_tra_trang_thai_don()`` đòi dòng
``quyet_dinh_tuyen_dung`` (ket_qua = khong_trung_tuyen) như đã đòi với trúng tuyển. Loại ở vòng hồ sơ
(``da_cham_diem → khong_trung_tuyen``) không đổi. Bảng mũi tên ``backend/sang_loc/trang_thai.py`` sửa cùng lúc; phép thử
phân quyền 20.

L1: Nghị định 13/2023 đã được thay bằng Luật 91/2025/QH15 và Nghị định 356/2025/NĐ-CP (hiệu lực 01/01/2026) — sửa chú
thích cột ``ho_so.ho_so_cv.ngay_xoa_tep``.
"""
from __future__ import annotations

from alembic import op

revision = "0019"
down_revision = "0018"
branch_labels = None
depends_on = None

HAM_MOI = r"""
CREATE OR REPLACE FUNCTION tuyen_dung.kiem_tra_trang_thai_don()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = tuyen_dung, pg_catalog
AS $$
DECLARE
  v_canh text;
  v_dang_xu_ly text[] := ARRAY['moi_nop', 'dang_sang_loc', 'da_cham_diem', 'can_kiem_tra_tay',
                               'vao_vong_phong_van', 'da_phong_van'];
  -- Chuyên viên không có mũi tên nào rời da_phong_van (0019): kết quả sau phỏng vấn là quyết định của trưởng bộ phận.
  v_chuyen_vien text[] := ARRAY['da_cham_diem>vao_vong_phong_van', 'da_cham_diem>khong_trung_tuyen',
                                'can_kiem_tra_tay>dang_sang_loc', 'vao_vong_phong_van>da_phong_van',
                                'vao_vong_phong_van>khong_phan_hoi', 'trung_tuyen>ung_vien_tu_choi'];
  v_hop_le boolean;
BEGIN
  IF current_user NOT IN ('dis_ung_vien', 'dis_tuyen_dung', 'dis_truong_bo_phan',
                          'dis_quan_tri', 'dis_dich_vu_ai') THEN
    RETURN NEW;
  END IF;
  IF TG_OP = 'INSERT' THEN
    IF NEW.trang_thai <> 'moi_nop' THEN
      RAISE EXCEPTION 'Đơn mới phải ở trạng thái moi_nop, không phải %', NEW.trang_thai
        USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
  END IF;
  IF NEW.trang_thai = OLD.trang_thai THEN
    RETURN NEW;
  END IF;
  v_canh := OLD.trang_thai::text || '>' || NEW.trang_thai::text;
  v_hop_le := CASE current_user
    WHEN 'dis_dich_vu_ai' THEN
      v_canh = ANY (ARRAY['moi_nop>dang_sang_loc', 'dang_sang_loc>da_cham_diem', 'dang_sang_loc>can_kiem_tra_tay'])
    WHEN 'dis_tuyen_dung' THEN v_canh = ANY (v_chuyen_vien)
    WHEN 'dis_truong_bo_phan' THEN
      v_canh = ANY (v_chuyen_vien || ARRAY['da_phong_van>trung_tuyen', 'da_phong_van>khong_trung_tuyen'])
    WHEN 'dis_ung_vien' THEN
      (NEW.trang_thai = 'rut_ho_so' AND OLD.trang_thai::text = ANY (v_dang_xu_ly))
      OR v_canh = 'trung_tuyen>ung_vien_tu_choi'
    ELSE false
  END;
  IF NOT v_hop_le THEN
    RAISE EXCEPTION 'Vai trò % không được chuyển đơn từ % sang %', current_user, OLD.trang_thai, NEW.trang_thai
      USING ERRCODE = 'check_violation';
  END IF;
  -- Kết quả sau phỏng vấn phải có quyết định tuyển dụng của trưởng bộ phận đứng tên, có lý do — đi qua bảng
  -- quyet_dinh_tuyen_dung chứ không chỉ một cú bấm đổi trạng thái: trúng tuyển từ 0012, không trúng tuyển sau phỏng
  -- vấn từ 0019 (loại ở vòng hồ sơ, da_cham_diem → khong_trung_tuyen, vẫn là việc của chuyên viên).
  -- IF lồng nhau, không viết "A AND NOT EXISTS (…)": câu truy vấn con được kiểm quyền ngay khi lập kế hoạch, kể cả khi
  -- A sai — dịch vụ AI (không có quyền đọc bảng quyết định) sẽ hỏng ở mọi lần đổi trạng thái.
  IF NEW.trang_thai = 'trung_tuyen' THEN
    IF NOT EXISTS (SELECT 1 FROM tuyen_dung.quyet_dinh_tuyen_dung q
                    WHERE q.don_id = NEW.don_id AND q.ket_qua = 'trung_tuyen') THEN
      RAISE EXCEPTION 'Đơn chỉ sang trúng tuyển khi đã có quyết định tuyển dụng' USING ERRCODE = 'check_violation';
    END IF;
  END IF;
  IF NEW.trang_thai = 'khong_trung_tuyen' THEN
    IF OLD.trang_thai = 'da_phong_van' THEN
      IF NOT EXISTS (SELECT 1 FROM tuyen_dung.quyet_dinh_tuyen_dung q
                      WHERE q.don_id = NEW.don_id AND q.ket_qua = 'khong_trung_tuyen') THEN
        RAISE EXCEPTION 'Đơn đã phỏng vấn chỉ sang không trúng tuyển khi đã có quyết định tuyển dụng'
          USING ERRCODE = 'check_violation';
      END IF;
    END IF;
  END IF;
  RETURN NEW;
END $$;
"""

HAM_CU = r"""
CREATE OR REPLACE FUNCTION tuyen_dung.kiem_tra_trang_thai_don()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = tuyen_dung, pg_catalog
AS $$
DECLARE
  v_canh text;
  v_dang_xu_ly text[] := ARRAY['moi_nop', 'dang_sang_loc', 'da_cham_diem', 'can_kiem_tra_tay',
                               'vao_vong_phong_van', 'da_phong_van'];
  v_chuyen_vien text[] := ARRAY['da_cham_diem>vao_vong_phong_van', 'da_cham_diem>khong_trung_tuyen',
                                'can_kiem_tra_tay>dang_sang_loc', 'vao_vong_phong_van>da_phong_van',
                                'vao_vong_phong_van>khong_phan_hoi', 'da_phong_van>khong_trung_tuyen',
                                'trung_tuyen>ung_vien_tu_choi'];
  v_hop_le boolean;
BEGIN
  IF current_user NOT IN ('dis_ung_vien', 'dis_tuyen_dung', 'dis_truong_bo_phan',
                          'dis_quan_tri', 'dis_dich_vu_ai') THEN
    RETURN NEW;
  END IF;
  IF TG_OP = 'INSERT' THEN
    IF NEW.trang_thai <> 'moi_nop' THEN
      RAISE EXCEPTION 'Đơn mới phải ở trạng thái moi_nop, không phải %', NEW.trang_thai
        USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
  END IF;
  IF NEW.trang_thai = OLD.trang_thai THEN
    RETURN NEW;
  END IF;
  v_canh := OLD.trang_thai::text || '>' || NEW.trang_thai::text;
  v_hop_le := CASE current_user
    WHEN 'dis_dich_vu_ai' THEN
      v_canh = ANY (ARRAY['moi_nop>dang_sang_loc', 'dang_sang_loc>da_cham_diem', 'dang_sang_loc>can_kiem_tra_tay'])
    WHEN 'dis_tuyen_dung' THEN v_canh = ANY (v_chuyen_vien)
    WHEN 'dis_truong_bo_phan' THEN v_canh = ANY (v_chuyen_vien || 'da_phong_van>trung_tuyen'::text)
    WHEN 'dis_ung_vien' THEN
      (NEW.trang_thai = 'rut_ho_so' AND OLD.trang_thai::text = ANY (v_dang_xu_ly))
      OR v_canh = 'trung_tuyen>ung_vien_tu_choi'
    ELSE false
  END;
  IF NOT v_hop_le THEN
    RAISE EXCEPTION 'Vai trò % không được chuyển đơn từ % sang %', current_user, OLD.trang_thai, NEW.trang_thai
      USING ERRCODE = 'check_violation';
  END IF;
  -- Trúng tuyển phải có quyết định tuyển dụng của trưởng bộ phận đứng tên, có lý do (0012) — đi qua bảng
  -- quyet_dinh_tuyen_dung chứ không chỉ một cú bấm đổi trạng thái.
  -- IF lồng nhau, không viết "A AND NOT EXISTS (…)": câu truy vấn con được kiểm quyền ngay khi lập kế hoạch, kể cả khi
  -- A sai — dịch vụ AI (không có quyền đọc bảng quyết định) sẽ hỏng ở mọi lần đổi trạng thái.
  IF NEW.trang_thai = 'trung_tuyen' THEN
    IF NOT EXISTS (SELECT 1 FROM tuyen_dung.quyet_dinh_tuyen_dung q
                    WHERE q.don_id = NEW.don_id AND q.ket_qua = 'trung_tuyen') THEN
      RAISE EXCEPTION 'Đơn chỉ sang trúng tuyển khi đã có quyết định tuyển dụng' USING ERRCODE = 'check_violation';
    END IF;
  END IF;
  RETURN NEW;
END $$;
"""

CMT_COT_MOI = ("Lúc xoá tệp gốc khỏi kho lưu trữ (hồ sơ hết hạn lưu, Luật Bảo vệ dữ liệu cá nhân 2025) — dòng giữ lại "
               "cho thống kê")
CMT_COT_CU = "Lúc xoá tệp gốc khỏi kho lưu trữ (hồ sơ hết hạn lưu, Nghị định 13/2023) — dòng giữ lại cho thống kê"


def upgrade() -> None:
    op.execute("SET ROLE dis_owner")
    op.execute(HAM_MOI)
    op.execute(f"COMMENT ON COLUMN ho_so.ho_so_cv.ngay_xoa_tep IS '{CMT_COT_MOI}'")


def downgrade() -> None:
    op.execute("SET ROLE dis_owner")
    op.execute(HAM_CU)
    op.execute(f"COMMENT ON COLUMN ho_so.ho_so_cv.ngay_xoa_tep IS '{CMT_COT_CU}'")
