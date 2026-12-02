"""Backend đợt 1: sửa trigger chấm lại, máy trạng thái ở database, bản chụp hiển thị

Revision ID: 0007
Revises: 0006
Ngày tạo: 2026-10-15

Phát hiện khi viết worker và API (nhật ký mục 29):

0. **Sửa lỗi:** hai trigger "bản mới nhất" (trích xuất, chấm điểm) chạy AFTER INSERT, nhưng chỉ mục duy
   nhất từng phần bị kiểm ngay lúc INSERT — chấm lại / trích lại lần hai luôn hỏng. Đổi sang BEFORE.
1. **Sửa lỗi:** ``trg_tieu_chi_doi_cham_lai`` khai FOR EACH STATEMENT mà hàm đọc NEW / OLD — ở mức câu
   lệnh hai biến này luôn NULL, nên đổi tiêu chí chưa bao giờ đưa đơn nào về chấm lại. Đổi sang FOR EACH
   ROW; hàm thành SECURITY DEFINER (chuyển trạng thái của hệ thống). Phép thử phân quyền 19.
2. **Máy trạng thái ở database** (Hình 10, 11): ``kiem_tra_trang_thai_don`` — mỗi role chỉ đi đúng mũi tên
   của mình (ứng viên có quyền UPDATE cột trang_thai nên trước đây tự đặt được trung_tuyen; AI không có
   mũi tên tới khong_trung_tuyen); ``kiem_tra_trang_thai_vi_tri`` — chỉ trưởng bộ phận đưa tin lên
   dang_dang, gửi duyệt cần ≥1 tiêu chí và tổng 100%; ``kiem_tra_cv_cua_don`` — đơn chỉ dùng CV của chính
   ứng viên (khoá ngoại không chịu RLS). Phép thử 20, 21, 22.
3. **Bản chụp hiển thị** ``audit.lan_xem_xep_hang`` / ``audit.dong_xem_xep_hang`` (mục 5 của
   ``docs/ke-hoach-backend.md``), chỉ ghi qua ``audit.ghi_lan_xem_xep_hang()``. Phép thử 23.
4. ``chi_tiet_diem_ky_nang.tieu_chi_id`` cho NULL, khoá ngoại ON DELETE SET NULL: trước đây một khi đã chấm
   thì không xoá được tiêu chí nào. ``v_giai_thich_diem`` đổi sang LEFT JOIN tiêu chí.
5. Quyền còn thiếu: ứng viên SELECT tiêu chí (chính sách RLS ``tc_cong_khai`` có từ đầu mà thiếu GRANT);
   dịch vụ AI đọc cột ``ho_so_cv.ngay_cap_nhat`` (trả lại hàng đợi tệp kẹt ở dang_xu_ly).
"""
from __future__ import annotations

from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None

HAM_MOI = ("tuyen_dung.kiem_tra_trang_thai_don()", "tuyen_dung.kiem_tra_cv_cua_don()",
           "tuyen_dung.kiem_tra_trang_thai_vi_tri()",
           "audit.ghi_lan_xem_xep_hang(uuid, text, text, integer, text, jsonb)")


def upgrade() -> None:
    # --- 3. bảng bản chụp (nguyên văn db/sql/09_audit.sql do tools/build_sql.py sinh từ models)
    op.execute(r"""
CREATE TABLE audit.lan_xem_xep_hang (
	lan_xem_id UUID DEFAULT core.id_moi() NOT NULL, 
	vi_tri_id UUID NOT NULL, 
	nguoi_xem_id UUID NOT NULL, 
	role_database name DEFAULT current_user NOT NULL, 
	cot_sap_xep TEXT NOT NULL, 
	loc_trang_thai TEXT, 
	bo_qua INTEGER DEFAULT 0 NOT NULL, 
	so_dong INTEGER NOT NULL, 
	phien_ban_mo_hinh TEXT, 
	thoi_diem TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (lan_xem_id), 
	CHECK (cot_sap_xep IN ('cong_thuc', 'mo_hinh', 'ngay_nop')), 
	CHECK (bo_qua >= 0), 
	CHECK (so_dong >= 0)
);

CREATE INDEX lan_xem_nguoi_xem_idx ON audit.lan_xem_xep_hang (nguoi_xem_id, thoi_diem DESC);

CREATE INDEX lan_xem_vi_tri_idx ON audit.lan_xem_xep_hang (vi_tri_id, thoi_diem DESC);

COMMENT ON TABLE audit.lan_xem_xep_hang IS 'Bản chụp hiển thị: mỗi lần mở bảng xếp hạng — để nhãn người (quyết định của chuyên viên) tách được khỏi thiên lệch theo vị trí hiển thị';

COMMENT ON COLUMN audit.lan_xem_xep_hang.cot_sap_xep IS 'Cột đang sắp xếp: cong_thuc (cột chính), mo_hinh, ngay_nop';

COMMENT ON COLUMN audit.lan_xem_xep_hang.phien_ban_mo_hinh IS 'ma_phien_ban của mô hình đứng ở cột gợi ý lúc xem';

CREATE TABLE audit.dong_xem_xep_hang (
	lan_xem_id UUID NOT NULL, 
	thu_tu_hien_thi SMALLINT NOT NULL, 
	don_id UUID NOT NULL, 
	thu_hang_cong_thuc INTEGER, 
	thu_hang_mo_hinh INTEGER, 
	diem_cong_thuc tuyen_dung.d_diem, 
	diem_mo_hinh tuyen_dung.d_diem, 
	PRIMARY KEY (lan_xem_id, thu_tu_hien_thi), 
	CHECK (thu_tu_hien_thi > 0), 
	FOREIGN KEY(lan_xem_id) REFERENCES audit.lan_xem_xep_hang (lan_xem_id) ON DELETE CASCADE
);

CREATE INDEX dong_xem_don_idx ON audit.dong_xem_xep_hang (don_id);

COMMENT ON COLUMN audit.dong_xem_xep_hang.thu_tu_hien_thi IS 'Vị trí trên màn hình, tính cả phần bỏ qua khi phân trang';
""")

    # --- 4. chi tiết điểm giữ được khi xoá tiêu chí
    op.execute("ALTER TABLE tuyen_dung.chi_tiet_diem_ky_nang ALTER COLUMN tieu_chi_id DROP NOT NULL")
    op.execute("ALTER TABLE tuyen_dung.chi_tiet_diem_ky_nang DROP CONSTRAINT chi_tiet_diem_ky_nang_tieu_chi_id_fkey")
    op.execute("ALTER TABLE tuyen_dung.chi_tiet_diem_ky_nang ADD CONSTRAINT chi_tiet_diem_ky_nang_tieu_chi_id_fkey "
               "FOREIGN KEY (tieu_chi_id) REFERENCES tuyen_dung.tieu_chi_sang_loc (tieu_chi_id) ON DELETE SET NULL")
    op.execute(r"""
CREATE OR REPLACE VIEW tuyen_dung.v_giai_thich_diem
WITH (security_invoker = true) AS
SELECT kq.cham_diem_id,
       kq.don_id,
       kq.nguon_cham,
       tc.loai_tieu_chi,
       kn.ten_chuan         AS ky_nang,
       tc.bat_buoc,
       tc.trong_so,
       ct.cach_khop,
       ct.muc_khop,
       ct.diem_dong_gop,
       ct.ghi_chu
  FROM tuyen_dung.ket_qua_cham_diem kq
  JOIN tuyen_dung.chi_tiet_diem_ky_nang ct ON ct.cham_diem_id = kq.cham_diem_id
  -- LEFT JOIN: tiêu chí bị xoá sau khi chấm thì tieu_chi_id thành NULL (0007), dòng chi tiết vẫn hiện.
  LEFT JOIN tuyen_dung.tieu_chi_sang_loc tc ON tc.tieu_chi_id = ct.tieu_chi_id
  LEFT JOIN danh_muc.ky_nang kn            ON kn.ky_nang_id = ct.ky_nang_id
 WHERE kq.la_ban_moi_nhat;
""")

    # --- 0. "bản mới nhất": trigger AFTER → BEFORE (chỉ mục duy nhất từng phần kiểm ngay lúc INSERT)
    op.execute("DROP TRIGGER trg_trich_xuat_moi_nhat ON ho_so.thong_tin_trich_xuat")
    op.execute("DROP TRIGGER trg_cham_diem_moi_nhat ON tuyen_dung.ket_qua_cham_diem")
    op.execute(r"""
CREATE OR REPLACE FUNCTION ho_so.dat_ban_trich_xuat_moi_nhat()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = ho_so, pg_catalog
AS $$
BEGIN
  UPDATE ho_so.thong_tin_trich_xuat
     SET la_ban_moi_nhat = false
   WHERE cv_id = NEW.cv_id
     AND trich_xuat_id <> NEW.trich_xuat_id
     AND la_ban_moi_nhat;
  RETURN NEW;
END $$;

CREATE TRIGGER trg_trich_xuat_moi_nhat
  BEFORE INSERT OR UPDATE OF la_ban_moi_nhat ON ho_so.thong_tin_trich_xuat
  FOR EACH ROW WHEN (NEW.la_ban_moi_nhat)
  EXECUTE FUNCTION ho_so.dat_ban_trich_xuat_moi_nhat();

CREATE OR REPLACE FUNCTION tuyen_dung.dat_ban_cham_diem_moi_nhat()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = tuyen_dung, pg_catalog
AS $$
BEGIN
  UPDATE tuyen_dung.ket_qua_cham_diem
     SET la_ban_moi_nhat = false
   WHERE don_id = NEW.don_id
     AND nguon_cham = NEW.nguon_cham   -- mỗi nguồn chấm có bản mới nhất riêng
     AND cham_diem_id <> NEW.cham_diem_id
     AND la_ban_moi_nhat;
  RETURN NEW;
END $$;

CREATE TRIGGER trg_cham_diem_moi_nhat
  BEFORE INSERT OR UPDATE OF la_ban_moi_nhat ON tuyen_dung.ket_qua_cham_diem
  FOR EACH ROW WHEN (NEW.la_ban_moi_nhat)
  EXECUTE FUNCTION tuyen_dung.dat_ban_cham_diem_moi_nhat();
""")

    # --- 1. trigger chấm lại
    op.execute(r"""
CREATE OR REPLACE FUNCTION tuyen_dung.danh_dau_cham_lai()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = tuyen_dung, pg_catalog
AS $$
BEGIN
  UPDATE tuyen_dung.don_ung_tuyen
     SET trang_thai = 'dang_sang_loc'
   WHERE vi_tri_id = COALESCE(NEW.vi_tri_id, OLD.vi_tri_id)
     AND trang_thai IN ('da_cham_diem', 'can_kiem_tra_tay');
  RETURN NULL;
END $$;
""")
    op.execute("DROP TRIGGER trg_tieu_chi_doi_cham_lai ON tuyen_dung.tieu_chi_sang_loc")
    op.execute("CREATE TRIGGER trg_tieu_chi_doi_cham_lai AFTER INSERT OR UPDATE OR DELETE "
               "ON tuyen_dung.tieu_chi_sang_loc FOR EACH ROW EXECUTE FUNCTION tuyen_dung.danh_dau_cham_lai()")

    # --- 2. máy trạng thái + 3. hàm ghi bản chụp (nguyên văn db/ddl/10_ham_trigger.sql mục 9, 10)
    op.execute(r"""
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
  RETURN NEW;
END $$;

CREATE TRIGGER trg_trang_thai_don
  BEFORE INSERT OR UPDATE OF trang_thai ON tuyen_dung.don_ung_tuyen
  FOR EACH ROW EXECUTE FUNCTION tuyen_dung.kiem_tra_trang_thai_don();

-- Đơn chỉ được nộp bằng CV của chính ứng viên. Khoá ngoại không chịu RLS: thiếu kiểm tra này thì
-- ứng viên đoán được uuid CV của người khác là nộp hộ được. SECURITY DEFINER vì phải nhìn được CV
-- không thuộc người đang đăng nhập để nói "không".
CREATE OR REPLACE FUNCTION tuyen_dung.kiem_tra_cv_cua_don()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ho_so, pg_catalog
AS $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM ho_so.ho_so_cv cv
                  WHERE cv.cv_id = NEW.cv_id AND cv.ung_vien_id = NEW.ung_vien_id AND cv.ngay_xoa IS NULL) THEN
    RAISE EXCEPTION 'CV không thuộc ứng viên của đơn hoặc đã bị xoá' USING ERRCODE = 'check_violation';
  END IF;
  RETURN NEW;
END $$;

CREATE TRIGGER trg_cv_cua_don
  BEFORE INSERT OR UPDATE OF cv_id, ung_vien_id ON tuyen_dung.don_ung_tuyen
  FOR EACH ROW EXECUTE FUNCTION tuyen_dung.kiem_tra_cv_cua_don();

-- Tin tuyển dụng: chỉ trưởng bộ phận đưa tin chờ duyệt lên dang_dang (đứng tên chính mình); gửi duyệt
-- phải có ít nhất một tiêu chí và tổng trọng số 100% — trigger trg_tong_trong_so chỉ kiểm khi SỬA tiêu
-- chí, không kiểm lúc đổi trạng thái tin.
CREATE OR REPLACE FUNCTION tuyen_dung.kiem_tra_trang_thai_vi_tri()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = tuyen_dung, pg_catalog
AS $$
DECLARE
  v_canh text;
  v_chung text[] := ARRAY['dang_dang>tam_dung', 'dang_dang>da_dong', 'tam_dung>dang_dang', 'tam_dung>da_dong'];
  v_so int;
  v_tong numeric;
  v_hop_le boolean;
BEGIN
  IF current_user NOT IN ('dis_ung_vien', 'dis_tuyen_dung', 'dis_truong_bo_phan',
                          'dis_quan_tri', 'dis_dich_vu_ai') THEN
    RETURN NEW;
  END IF;
  IF TG_OP = 'INSERT' THEN
    IF NEW.trang_thai <> 'nhap' THEN
      RAISE EXCEPTION 'Tin mới phải ở trạng thái nhap' USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
  END IF;
  IF NEW.trang_thai = OLD.trang_thai THEN
    RETURN NEW;
  END IF;
  v_canh := OLD.trang_thai::text || '>' || NEW.trang_thai::text;
  -- Gán vào biến trước: PL/pgSQL đọc điều kiện IF tới chữ THEN đầu tiên, kể cả THEN nằm trong CASE.
  v_hop_le := CASE current_user
       WHEN 'dis_tuyen_dung' THEN v_canh = ANY (v_chung || ARRAY['nhap>cho_duyet', 'bi_tu_choi>nhap'])
       WHEN 'dis_truong_bo_phan' THEN v_canh = ANY (v_chung || ARRAY['cho_duyet>dang_dang', 'cho_duyet>bi_tu_choi'])
       ELSE false
     END;
  IF NOT v_hop_le THEN
    RAISE EXCEPTION 'Vai trò % không được chuyển tin từ % sang %', current_user, OLD.trang_thai, NEW.trang_thai
      USING ERRCODE = 'check_violation';
  END IF;
  IF OLD.trang_thai = 'cho_duyet' AND NEW.nguoi_duyet_id IS DISTINCT FROM core.nguoi_dung_hien_tai() THEN
    RAISE EXCEPTION 'Người duyệt phải là người đang đăng nhập' USING ERRCODE = 'check_violation';
  END IF;
  IF NEW.trang_thai = 'cho_duyet' THEN
    SELECT count(*), coalesce(sum(trong_so), 0) INTO v_so, v_tong
      FROM tuyen_dung.tieu_chi_sang_loc WHERE vi_tri_id = NEW.vi_tri_id;
    IF v_so = 0 OR round(v_tong, 4) <> 1.0000 THEN
      RAISE EXCEPTION 'Gửi duyệt cần ít nhất một tiêu chí và tổng trọng số 100 phần trăm, hiện là % phần trăm',
        round(v_tong * 100, 2) USING ERRCODE = 'check_violation';
    END IF;
  END IF;
  RETURN NEW;
END $$;

CREATE TRIGGER trg_trang_thai_vi_tri
  BEFORE INSERT OR UPDATE OF trang_thai ON tuyen_dung.vi_tri_tuyen_dung
  FOR EACH ROW EXECUTE FUNCTION tuyen_dung.kiem_tra_trang_thai_vi_tri();

-- ===================================================================
-- 10. Bản chụp hiển thị của bảng xếp hạng (audit.lan_xem_xep_hang)
-- ===================================================================
-- Ghi qua hàm này, không cấp INSERT thẳng: người xem lấy từ phiên (core.nguoi_dung_hien_tai()), ứng
-- dụng không tự khai được; chỉ ghi được tin nằm trong phạm vi của người xem; mọi đơn trong bản chụp phải
-- thuộc đúng tin đó. p_dong là mảng JSON các dòng đã hiện, theo thứ tự trên màn hình:
--   [{"don_id": …, "thu_hang": …, "thu_hang_mo_hinh": …, "diem_tong": …, "diem_mo_hinh": …}, …]
CREATE OR REPLACE FUNCTION audit.ghi_lan_xem_xep_hang(p_vi_tri_id uuid, p_cot_sap_xep text,
                                                      p_loc_trang_thai text, p_bo_qua integer,
                                                      p_phien_ban_mo_hinh text, p_dong jsonb)
RETURNS uuid
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = audit, core, tuyen_dung, pg_catalog
AS $$
DECLARE
  v_nguoi uuid := core.nguoi_dung_hien_tai();
  v_id uuid;
BEGIN
  IF v_nguoi IS NULL THEN
    RAISE EXCEPTION 'Chưa có danh tính người dùng trong phiên' USING ERRCODE = 'insufficient_privilege';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM tuyen_dung.vi_tri_tuyen_dung vt
                  WHERE vt.vi_tri_id = p_vi_tri_id AND core.trong_pham_vi(vt.phong_ban_id)) THEN
    RAISE EXCEPTION 'Tin không tồn tại hoặc ngoài phạm vi của người xem' USING ERRCODE = 'insufficient_privilege';
  END IF;
  IF EXISTS (SELECT 1 FROM jsonb_array_elements(p_dong) d
              WHERE NOT EXISTS (SELECT 1 FROM tuyen_dung.don_ung_tuyen don
                                 WHERE don.don_id = (d ->> 'don_id')::uuid AND don.vi_tri_id = p_vi_tri_id)) THEN
    RAISE EXCEPTION 'Bản chụp có đơn không thuộc tin này' USING ERRCODE = 'check_violation';
  END IF;
  INSERT INTO audit.lan_xem_xep_hang
         (vi_tri_id, nguoi_xem_id, role_database, cot_sap_xep, loc_trang_thai, bo_qua, so_dong, phien_ban_mo_hinh)
  -- current_user ở đây là chủ hàm; role người gọi đã SET ROLE nằm trong tham số 'role'.
  VALUES (p_vi_tri_id, v_nguoi, current_setting('role'), p_cot_sap_xep, p_loc_trang_thai, p_bo_qua,
          jsonb_array_length(p_dong), p_phien_ban_mo_hinh)
  RETURNING lan_xem_id INTO v_id;
  INSERT INTO audit.dong_xem_xep_hang
         (lan_xem_id, thu_tu_hien_thi, don_id, thu_hang_cong_thuc, thu_hang_mo_hinh, diem_cong_thuc, diem_mo_hinh)
  SELECT v_id, p_bo_qua + d.thu_tu, (d.dong ->> 'don_id')::uuid, (d.dong ->> 'thu_hang')::int,
         (d.dong ->> 'thu_hang_mo_hinh')::int, (d.dong ->> 'diem_tong')::numeric, (d.dong ->> 'diem_mo_hinh')::numeric
    FROM jsonb_array_elements(p_dong) WITH ORDINALITY AS d(dong, thu_tu);
  RETURN v_id;
END $$;

COMMENT ON FUNCTION audit.ghi_lan_xem_xep_hang(uuid, text, text, integer, text, jsonb) IS
  'Ghi bản chụp một lần xem bảng xếp hạng; người xem lấy từ phiên. Xem audit.lan_xem_xep_hang';
""")

    # --- quyền (db/ddl/12_phan_quyen.sql)
    for ham in HAM_MOI:
        op.execute(f"REVOKE ALL ON FUNCTION {ham} FROM PUBLIC")
    op.execute("REVOKE ALL ON FUNCTION tuyen_dung.danh_dau_cham_lai() FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION audit.ghi_lan_xem_xep_hang(uuid, text, text, integer, text, jsonb) "
               "TO dis_tuyen_dung, dis_truong_bo_phan, dis_quan_tri")
    op.execute("GRANT SELECT ON audit.lan_xem_xep_hang, audit.dong_xem_xep_hang TO dis_quan_tri")
    op.execute("GRANT SELECT ON tuyen_dung.tieu_chi_sang_loc TO dis_ung_vien")
    op.execute("GRANT SELECT (ngay_cap_nhat) ON ho_so.ho_so_cv TO dis_dich_vu_ai")


def downgrade() -> None:
    op.execute("REVOKE SELECT (ngay_cap_nhat) ON ho_so.ho_so_cv FROM dis_dich_vu_ai")
    op.execute("REVOKE SELECT ON tuyen_dung.tieu_chi_sang_loc FROM dis_ung_vien")
    op.execute("DROP TRIGGER trg_trang_thai_vi_tri ON tuyen_dung.vi_tri_tuyen_dung")
    op.execute("DROP TRIGGER trg_cv_cua_don ON tuyen_dung.don_ung_tuyen")
    op.execute("DROP TRIGGER trg_trang_thai_don ON tuyen_dung.don_ung_tuyen")
    for ham in HAM_MOI:
        op.execute(f"DROP FUNCTION {ham}")
    op.execute("DROP TRIGGER trg_tieu_chi_doi_cham_lai ON tuyen_dung.tieu_chi_sang_loc")
    op.execute(r"""
CREATE OR REPLACE FUNCTION tuyen_dung.danh_dau_cham_lai()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = tuyen_dung, pg_catalog
AS $$
DECLARE
  v_vi_tri uuid := COALESCE(NEW.vi_tri_id, OLD.vi_tri_id);
BEGIN
  UPDATE tuyen_dung.don_ung_tuyen
     SET trang_thai = 'dang_sang_loc'
   WHERE vi_tri_id = v_vi_tri
     AND trang_thai IN ('da_cham_diem', 'can_kiem_tra_tay');
  RETURN NULL;
END $$;
""")
    op.execute("CREATE TRIGGER trg_tieu_chi_doi_cham_lai AFTER INSERT OR UPDATE OR DELETE "
               "ON tuyen_dung.tieu_chi_sang_loc FOR EACH STATEMENT EXECUTE FUNCTION tuyen_dung.danh_dau_cham_lai()")
    op.execute(r"""
CREATE OR REPLACE VIEW tuyen_dung.v_giai_thich_diem
WITH (security_invoker = true) AS
SELECT kq.cham_diem_id,
       kq.don_id,
       kq.nguon_cham,
       tc.loai_tieu_chi,
       kn.ten_chuan         AS ky_nang,
       tc.bat_buoc,
       tc.trong_so,
       ct.cach_khop,
       ct.muc_khop,
       ct.diem_dong_gop,
       ct.ghi_chu
  FROM tuyen_dung.ket_qua_cham_diem kq
  JOIN tuyen_dung.chi_tiet_diem_ky_nang ct ON ct.cham_diem_id = kq.cham_diem_id
  JOIN tuyen_dung.tieu_chi_sang_loc tc     ON tc.tieu_chi_id = ct.tieu_chi_id
  LEFT JOIN danh_muc.ky_nang kn            ON kn.ky_nang_id = ct.ky_nang_id
 WHERE kq.la_ban_moi_nhat;
""")
    op.execute("ALTER TABLE tuyen_dung.chi_tiet_diem_ky_nang DROP CONSTRAINT chi_tiet_diem_ky_nang_tieu_chi_id_fkey")
    op.execute("DELETE FROM tuyen_dung.chi_tiet_diem_ky_nang WHERE tieu_chi_id IS NULL")
    op.execute("ALTER TABLE tuyen_dung.chi_tiet_diem_ky_nang ALTER COLUMN tieu_chi_id SET NOT NULL")
    op.execute("ALTER TABLE tuyen_dung.chi_tiet_diem_ky_nang ADD CONSTRAINT chi_tiet_diem_ky_nang_tieu_chi_id_fkey "
               "FOREIGN KEY (tieu_chi_id) REFERENCES tuyen_dung.tieu_chi_sang_loc (tieu_chi_id)")
    op.execute("DROP TRIGGER trg_trich_xuat_moi_nhat ON ho_so.thong_tin_trich_xuat")
    op.execute("DROP TRIGGER trg_cham_diem_moi_nhat ON tuyen_dung.ket_qua_cham_diem")
    op.execute(r"""
CREATE OR REPLACE FUNCTION ho_so.dat_ban_trich_xuat_moi_nhat()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = ho_so, pg_catalog
AS $$
BEGIN
  IF NEW.la_ban_moi_nhat THEN
    UPDATE ho_so.thong_tin_trich_xuat
       SET la_ban_moi_nhat = false
     WHERE cv_id = NEW.cv_id
       AND trich_xuat_id <> NEW.trich_xuat_id
       AND la_ban_moi_nhat;
  END IF;
  RETURN NULL;
END $$;

CREATE OR REPLACE FUNCTION tuyen_dung.dat_ban_cham_diem_moi_nhat()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = tuyen_dung, pg_catalog
AS $$
BEGIN
  UPDATE tuyen_dung.ket_qua_cham_diem
     SET la_ban_moi_nhat = false
   WHERE don_id = NEW.don_id
     AND nguon_cham = NEW.nguon_cham   -- mỗi nguồn chấm có bản mới nhất riêng
     AND cham_diem_id <> NEW.cham_diem_id
     AND la_ban_moi_nhat;
  RETURN NULL;
END $$;

CREATE TRIGGER trg_trich_xuat_moi_nhat
  AFTER INSERT OR UPDATE OF la_ban_moi_nhat ON ho_so.thong_tin_trich_xuat
  FOR EACH ROW WHEN (NEW.la_ban_moi_nhat)
  EXECUTE FUNCTION ho_so.dat_ban_trich_xuat_moi_nhat();

CREATE TRIGGER trg_cham_diem_moi_nhat
  AFTER INSERT OR UPDATE OF la_ban_moi_nhat ON tuyen_dung.ket_qua_cham_diem
  FOR EACH ROW WHEN (NEW.la_ban_moi_nhat)
  EXECUTE FUNCTION tuyen_dung.dat_ban_cham_diem_moi_nhat();
""")
    op.execute("DROP TABLE audit.dong_xem_xep_hang")
    op.execute("DROP TABLE audit.lan_xem_xep_hang")
