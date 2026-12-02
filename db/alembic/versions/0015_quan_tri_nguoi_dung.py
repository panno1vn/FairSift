"""Quản trị người dùng: mời nhân viên, gán vai trò nội bộ, khoá, gửi lại thư; đề xuất kỹ năng

Revision ID: 0015
Revises: 0014
Ngày tạo: 2026-11-26

Kế hoạch cải tiến đợt 2, giai đoạn 4 (``docs/ke-hoach-cai-tien-dot-2.md``; UC-18, UC-19).

1. ``core.e_loai_thu`` thêm ``moi_nhan_vien`` (thư mời, mã ``kich_hoat`` 7 ngày — ``core.ghi_ma_cho_thu``). Hạ cấp KHÔNG gỡ
   được nhãn ENUM — để lại, vô hại (như 0012).
2. Hàm SECURITY DEFINER cho quản trị viên: ``dat_vai_tro_noi_bo``, ``moi_nhan_vien``, ``khoa_tai_khoan``,
   ``gui_lai_thu_tai_khoan`` (+ ``con_quan_tri``): chỉ ba vai trò nội bộ, không tự gỡ quyền / tự khoá, luôn còn một quản
   trị viên, đổi vai trò / khoá thì thu hồi phiên.
3. ``danh_muc.de_xuat_ky_nang`` cho chuyên viên / trưởng bộ phận: kỹ năng mới CHƯA duyệt (cột ``da_duyet`` mặc định true
   nên không cấp INSERT theo cột được).

4. ``core.xem_ma_xac_thuc`` trả thêm ``la_nhan_vien`` — trang đặt mật khẩu nói đúng với nhân viên được mời (thư mời cũng
   dùng mã ``kich_hoat`` như hồ sơ nhập hộ).

Không đổi bảng. SQL chép nguyên văn từ ``db/sql`` lúc viết migration. Phép thử phân quyền 31.
"""
from __future__ import annotations

from alembic import op

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None

GHI_MA_MOI = r"""
CREATE OR REPLACE FUNCTION core.ghi_ma_cho_thu(p_thu_id uuid, p_ma_bam bytea)
RETURNS void
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = core, pg_catalog
AS $$
DECLARE
  t record;
  v_muc_dich core.e_muc_dich_ma;
  v_han interval;
BEGIN
  SELECT * INTO t FROM core.thu_cho_gui WHERE thu_id = p_thu_id AND trang_thai = 'dang_gui';
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Thư không ở trạng thái đang gửi' USING ERRCODE = 'insufficient_privilege';
  END IF;
  SELECT m, h INTO v_muc_dich, v_han FROM (VALUES
      ('xac_minh_email'::core.e_loai_thu,  'xac_minh_email'::core.e_muc_dich_ma,   interval '7 days'),
      ('dat_lai_mat_khau',                 'dat_lai_mat_khau',                      interval '1 hour'),
      ('kich_hoat_nhap_ho',                'kich_hoat',                             interval '30 days'),
      ('moi_nhan_vien',                    'kich_hoat',                             interval '7 days'),
      ('ung_tuyen_nhanh',                  'ung_tuyen_nhanh',                       interval '7 days')) x(l, m, h)
   WHERE x.l = t.loai_thu;
  IF v_muc_dich IS NULL THEN
    RAISE EXCEPTION 'Loại thư % không dùng mã', t.loai_thu USING ERRCODE = 'check_violation';
  END IF;
  IF v_muc_dich IN ('dat_lai_mat_khau', 'kich_hoat') THEN
    UPDATE core.ma_xac_thuc SET da_dung_luc = now()
     WHERE nguoi_dung_id = t.nguoi_dung_id AND muc_dich = v_muc_dich AND da_dung_luc IS NULL;
  END IF;
  INSERT INTO core.ma_xac_thuc (nguoi_dung_id, muc_dich, ma_bam, thu_id, du_lieu, het_han)
  VALUES (t.nguoi_dung_id, v_muc_dich, p_ma_bam, t.thu_id,
          CASE WHEN v_muc_dich = 'ung_tuyen_nhanh' THEN t.du_lieu ELSE '{}'::jsonb END, now() + v_han);
END $$;
"""

GHI_MA_CU = r"""
CREATE OR REPLACE FUNCTION core.ghi_ma_cho_thu(p_thu_id uuid, p_ma_bam bytea)
RETURNS void
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = core, pg_catalog
AS $$
DECLARE
  t record;
  v_muc_dich core.e_muc_dich_ma;
  v_han interval;
BEGIN
  SELECT * INTO t FROM core.thu_cho_gui WHERE thu_id = p_thu_id AND trang_thai = 'dang_gui';
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Thư không ở trạng thái đang gửi' USING ERRCODE = 'insufficient_privilege';
  END IF;
  SELECT m, h INTO v_muc_dich, v_han FROM (VALUES
      ('xac_minh_email'::core.e_loai_thu,  'xac_minh_email'::core.e_muc_dich_ma,   interval '7 days'),
      ('dat_lai_mat_khau',                 'dat_lai_mat_khau',                      interval '1 hour'),
      ('kich_hoat_nhap_ho',                'kich_hoat',                             interval '30 days'),
      ('ung_tuyen_nhanh',                  'ung_tuyen_nhanh',                       interval '7 days')) x(l, m, h)
   WHERE x.l = t.loai_thu;
  IF v_muc_dich IS NULL THEN
    RAISE EXCEPTION 'Loại thư % không dùng mã', t.loai_thu USING ERRCODE = 'check_violation';
  END IF;
  IF v_muc_dich IN ('dat_lai_mat_khau', 'kich_hoat') THEN
    UPDATE core.ma_xac_thuc SET da_dung_luc = now()
     WHERE nguoi_dung_id = t.nguoi_dung_id AND muc_dich = v_muc_dich AND da_dung_luc IS NULL;
  END IF;
  INSERT INTO core.ma_xac_thuc (nguoi_dung_id, muc_dich, ma_bam, thu_id, du_lieu, het_han)
  VALUES (t.nguoi_dung_id, v_muc_dich, p_ma_bam, t.thu_id,
          CASE WHEN v_muc_dich = 'ung_tuyen_nhanh' THEN t.du_lieu ELSE '{}'::jsonb END, now() + v_han);
END $$;
"""

XEM_MA_MOI = r"""
CREATE OR REPLACE FUNCTION core.xem_ma_xac_thuc(p_ma_bam bytea)
RETURNS TABLE (muc_dich core.e_muc_dich_ma, ho_ten text, email text, can_dong_y boolean,
               tieu_de_tin text, con_hieu_luc boolean, la_nhan_vien boolean)
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = core, pg_catalog
AS $$
  SELECT m.muc_dich, nd.ho_ten, nd.email::text, NOT nd.dong_y_xu_ly_dlcn, m.du_lieu ->> 'tieu_de',
         m.da_dung_luc IS NULL AND m.het_han > now() AND nd.ngay_xoa IS NULL,
         nd.nguon_tai_khoan = 'quan_tri_tao' OR EXISTS (
           SELECT 1 FROM core.nguoi_dung_vai_tro ndvt JOIN core.vai_tro vt ON vt.vai_tro_id = ndvt.vai_tro_id
            WHERE ndvt.nguoi_dung_id = nd.nguoi_dung_id AND vt.ma_vai_tro IN ('tuyen_dung', 'truong_bo_phan', 'quan_tri'))
    FROM core.ma_xac_thuc m
    JOIN core.nguoi_dung nd ON nd.nguoi_dung_id = m.nguoi_dung_id
   WHERE m.ma_bam = p_ma_bam
$$;
"""

XEM_MA_CU = r"""
CREATE OR REPLACE FUNCTION core.xem_ma_xac_thuc(p_ma_bam bytea)
RETURNS TABLE (muc_dich core.e_muc_dich_ma, ho_ten text, email text, can_dong_y boolean,
               tieu_de_tin text, con_hieu_luc boolean)
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = core, pg_catalog
AS $$
  SELECT m.muc_dich, nd.ho_ten, nd.email::text, NOT nd.dong_y_xu_ly_dlcn, m.du_lieu ->> 'tieu_de',
         m.da_dung_luc IS NULL AND m.het_han > now() AND nd.ngay_xoa IS NULL
    FROM core.ma_xac_thuc m
    JOIN core.nguoi_dung nd ON nd.nguoi_dung_id = m.nguoi_dung_id
   WHERE m.ma_bam = p_ma_bam
$$;
"""

HAM = r"""
CREATE OR REPLACE FUNCTION core.con_quan_tri()
RETURNS boolean
LANGUAGE sql STABLE
SET search_path = core, pg_catalog
AS $$
  SELECT EXISTS (SELECT 1 FROM core.nguoi_dung_vai_tro ndvt
                   JOIN core.vai_tro vt ON vt.vai_tro_id = ndvt.vai_tro_id
                   JOIN core.nguoi_dung nd ON nd.nguoi_dung_id = ndvt.nguoi_dung_id
                  WHERE vt.ma_vai_tro = 'quan_tri' AND nd.trang_thai = 'dang_hoat_dong' AND nd.ngay_xoa IS NULL
                    AND ndvt.hieu_luc_tu <= now() AND (ndvt.hieu_luc_den IS NULL OR ndvt.hieu_luc_den > now()))
$$;

-- p_vai_tro: [{"ma_vai_tro": "tuyen_dung", "pham_vi_phong_ban_id": uuid | null, "hieu_luc_den": timestamptz | null,
--              "ghi_chu": text}, …] — THAY toàn bộ vai trò nội bộ của người đó (mảng rỗng = gỡ hết). Vai trò ứng viên /
-- dịch vụ AI không bị đụng tới. Trả số vai trò nội bộ còn lại.
CREATE OR REPLACE FUNCTION core.dat_vai_tro_noi_bo(p_nguoi_dung_id uuid, p_vai_tro jsonb)
RETURNS int
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = core, pg_catalog
AS $$
DECLARE
  v_qt uuid := core.nguoi_dung_hien_tai();
  v_n int;
BEGIN
  IF v_qt IS NULL OR current_setting('role') <> 'dis_quan_tri' THEN
    RAISE EXCEPTION 'Chỉ quản trị viên gán được vai trò' USING ERRCODE = 'insufficient_privilege';
  END IF;
  PERFORM 1 FROM core.nguoi_dung WHERE nguoi_dung_id = p_nguoi_dung_id AND ngay_xoa IS NULL FOR UPDATE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Không tìm thấy tài khoản' USING ERRCODE = 'check_violation';
  END IF;
  IF jsonb_typeof(coalesce(p_vai_tro, 'null')) <> 'array' THEN
    RAISE EXCEPTION 'Danh sách vai trò không hợp lệ' USING ERRCODE = 'check_violation';
  END IF;
  -- Tài khoản ứng viên không kiêm vai trò nội bộ: nhân viên ứng tuyển thì dùng tài khoản ứng viên riêng — nếu không, RLS
  -- "của tôi" của ứng viên và "trong phạm vi" của chuyên viên chồng lên nhau trên cùng một người.
  IF jsonb_array_length(p_vai_tro) > 0
     AND EXISTS (SELECT 1 FROM core.ung_vien uv WHERE uv.nguoi_dung_id = p_nguoi_dung_id) THEN
    RAISE EXCEPTION 'Tài khoản ứng viên không nhận vai trò nội bộ — mời nhân viên bằng email khác'
      USING ERRCODE = 'check_violation';
  END IF;
  SELECT count(*) INTO v_n FROM jsonb_array_elements(p_vai_tro) x
   WHERE NOT (x ->> 'ma_vai_tro' = ANY (ARRAY['tuyen_dung', 'truong_bo_phan', 'quan_tri']))
      OR (x ->> 'pham_vi_phong_ban_id' IS NOT NULL
          AND NOT EXISTS (SELECT 1 FROM core.phong_ban pb
                           WHERE pb.phong_ban_id = (x ->> 'pham_vi_phong_ban_id')::uuid AND pb.dang_hoat_dong))
      OR (x ->> 'hieu_luc_den' IS NOT NULL AND (x ->> 'hieu_luc_den')::timestamptz <= now());
  IF v_n > 0 THEN
    RAISE EXCEPTION 'Vai trò phải là chuyên viên tuyển dụng, trưởng bộ phận hoặc quản trị viên; phạm vi là phòng ban đang '
                    'hoạt động; thời hạn ở tương lai' USING ERRCODE = 'check_violation';
  END IF;
  IF (SELECT count(*) <> count(DISTINCT x ->> 'ma_vai_tro') FROM jsonb_array_elements(p_vai_tro) x) THEN
    RAISE EXCEPTION 'Mỗi vai trò chỉ gán một lần (một phạm vi)' USING ERRCODE = 'check_violation';
  END IF;
  IF p_nguoi_dung_id = v_qt AND NOT EXISTS (SELECT 1 FROM jsonb_array_elements(p_vai_tro) x
                                             WHERE x ->> 'ma_vai_tro' = 'quan_tri' AND x ->> 'hieu_luc_den' IS NULL) THEN
    RAISE EXCEPTION 'Không tự gỡ hay đặt hạn cho quyền quản trị của chính mình' USING ERRCODE = 'check_violation';
  END IF;

  DELETE FROM core.nguoi_dung_vai_tro ndvt
   USING core.vai_tro vt
   WHERE vt.vai_tro_id = ndvt.vai_tro_id AND ndvt.nguoi_dung_id = p_nguoi_dung_id
     AND vt.ma_vai_tro IN ('tuyen_dung', 'truong_bo_phan', 'quan_tri')
     AND NOT EXISTS (SELECT 1 FROM jsonb_array_elements(p_vai_tro) x WHERE x ->> 'ma_vai_tro' = vt.ma_vai_tro);
  INSERT INTO core.nguoi_dung_vai_tro AS ndvt (nguoi_dung_id, vai_tro_id, pham_vi_phong_ban_id, hieu_luc_den,
                                               nguoi_gan_id, ghi_chu)
  SELECT p_nguoi_dung_id, vt.vai_tro_id, (x ->> 'pham_vi_phong_ban_id')::uuid, (x ->> 'hieu_luc_den')::timestamptz,
         v_qt, nullif(btrim(x ->> 'ghi_chu'), '')
    FROM jsonb_array_elements(p_vai_tro) x
    JOIN core.vai_tro vt ON vt.ma_vai_tro = x ->> 'ma_vai_tro'
  ON CONFLICT (nguoi_dung_id, vai_tro_id) DO UPDATE
     SET pham_vi_phong_ban_id = EXCLUDED.pham_vi_phong_ban_id, hieu_luc_den = EXCLUDED.hieu_luc_den,
         nguoi_gan_id = EXCLUDED.nguoi_gan_id, ghi_chu = EXCLUDED.ghi_chu
   WHERE (ndvt.pham_vi_phong_ban_id, ndvt.hieu_luc_den, ndvt.ghi_chu)
         IS DISTINCT FROM (EXCLUDED.pham_vi_phong_ban_id, EXCLUDED.hieu_luc_den, EXCLUDED.ghi_chu);
  IF NOT core.con_quan_tri() THEN
    RAISE EXCEPTION 'Phải còn ít nhất một quản trị viên đang hoạt động' USING ERRCODE = 'check_violation';
  END IF;
  -- Vai trò nằm trong token: thu hồi phiên để người đó đăng nhập lại với vai trò mới (trừ chính mình).
  IF p_nguoi_dung_id <> v_qt THEN
    UPDATE core.phien_dang_nhap SET thu_hoi_luc = now()
     WHERE nguoi_dung_id = p_nguoi_dung_id AND thu_hoi_luc IS NULL;
  END IF;
  SELECT count(*) INTO v_n FROM core.nguoi_dung_vai_tro ndvt JOIN core.vai_tro vt USING (vai_tro_id)
   WHERE ndvt.nguoi_dung_id = p_nguoi_dung_id AND vt.ma_vai_tro IN ('tuyen_dung', 'truong_bo_phan', 'quan_tri');
  RETURN v_n;
END $$;

-- Mời nhân viên: tài khoản chờ kích hoạt, không mật khẩu, nguồn quan_tri_tao, vai trò như trên; thư mời có đường dẫn đặt
-- mật khẩu (mã kich_hoat 7 ngày, sinh lúc gửi). Email đã có tài khoản thì báo — quản trị viên tìm tài khoản đó mà gán vai trò.
CREATE OR REPLACE FUNCTION core.moi_nhan_vien(p_ho_ten text, p_email text, p_phong_ban_id uuid, p_vai_tro jsonb)
RETURNS uuid
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = core, pg_catalog
AS $$
DECLARE
  v_qt uuid := core.nguoi_dung_hien_tai();
  v_email core.d_email := lower(btrim(p_email));
  v_id uuid;
BEGIN
  IF v_qt IS NULL OR current_setting('role') <> 'dis_quan_tri' THEN
    RAISE EXCEPTION 'Chỉ quản trị viên mời được nhân viên' USING ERRCODE = 'insufficient_privilege';
  END IF;
  IF nullif(btrim(p_ho_ten), '') IS NULL OR jsonb_array_length(coalesce(p_vai_tro, '[]')) = 0 THEN
    RAISE EXCEPTION 'Cần họ tên và ít nhất một vai trò' USING ERRCODE = 'check_violation';
  END IF;
  IF EXISTS (SELECT 1 FROM core.nguoi_dung nd WHERE nd.email OPERATOR(ext.=) v_email AND nd.ngay_xoa IS NULL) THEN
    RAISE EXCEPTION 'Email này đã có tài khoản — tìm tài khoản đó để gán vai trò' USING ERRCODE = 'check_violation';
  END IF;
  INSERT INTO core.nguoi_dung (ho_ten, email, phong_ban_id, trang_thai, nguon_tai_khoan, nguoi_tao_id)
  VALUES (btrim(p_ho_ten), v_email, p_phong_ban_id, 'cho_kich_hoat', 'quan_tri_tao', v_qt)
  RETURNING nguoi_dung_id INTO v_id;
  PERFORM core.dat_vai_tro_noi_bo(v_id, p_vai_tro);
  PERFORM core.xep_thu(v_id, 'moi_nhan_vien', jsonb_build_object(
    'nguoi_moi', (SELECT ho_ten FROM core.nguoi_dung WHERE nguoi_dung_id = v_qt),
    'vai_tro', (SELECT string_agg(vt.ten_vai_tro, ', ' ORDER BY vt.ten_vai_tro)
                  FROM core.nguoi_dung_vai_tro ndvt JOIN core.vai_tro vt USING (vai_tro_id)
                 WHERE ndvt.nguoi_dung_id = v_id)));
  RETURN v_id;
END $$;

-- Khoá / mở khoá một tài khoản (cả ứng viên). Khoá thì thu hồi mọi phiên; mở khoá tài khoản chưa có mật khẩu thì về
-- chờ kích hoạt. Không tự khoá chính mình, không khoá quản trị viên cuối cùng. Trả trạng thái mới.
CREATE OR REPLACE FUNCTION core.khoa_tai_khoan(p_nguoi_dung_id uuid, p_khoa boolean)
RETURNS text
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = core, pg_catalog
AS $$
DECLARE
  v_qt uuid := core.nguoi_dung_hien_tai();
  v_tt core.e_trang_thai_tai_khoan;
BEGIN
  IF v_qt IS NULL OR current_setting('role') <> 'dis_quan_tri' THEN
    RAISE EXCEPTION 'Chỉ quản trị viên khoá được tài khoản' USING ERRCODE = 'insufficient_privilege';
  END IF;
  IF p_khoa AND p_nguoi_dung_id = v_qt THEN
    RAISE EXCEPTION 'Không tự khoá tài khoản của chính mình' USING ERRCODE = 'check_violation';
  END IF;
  UPDATE core.nguoi_dung nd
     SET trang_thai = CASE WHEN p_khoa THEN 'da_khoa'
                           WHEN nd.mat_khau_hash IS NULL AND nd.nguon_tai_khoan <> 'sso' THEN 'cho_kich_hoat'
                           ELSE 'dang_hoat_dong' END::core.e_trang_thai_tai_khoan,
         so_lan_dang_nhap_sai = 0, khoa_den = NULL
   WHERE nd.nguoi_dung_id = p_nguoi_dung_id AND nd.ngay_xoa IS NULL
  RETURNING nd.trang_thai INTO v_tt;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Không tìm thấy tài khoản' USING ERRCODE = 'check_violation';
  END IF;
  IF p_khoa THEN
    UPDATE core.phien_dang_nhap SET thu_hoi_luc = now()
     WHERE nguoi_dung_id = p_nguoi_dung_id AND thu_hoi_luc IS NULL;
    IF NOT core.con_quan_tri() THEN
      RAISE EXCEPTION 'Phải còn ít nhất một quản trị viên đang hoạt động' USING ERRCODE = 'check_violation';
    END IF;
  END IF;
  RETURN v_tt::text;
END $$;

-- Gửi lại thư cho một tài khoản: nhân viên được mời chưa kích hoạt → thư mời mới; còn lại → thư đặt lại mật khẩu (đặt
-- mật khẩu = kích hoạt, như quên mật khẩu). Mã cũ cùng mục đích hết hiệu lực khi thư mới gửi (ghi_ma_cho_thu). Mỗi tài
-- khoản tối đa một thư mỗi 2 phút. Trả loại thư.
CREATE OR REPLACE FUNCTION core.gui_lai_thu_tai_khoan(p_nguoi_dung_id uuid)
RETURNS text
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = core, pg_catalog
AS $$
DECLARE
  v_qt uuid := core.nguoi_dung_hien_tai();
  nd record;
  v_loai core.e_loai_thu;
BEGIN
  IF v_qt IS NULL OR current_setting('role') <> 'dis_quan_tri' THEN
    RAISE EXCEPTION 'Chỉ quản trị viên gửi được thư tài khoản' USING ERRCODE = 'insufficient_privilege';
  END IF;
  SELECT * INTO nd FROM core.nguoi_dung WHERE nguoi_dung_id = p_nguoi_dung_id AND ngay_xoa IS NULL;
  IF NOT FOUND OR nd.trang_thai = 'da_khoa' THEN
    RAISE EXCEPTION 'Tài khoản không tồn tại hoặc đang bị khoá' USING ERRCODE = 'check_violation';
  END IF;
  IF nd.nguon_tai_khoan = 'sso' THEN
    RAISE EXCEPTION 'Tài khoản đăng nhập một lần không dùng mật khẩu' USING ERRCODE = 'check_violation';
  END IF;
  v_loai := CASE WHEN nd.trang_thai = 'cho_kich_hoat' AND nd.nguon_tai_khoan = 'quan_tri_tao' THEN 'moi_nhan_vien'
                 ELSE 'dat_lai_mat_khau' END;
  IF EXISTS (SELECT 1 FROM core.thu_cho_gui t WHERE t.nguoi_dung_id = p_nguoi_dung_id AND t.loai_thu = v_loai
                AND t.ngay_tao > now() - interval '2 minutes') THEN
    RAISE EXCEPTION 'Vừa gửi thư cho tài khoản này — chờ 2 phút' USING ERRCODE = 'check_violation';
  END IF;
  PERFORM core.xep_thu(p_nguoi_dung_id, v_loai, CASE WHEN v_loai = 'moi_nhan_vien' THEN jsonb_build_object(
    'nguoi_moi', (SELECT ho_ten FROM core.nguoi_dung WHERE nguoi_dung_id = v_qt),
    'vai_tro', (SELECT string_agg(vt.ten_vai_tro, ', ' ORDER BY vt.ten_vai_tro)
                  FROM core.nguoi_dung_vai_tro ndvt JOIN core.vai_tro vt USING (vai_tro_id)
                 WHERE ndvt.nguoi_dung_id = p_nguoi_dung_id)) ELSE '{}'::jsonb END);
  RETURN v_loai::text;
END $$;

-- Chuyên viên / trưởng bộ phận đề xuất kỹ năng chưa có trong danh mục (ví dụ khi khai tiêu chí hoặc sửa thông tin CV). Kỹ
-- năng mới CHƯA duyệt — chưa dùng được ở tiêu chí, bộ trích chưa đọc — tới khi quản trị viên duyệt (UC-19). Qua hàm vì
-- da_duyet mặc định true: GRANT INSERT theo cột cũng sẽ sinh kỹ năng đã duyệt. Tên trùng (không phân biệt dấu, hoa thường)
-- với kỹ năng hay từ đồng nghĩa đã có thì trả kỹ năng đó, không tạo mới.
CREATE OR REPLACE FUNCTION danh_muc.de_xuat_ky_nang(p_ten text, p_mo_ta text DEFAULT NULL)
RETURNS TABLE (ky_nang_id uuid, ten_chuan text, trang_thai text)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = danh_muc, core, pg_catalog
AS $$
#variable_conflict use_column
DECLARE
  v_ten text := regexp_replace(btrim(p_ten), '\s+', ' ', 'g');
  k record;
BEGIN
  IF core.nguoi_dung_hien_tai() IS NULL OR current_setting('role') NOT IN ('dis_tuyen_dung', 'dis_truong_bo_phan') THEN
    RAISE EXCEPTION 'Chỉ chuyên viên, trưởng bộ phận đề xuất được kỹ năng' USING ERRCODE = 'insufficient_privilege';
  END IF;
  IF v_ten IS NULL OR length(v_ten) NOT BETWEEN 1 AND 80 THEN
    RAISE EXCEPTION 'Tên kỹ năng dài 1 – 80 ký tự' USING ERRCODE = 'check_violation';
  END IF;
  SELECT kn.ky_nang_id, kn.ten_chuan, kn.da_duyet, kn.dang_hoat_dong INTO k
    FROM danh_muc.ky_nang kn
   WHERE lower(core.bo_dau(kn.ten_chuan)) = lower(core.bo_dau(v_ten))
      OR EXISTS (SELECT 1 FROM danh_muc.tu_dong_nghia t WHERE t.ky_nang_id = kn.ky_nang_id
                    AND lower(core.bo_dau(t.tu_dong_nghia)) = lower(core.bo_dau(v_ten)))
   ORDER BY kn.da_duyet DESC
   LIMIT 1;
  IF FOUND THEN
    RETURN QUERY SELECT k.ky_nang_id, k.ten_chuan,
      CASE WHEN k.da_duyet AND k.dang_hoat_dong THEN 'da_co' WHEN k.dang_hoat_dong THEN 'cho_duyet' ELSE 'da_tu_choi' END;
    RETURN;
  END IF;
  INSERT INTO danh_muc.ky_nang (ten_chuan, mo_ta, da_duyet, nguoi_tao_id)
  VALUES (v_ten, nullif(btrim(p_mo_ta), ''), false, core.nguoi_dung_hien_tai())
  RETURNING danh_muc.ky_nang.ky_nang_id INTO k;
  RETURN QUERY SELECT k.ky_nang_id, v_ten, 'da_de_xuat'::text;
END $$;
"""

CAC_HAM = ("core.con_quan_tri()", "core.dat_vai_tro_noi_bo(uuid, jsonb)", "core.moi_nhan_vien(text, text, uuid, jsonb)",
           "core.khoa_tai_khoan(uuid, boolean)", "core.gui_lai_thu_tai_khoan(uuid)", "danh_muc.de_xuat_ky_nang(text, text)")


def upgrade() -> None:
    op.execute("SET ROLE dis_owner")
    op.execute("ALTER TYPE core.e_loai_thu ADD VALUE IF NOT EXISTS 'moi_nhan_vien'")
    op.execute(GHI_MA_MOI)
    # Kiểu trả về đổi (thêm la_nhan_vien) → không CREATE OR REPLACE được: xoá, tạo lại, cấp lại như 12_phan_quyen.sql.
    op.execute("DROP FUNCTION core.xem_ma_xac_thuc(bytea)")
    op.execute(XEM_MA_MOI)
    op.execute("REVOKE ALL ON FUNCTION core.xem_ma_xac_thuc(bytea) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION core.xem_ma_xac_thuc(bytea) TO dis_app")
    op.execute(HAM)
    for h in CAC_HAM:
        op.execute(f"REVOKE ALL ON FUNCTION {h} FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION core.dat_vai_tro_noi_bo(uuid, jsonb), core.moi_nhan_vien(text, text, uuid, jsonb), "
               "core.khoa_tai_khoan(uuid, boolean), core.gui_lai_thu_tai_khoan(uuid) TO dis_quan_tri")
    op.execute("GRANT EXECUTE ON FUNCTION danh_muc.de_xuat_ky_nang(text, text) TO dis_tuyen_dung, dis_truong_bo_phan")


def downgrade() -> None:
    op.execute("SET ROLE dis_owner")
    for h in reversed(CAC_HAM):
        op.execute(f"DROP FUNCTION {h}")
    op.execute("DROP FUNCTION core.xem_ma_xac_thuc(bytea)")
    op.execute(XEM_MA_CU)
    op.execute("REVOKE ALL ON FUNCTION core.xem_ma_xac_thuc(bytea) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION core.xem_ma_xac_thuc(bytea) TO dis_app")
    op.execute(GHI_MA_CU)
