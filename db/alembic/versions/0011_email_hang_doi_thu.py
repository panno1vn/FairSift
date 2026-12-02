"""Email: hàng đợi thư, mã dùng một lần trong đường dẫn, ứng tuyển nhanh, role dis_gui_thu

Revision ID: 0011
Revises: 0010
Ngày tạo: 2026-10-17

Kế hoạch cải tiến đợt 2, giai đoạn 2 (``docs/ke-hoach-cai-tien-dot-2.md``).

1. Role cụm ``dis_gui_thu`` (tiến trình gửi thư) — như ``dis_khach`` ở 0009: tạo nếu chưa có, ``dis_app`` SET ROLE sang
   được nhưng không thừa hưởng quyền; hạ cấp không xoá role (dùng chung cho mọi database trong cụm).
2. ENUM ``core.e_loai_thu``, ``e_trang_thai_thu``, ``e_muc_dich_ma``; bảng ``core.thu_cho_gui`` (hàng đợi thư),
   ``core.ma_xac_thuc`` (chỉ lưu SHA-256 của mã); cột ``nguoi_dung.ngay_xac_minh_email``.
3. Hàm: ``core.xep_thu`` (nội bộ), quên mật khẩu, ghi mã lúc gửi, xem / dùng mã (đặt mật khẩu, xác minh email), gửi
   lại thư xác minh, ``core.ung_tuyen_nhanh``, ``tuyen_dung.xep_thu_ket_qua``; trigger "đã nhận hồ sơ" trên đơn.
   ``dang_ky_ung_vien`` xếp thư xác minh; ``ho_so.nhap_cv_ho`` xếp thư kích hoạt cho hồ sơ mới và gộp vào tài khoản tự
   đăng ký khi email đã xác minh. Phép thử phân quyền 27.

SQL chép nguyên văn từ ``db/sql`` / ``db/ddl`` lúc viết migration (bản cũ của hai hàm sửa lấy từ 0010).
"""
from __future__ import annotations

from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None

KIEU = r"""
CREATE TYPE core.e_loai_thu AS ENUM ('xac_minh_email', 'dat_lai_mat_khau', 'kich_hoat_nhap_ho', 'ung_tuyen_nhanh', 'email_da_co_tai_khoan', 'da_nhan_ho_so', 'ket_qua_chua_phu_hop', 'ket_qua_trung_tuyen');
CREATE TYPE core.e_trang_thai_thu AS ENUM ('cho_gui', 'dang_gui', 'da_gui', 'loi');
CREATE TYPE core.e_muc_dich_ma AS ENUM ('xac_minh_email', 'dat_lai_mat_khau', 'kich_hoat', 'ung_tuyen_nhanh');
"""

BANG = r"""
CREATE TABLE core.thu_cho_gui (
	thu_id UUID DEFAULT core.id_moi() NOT NULL, 
	nguoi_dung_id UUID NOT NULL, 
	email_nhan core.d_email NOT NULL, 
	loai_thu core.e_loai_thu NOT NULL, 
	du_lieu JSONB DEFAULT '{}'::jsonb NOT NULL, 
	trang_thai core.e_trang_thai_thu DEFAULT 'cho_gui' NOT NULL, 
	so_lan_thu SMALLINT DEFAULT 0 NOT NULL, 
	gui_sau TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	loi_gan_nhat TEXT, 
	ngay_gui TIMESTAMP WITH TIME ZONE, 
	ngay_tao TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	ngay_cap_nhat TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (thu_id), 
	CHECK (so_lan_thu BETWEEN 0 AND 5), 
	CONSTRAINT thu_da_gui_ck CHECK (trang_thai <> 'da_gui' OR ngay_gui IS NOT NULL), 
	CONSTRAINT thu_loi_ck CHECK (trang_thai <> 'loi' OR loi_gan_nhat IS NOT NULL), 
	FOREIGN KEY(nguoi_dung_id) REFERENCES core.nguoi_dung (nguoi_dung_id) ON DELETE CASCADE
);

CREATE INDEX thu_hang_doi_idx ON core.thu_cho_gui (gui_sau) WHERE trang_thai = 'cho_gui';

CREATE INDEX thu_nguoi_nhan_idx ON core.thu_cho_gui (nguoi_dung_id, ngay_tao DESC);

COMMENT ON COLUMN core.thu_cho_gui.du_lieu IS 'Tham số của mẫu thư (họ tên, tên tin…) — không chứa mã trong đường dẫn';

CREATE TABLE core.ma_xac_thuc (
	ma_id UUID DEFAULT core.id_moi() NOT NULL, 
	nguoi_dung_id UUID NOT NULL, 
	muc_dich core.e_muc_dich_ma NOT NULL, 
	ma_bam BYTEA NOT NULL, 
	thu_id UUID, 
	du_lieu JSONB DEFAULT '{}'::jsonb NOT NULL, 
	het_han TIMESTAMP WITH TIME ZONE NOT NULL, 
	da_dung_luc TIMESTAMP WITH TIME ZONE, 
	ngay_tao TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (ma_id), 
	CHECK (octet_length(ma_bam) = 32), 
	CONSTRAINT ma_het_han_ck CHECK (het_han > ngay_tao), 
	FOREIGN KEY(nguoi_dung_id) REFERENCES core.nguoi_dung (nguoi_dung_id) ON DELETE CASCADE, 
	UNIQUE (ma_bam), 
	FOREIGN KEY(thu_id) REFERENCES core.thu_cho_gui (thu_id) ON DELETE SET NULL
);

CREATE INDEX ma_con_hieu_luc_idx ON core.ma_xac_thuc (nguoi_dung_id, muc_dich) WHERE da_dung_luc IS NULL;

COMMENT ON COLUMN core.ma_xac_thuc.du_lieu IS 'Ứng tuyển nhanh: tin, CV, kênh của đơn sẽ tạo khi người nhận bấm đường dẫn';
"""

COT_XAC_MINH = r"""
COMMENT ON COLUMN core.nguoi_dung.ngay_xac_minh_email IS 'Lúc chủ email bấm đường dẫn gửi tới email đó (xác minh / đặt mật khẩu); NULL = chưa xác minh';
"""

DANG_KY_MOI = r"""
CREATE OR REPLACE FUNCTION core.dang_ky_ung_vien(p_ho_ten text, p_email text, p_mat_khau_hash text,
                                                 p_thuat_toan_bam text, p_dong_y_xu_ly_dlcn boolean)
RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = core, pg_catalog
AS $$
DECLARE
  v_id uuid;
  v_vai_tro uuid;
BEGIN
  IF p_dong_y_xu_ly_dlcn IS NOT TRUE THEN
    RAISE EXCEPTION 'Phải đồng ý cho xử lý dữ liệu cá nhân mới đăng ký được'
      USING ERRCODE = 'check_violation';
  END IF;
  SELECT vt.vai_tro_id INTO STRICT v_vai_tro FROM core.vai_tro vt WHERE vt.ma_vai_tro = 'ung_vien';
  INSERT INTO core.nguoi_dung (ho_ten, email, mat_khau_hash, thuat_toan_bam, trang_thai,
                               dong_y_xu_ly_dlcn, ngay_dong_y_dlcn)
  VALUES (btrim(p_ho_ten), p_email, p_mat_khau_hash, p_thuat_toan_bam, 'dang_hoat_dong', true, now())
  RETURNING nguoi_dung_id INTO v_id;
  INSERT INTO core.ung_vien (nguoi_dung_id) VALUES (v_id);
  INSERT INTO core.nguoi_dung_vai_tro (nguoi_dung_id, vai_tro_id, ghi_chu)
  VALUES (v_id, v_vai_tro, 'Tự đăng ký');
  -- Thư xác minh email (0011). Tài khoản vẫn dùng được ngay; xác minh là điều kiện để gộp hồ sơ chuyên viên nhập
  -- hộ vào tài khoản này (ho_so.nhap_cv_ho).
  PERFORM core.xep_thu(v_id, 'xac_minh_email');
  RETURN v_id;
END $$;
"""

DANG_KY_CU = r"""
CREATE OR REPLACE FUNCTION core.dang_ky_ung_vien(p_ho_ten text, p_email text, p_mat_khau_hash text,
                                                 p_thuat_toan_bam text, p_dong_y_xu_ly_dlcn boolean)
RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = core, pg_catalog
AS $$
DECLARE
  v_id uuid;
  v_vai_tro uuid;
BEGIN
  IF p_dong_y_xu_ly_dlcn IS NOT TRUE THEN
    RAISE EXCEPTION 'Phải đồng ý cho xử lý dữ liệu cá nhân mới đăng ký được'
      USING ERRCODE = 'check_violation';
  END IF;
  SELECT vt.vai_tro_id INTO STRICT v_vai_tro FROM core.vai_tro vt WHERE vt.ma_vai_tro = 'ung_vien';
  INSERT INTO core.nguoi_dung (ho_ten, email, mat_khau_hash, thuat_toan_bam, trang_thai,
                               dong_y_xu_ly_dlcn, ngay_dong_y_dlcn)
  VALUES (btrim(p_ho_ten), p_email, p_mat_khau_hash, p_thuat_toan_bam, 'dang_hoat_dong', true, now())
  RETURNING nguoi_dung_id INTO v_id;
  INSERT INTO core.ung_vien (nguoi_dung_id) VALUES (v_id);
  INSERT INTO core.nguoi_dung_vai_tro (nguoi_dung_id, vai_tro_id, ghi_chu)
  VALUES (v_id, v_vai_tro, 'Tự đăng ký');
  RETURN v_id;
END $$;
"""

HAM_THU = r"""
-- Xếp một thư cho người dùng. Không cấp cho role nào: chỉ hàm / trigger SECURITY DEFINER (chủ là dis_owner) gọi.
-- Họ tên chụp vào du_lieu để tiến trình gửi thư không phải đọc bảng người dùng.
CREATE OR REPLACE FUNCTION core.xep_thu(p_nguoi_dung_id uuid, p_loai core.e_loai_thu, p_du_lieu jsonb DEFAULT '{}')
RETURNS uuid
LANGUAGE sql
SET search_path = core, pg_catalog
AS $$
  INSERT INTO core.thu_cho_gui (nguoi_dung_id, email_nhan, loai_thu, du_lieu)
  SELECT nd.nguoi_dung_id, nd.email, p_loai, jsonb_build_object('ho_ten', nd.ho_ten) || p_du_lieu
    FROM core.nguoi_dung nd
   WHERE nd.nguoi_dung_id = p_nguoi_dung_id AND nd.ngay_xoa IS NULL
  RETURNING thu_id
$$;

-- Quên mật khẩu (dis_app, chưa đăng nhập). Không bao giờ báo email có tồn tại hay không; mỗi tài khoản tối đa một thư
-- mỗi 2 phút. Tài khoản chờ kích hoạt (nhập hộ, ứng tuyển nhanh) cũng nhận được: đặt mật khẩu = kích hoạt.
CREATE OR REPLACE FUNCTION core.yeu_cau_dat_lai_mat_khau(p_email text)
RETURNS void
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = core, pg_catalog
AS $$
DECLARE
  v_id uuid;
BEGIN
  SELECT nd.nguoi_dung_id INTO v_id
    FROM core.nguoi_dung nd
   WHERE nd.email OPERATOR(ext.=) p_email::core.d_email
     AND nd.ngay_xoa IS NULL AND nd.trang_thai IN ('dang_hoat_dong', 'cho_kich_hoat');
  IF v_id IS NULL OR EXISTS (SELECT 1 FROM core.thu_cho_gui t
                              WHERE t.nguoi_dung_id = v_id AND t.loai_thu = 'dat_lai_mat_khau'
                                AND t.ngay_tao > now() - interval '2 minutes') THEN
    RETURN;
  END IF;
  PERFORM core.xep_thu(v_id, 'dat_lai_mat_khau');
EXCEPTION WHEN check_violation THEN
  RETURN;   -- chuỗi không phải email
END $$;

-- Tiến trình gửi thư ghi mã băm cho thư đang gửi (dis_gui_thu). Chỉ ghi được cho thư đang ở dang_gui và thuộc loại
-- cần đường dẫn có mã — không tự cấp mã cho tài khoản bất kỳ được. Mã đặt lại mật khẩu / kích hoạt mới thì mã cũ
-- cùng mục đích hết hiệu lực.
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

-- Thông tin của một mã cho trang "đặt mật khẩu" (dis_app): mục đích, họ tên, có cần đồng ý xử lý dữ liệu không, tin
-- của ứng tuyển nhanh. Không tiêu mã. Mã lạ thì trả rỗng.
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

-- Đặt mật khẩu bằng mã (dis_app): quên mật khẩu, kích hoạt hồ sơ nhập hộ, xác nhận ứng tuyển nhanh. Mật khẩu đã băm
-- ở ứng dụng. Kích hoạt tài khoản chờ kích hoạt, đánh dấu email đã xác minh, thu hồi MỌI phiên cũ, tiêu mã. Ứng tuyển
-- nhanh: tạo đơn lúc này (tin còn nhận hồ sơ), không phải lúc gửi biểu mẫu — hồ sơ chưa xác nhận email không lọt vào
-- bảng xếp hạng.
CREATE OR REPLACE FUNCTION core.dat_mat_khau_bang_ma(p_ma_bam bytea, p_mat_khau_hash text, p_thuat_toan_bam text,
                                                     p_dong_y_xu_ly_dlcn boolean)
RETURNS TABLE (nguoi_dung_id uuid, vai_tro text[], don_id uuid)
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = core, ho_so, tuyen_dung, pg_catalog
AS $$
#variable_conflict use_column
DECLARE
  m record;
  nd record;
  v_don uuid;
BEGIN
  SELECT * INTO m FROM core.ma_xac_thuc x
   WHERE x.ma_bam = p_ma_bam AND x.muc_dich IN ('dat_lai_mat_khau', 'kich_hoat', 'ung_tuyen_nhanh')
     FOR UPDATE;
  IF NOT FOUND OR m.da_dung_luc IS NOT NULL OR m.het_han <= now() THEN
    RAISE EXCEPTION 'Đường dẫn đã hết hạn hoặc đã được dùng — hãy yêu cầu thư mới';
  END IF;
  SELECT * INTO nd FROM core.nguoi_dung x WHERE x.nguoi_dung_id = m.nguoi_dung_id AND x.ngay_xoa IS NULL FOR UPDATE;
  IF NOT FOUND OR nd.trang_thai NOT IN ('dang_hoat_dong', 'cho_kich_hoat') THEN
    RAISE EXCEPTION 'Tài khoản đang bị khoá — liên hệ bộ phận tuyển dụng';
  END IF;
  IF NOT nd.dong_y_xu_ly_dlcn AND p_dong_y_xu_ly_dlcn IS NOT TRUE THEN
    RAISE EXCEPTION 'Cần đồng ý cho xử lý dữ liệu cá nhân để kích hoạt tài khoản' USING ERRCODE = 'check_violation';
  END IF;
  UPDATE core.nguoi_dung x
     SET mat_khau_hash = p_mat_khau_hash, thuat_toan_bam = p_thuat_toan_bam, ngay_doi_mat_khau = now(),
         trang_thai = 'dang_hoat_dong', so_lan_dang_nhap_sai = 0, khoa_den = NULL,
         ngay_xac_minh_email = coalesce(x.ngay_xac_minh_email, now()),
         ngay_dong_y_dlcn = CASE WHEN x.dong_y_xu_ly_dlcn THEN x.ngay_dong_y_dlcn ELSE now() END,
         dong_y_xu_ly_dlcn = true
   WHERE x.nguoi_dung_id = m.nguoi_dung_id;
  UPDATE core.phien_dang_nhap x SET thu_hoi_luc = now()
   WHERE x.nguoi_dung_id = m.nguoi_dung_id AND x.thu_hoi_luc IS NULL;
  UPDATE core.ma_xac_thuc x SET da_dung_luc = now()
   WHERE x.nguoi_dung_id = m.nguoi_dung_id AND x.da_dung_luc IS NULL
     AND x.muc_dich IN ('dat_lai_mat_khau', 'kich_hoat', 'ung_tuyen_nhanh');

  IF m.muc_dich = 'ung_tuyen_nhanh'
     AND EXISTS (SELECT 1 FROM tuyen_dung.vi_tri_tuyen_dung vt
                  WHERE vt.vi_tri_id = (m.du_lieu ->> 'vi_tri_id')::uuid AND vt.trang_thai = 'dang_dang'
                    AND (vt.han_nop_ho_so IS NULL OR vt.han_nop_ho_so >= CURRENT_DATE))
     AND NOT EXISTS (SELECT 1 FROM tuyen_dung.don_ung_tuyen d
                      JOIN core.ung_vien uv ON uv.ung_vien_id = d.ung_vien_id
                     WHERE d.vi_tri_id = (m.du_lieu ->> 'vi_tri_id')::uuid AND uv.nguoi_dung_id = m.nguoi_dung_id
                       AND d.trang_thai NOT IN ('khong_trung_tuyen', 'ung_vien_tu_choi', 'rut_ho_so', 'khong_phan_hoi'))
  THEN
    INSERT INTO tuyen_dung.don_ung_tuyen (vi_tri_id, ung_vien_id, cv_id, nguon_ung_tuyen)
    SELECT (m.du_lieu ->> 'vi_tri_id')::uuid, uv.ung_vien_id, (m.du_lieu ->> 'cv_id')::uuid,
           coalesce(m.du_lieu ->> 'nguon', 'trang_cong_ty')::tuyen_dung.e_nguon_ung_tuyen
      FROM core.ung_vien uv WHERE uv.nguoi_dung_id = m.nguoi_dung_id
    RETURNING don_id INTO v_don;
  END IF;

  RETURN QUERY
  SELECT m.nguoi_dung_id,
         coalesce((SELECT array_agg(DISTINCT vt.role_database::text)
                     FROM core.nguoi_dung_vai_tro ndvt
                     JOIN core.vai_tro vt ON vt.vai_tro_id = ndvt.vai_tro_id
                    WHERE ndvt.nguoi_dung_id = m.nguoi_dung_id
                      AND ndvt.hieu_luc_tu <= now()
                      AND (ndvt.hieu_luc_den IS NULL OR ndvt.hieu_luc_den > now())), '{}'::text[]),
         v_don;
END $$;

-- Xác minh email bằng mã (dis_app). Mã chỉ có hiệu lực cho đúng địa chỉ đã nhận thư.
CREATE OR REPLACE FUNCTION core.xac_minh_email_bang_ma(p_ma_bam bytea)
RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = core, pg_catalog
AS $$
DECLARE
  m record;
  v_ok boolean;
BEGIN
  SELECT x.ma_id, x.nguoi_dung_id, t.email_nhan INTO m
    FROM core.ma_xac_thuc x
    LEFT JOIN core.thu_cho_gui t ON t.thu_id = x.thu_id
   WHERE x.ma_bam = p_ma_bam AND x.muc_dich = 'xac_minh_email' AND x.da_dung_luc IS NULL AND x.het_han > now()
     FOR UPDATE OF x;
  IF NOT FOUND THEN
    RETURN false;
  END IF;
  UPDATE core.nguoi_dung nd SET ngay_xac_minh_email = coalesce(nd.ngay_xac_minh_email, now())
   WHERE nd.nguoi_dung_id = m.nguoi_dung_id AND nd.ngay_xoa IS NULL
     AND (m.email_nhan IS NULL OR nd.email OPERATOR(ext.=) m.email_nhan);
  v_ok := FOUND;
  UPDATE core.ma_xac_thuc SET da_dung_luc = now() WHERE ma_id = m.ma_id;
  RETURN v_ok;
END $$;

-- Ứng viên đang đăng nhập xin gửi lại thư xác minh (tối đa một thư mỗi 5 phút).
CREATE OR REPLACE FUNCTION core.gui_lai_xac_minh()
RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = core, pg_catalog
AS $$
DECLARE
  v_id uuid := core.nguoi_dung_hien_tai();
BEGIN
  IF v_id IS NULL OR EXISTS (SELECT 1 FROM core.nguoi_dung WHERE nguoi_dung_id = v_id AND ngay_xac_minh_email IS NOT NULL)
     OR EXISTS (SELECT 1 FROM core.thu_cho_gui t WHERE t.nguoi_dung_id = v_id AND t.loai_thu = 'xac_minh_email'
                  AND t.ngay_tao > now() - interval '5 minutes') THEN
    RETURN false;
  END IF;
  PERFORM core.xep_thu(v_id, 'xac_minh_email');
  RETURN true;
END $$;
"""

NHAP_MOI = r"""
CREATE OR REPLACE FUNCTION ho_so.nhap_cv_ho(p_dong_id uuid, p_ho_ten text DEFAULT NULL,
                                            p_email text DEFAULT NULL, p_so_dien_thoai text DEFAULT NULL)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ho_so, core, tuyen_dung, pg_catalog
AS $$
DECLARE
  v_nguoi uuid := core.nguoi_dung_hien_tai();
  d record;
  v_ho_ten text;
  v_email core.d_email;
  v_sdt core.d_dien_thoai;
  v_nd uuid;
  v_uv uuid;
  v_cv uuid;
  v_don uuid;
  v_nguon_tk core.e_nguon_tai_khoan;
  v_xac_minh timestamptz;
  v_moi boolean := false;
  v_ly_do text;
  v_ghi_chu text;
BEGIN
  -- current_user ở đây là chủ hàm; role người gọi đã SET ROLE nằm trong tham số 'role'.
  IF v_nguoi IS NULL OR current_setting('role') <> 'dis_tuyen_dung' THEN
    RAISE EXCEPTION 'Chỉ chuyên viên tuyển dụng nhập CV hộ được' USING ERRCODE = 'insufficient_privilege';
  END IF;
  SELECT dl.*, lo.vi_tri_id, lo.nguon_ung_tuyen, vt.phong_ban_id, vt.trang_thai AS trang_thai_tin, vt.tieu_de,
         vt.ma_vi_tri
    INTO d
    FROM tuyen_dung.dong_lo_nhap dl
    JOIN tuyen_dung.lo_nhap_cv lo         ON lo.lo_id = dl.lo_id
    JOIN tuyen_dung.vi_tri_tuyen_dung vt  ON vt.vi_tri_id = lo.vi_tri_id
   WHERE dl.dong_id = p_dong_id
     FOR UPDATE OF dl;
  IF NOT FOUND OR NOT core.trong_pham_vi(d.phong_ban_id) THEN
    RAISE EXCEPTION 'Dòng nhập không tồn tại hoặc ngoài phạm vi của bạn' USING ERRCODE = 'insufficient_privilege';
  END IF;
  IF d.trang_thai NOT IN ('da_doc', 'loi_doc') THEN
    RAISE EXCEPTION 'Dòng nhập đang ở trạng thái %, không xác nhận được', d.trang_thai
      USING ERRCODE = 'check_violation';
  END IF;
  IF d.trang_thai_tin NOT IN ('dang_dang', 'tam_dung') THEN
    RAISE EXCEPTION 'Tin không còn nhận hồ sơ (%)', d.trang_thai_tin USING ERRCODE = 'check_violation';
  END IF;

  -- Chuyên viên sửa / bổ sung thì dùng giá trị của chuyên viên, không thì dùng giá trị worker đọc được.
  -- Gán vào biến kiểu domain: email / SĐT sai định dạng ném check_violation ngay tại đây.
  v_ho_ten := coalesce(nullif(btrim(p_ho_ten), ''), d.ho_ten_doc_duoc);
  v_email  := coalesce(nullif(btrim(p_email), ''), d.email_doc_duoc::text);
  v_sdt    := coalesce(nullif(btrim(p_so_dien_thoai), ''), d.sdt_doc_duoc::text);
  IF v_ho_ten IS NULL OR v_email IS NULL THEN
    RAISE EXCEPTION 'Cần họ tên và email của ứng viên' USING ERRCODE = 'not_null_violation';
  END IF;

  -- 1. Cùng tệp với một CV đã có.
  SELECT cv.ung_vien_id, cv.cv_id INTO v_uv, v_cv
    FROM ho_so.ho_so_cv cv
   WHERE cv.ma_bam_tep = d.ma_bam_tep AND cv.ngay_xoa IS NULL
   ORDER BY cv.ngay_tai_len
   LIMIT 1;
  IF v_uv IS NOT NULL THEN
    v_ghi_chu := 'Trùng tệp với một CV đã có trong hệ thống';
  END IF;

  -- 2. Cùng email.
  IF v_uv IS NULL THEN
    SELECT nd.nguoi_dung_id, nd.nguon_tai_khoan, nd.ngay_xac_minh_email, uv.ung_vien_id
      INTO v_nd, v_nguon_tk, v_xac_minh, v_uv
      FROM core.nguoi_dung nd
      LEFT JOIN core.ung_vien uv ON uv.nguoi_dung_id = nd.nguoi_dung_id
     WHERE nd.email OPERATOR(ext.=) v_email AND nd.ngay_xoa IS NULL;   -- citext: không phân biệt hoa thường
    IF v_nd IS NOT NULL AND v_uv IS NULL THEN
      v_ly_do := 'Email trùng một tài khoản nội bộ';
    ELSIF v_nd IS NOT NULL AND v_nguon_tk <> 'chuyen_vien_nhap' AND v_xac_minh IS NULL THEN
      v_ly_do := 'Email trùng một tài khoản ứng viên chưa xác minh email — chưa gộp tự động; mời ứng viên xác '
              || 'minh email (thư đã gửi lúc đăng ký) hoặc nộp qua link của tin';
    ELSIF v_uv IS NOT NULL THEN
      v_ghi_chu := CASE WHEN v_nguon_tk = 'chuyen_vien_nhap' THEN 'Gộp với hồ sơ đã nhập trước đó (cùng email)'
                        ELSE 'Gộp với tài khoản ứng viên đã xác minh email' END;
    END IF;
    IF v_ly_do IS NOT NULL THEN
      UPDATE tuyen_dung.dong_lo_nhap
         SET trang_thai = 'bo_qua', loi = v_ly_do, nguoi_xac_nhan_id = v_nguoi, ngay_xac_nhan = now()
       WHERE dong_id = p_dong_id;
      RETURN jsonb_build_object('trang_thai', 'bo_qua', 'ghi_chu', v_ly_do);
    END IF;
  END IF;

  -- 3. Cùng số điện thoại — chỉ trong các hồ sơ nhập hộ, cùng lý do như email.
  IF v_uv IS NULL AND v_sdt IS NOT NULL THEN
    SELECT uv.ung_vien_id INTO v_uv
      FROM core.nguoi_dung nd
      JOIN core.ung_vien uv ON uv.nguoi_dung_id = nd.nguoi_dung_id
     WHERE nd.nguon_tai_khoan = 'chuyen_vien_nhap' AND nd.ngay_xoa IS NULL
       AND core.so_dien_thoai_chuan(nd.so_dien_thoai) = core.so_dien_thoai_chuan(v_sdt)
     ORDER BY nd.ngay_tao
     LIMIT 1;
    IF v_uv IS NOT NULL THEN
      v_ghi_chu := 'Gộp với hồ sơ đã nhập trước đó (cùng số điện thoại)';
    END IF;
  END IF;

  -- Đã có đơn chưa khép ở tin này (như chỉ mục don_dang_xu_ly_uq, DON_DA_KHEP trong db/models/kieu.py).
  IF v_uv IS NOT NULL THEN
    SELECT dn.don_id INTO v_don
      FROM tuyen_dung.don_ung_tuyen dn
     WHERE dn.vi_tri_id = d.vi_tri_id AND dn.ung_vien_id = v_uv
       AND dn.trang_thai NOT IN ('khong_trung_tuyen', 'ung_vien_tu_choi', 'rut_ho_so', 'khong_phan_hoi');
    IF v_don IS NOT NULL THEN
      UPDATE tuyen_dung.dong_lo_nhap
         SET trang_thai = 'da_co_don', ung_vien_id = v_uv, don_id = v_don, loi = NULL,
             nguoi_xac_nhan_id = v_nguoi, ngay_xac_nhan = now()
       WHERE dong_id = p_dong_id;
      RETURN jsonb_build_object('trang_thai', 'da_co_don', 'ung_vien_id', v_uv, 'don_id', v_don,
                                'ghi_chu', 'Ứng viên đã có đơn đang xử lý ở tin này');
    END IF;
  END IF;

  -- 4. Hồ sơ mới: chưa có mật khẩu, chưa đăng nhập được, chưa đồng ý xử lý dữ liệu trên hệ thống — căn cứ
  -- thu thập là lô nhập (ứng viên đã tự gửi CV cho công ty qua kênh của lô). Kích hoạt qua email: giai đoạn 2.
  IF v_uv IS NULL THEN
    INSERT INTO core.nguoi_dung (ho_ten, email, so_dien_thoai, mat_khau_hash, trang_thai, nguon_tai_khoan,
                                 nguoi_tao_id)
    VALUES (btrim(v_ho_ten), v_email, v_sdt, NULL, 'cho_kich_hoat', 'chuyen_vien_nhap', v_nguoi)
    RETURNING nguoi_dung_id INTO v_nd;
    INSERT INTO core.ung_vien (nguoi_dung_id) VALUES (v_nd) RETURNING ung_vien_id INTO v_uv;
    INSERT INTO core.nguoi_dung_vai_tro (nguoi_dung_id, vai_tro_id, nguoi_gan_id, ghi_chu)
    SELECT v_nd, vt.vai_tro_id, v_nguoi, 'Chuyên viên nhập CV hộ'
      FROM core.vai_tro vt WHERE vt.ma_vai_tro = 'ung_vien';
    v_ghi_chu := 'Hồ sơ mới';
    v_moi := true;
  END IF;

  IF v_cv IS NULL THEN
    INSERT INTO ho_so.ho_so_cv (ung_vien_id, ten_tep, khoa_luu_tru, dinh_dang, kich_thuoc_byte, ma_bam_tep,
                                phien_ban)
    VALUES (v_uv, d.ten_tep, d.khoa_luu_tru, d.dinh_dang, d.kich_thuoc_byte, d.ma_bam_tep,
            coalesce((SELECT max(c.phien_ban) FROM ho_so.ho_so_cv c
                       WHERE c.ung_vien_id = v_uv AND c.ngay_xoa IS NULL), 0) + 1)
    RETURNING cv_id INTO v_cv;
  END IF;

  INSERT INTO tuyen_dung.don_ung_tuyen (vi_tri_id, ung_vien_id, cv_id, nguon_ung_tuyen, nguoi_nhap_id)
  VALUES (d.vi_tri_id, v_uv, v_cv, d.nguon_ung_tuyen, v_nguoi)
  RETURNING don_id INTO v_don;
  UPDATE tuyen_dung.dong_lo_nhap
     SET trang_thai = 'da_nhap', ung_vien_id = v_uv, cv_id = v_cv, don_id = v_don, loi = NULL,
         nguoi_xac_nhan_id = v_nguoi, ngay_xac_nhan = now()
   WHERE dong_id = p_dong_id;
  -- Thư báo cho người được nhập hộ: công ty đã nhận CV qua kênh nào, dữ liệu dùng vào việc gì, đường dẫn kích
  -- hoạt tài khoản để theo dõi đơn (Nghị định 13/2023: người được thu thập dữ liệu phải được biết).
  IF v_moi THEN
    PERFORM core.xep_thu(v_nd, 'kich_hoat_nhap_ho',
                         jsonb_build_object('tieu_de', d.tieu_de, 'ma_vi_tri', d.ma_vi_tri, 'kenh', d.nguon_ung_tuyen));
  END IF;
  RETURN jsonb_build_object('trang_thai', 'da_nhap', 'ung_vien_id', v_uv, 'cv_id', v_cv, 'don_id', v_don,
                            'ghi_chu', v_ghi_chu, 'tai_khoan_moi', v_moi);
END $$;
"""

NHAP_CU = r"""
CREATE OR REPLACE FUNCTION ho_so.nhap_cv_ho(p_dong_id uuid, p_ho_ten text DEFAULT NULL,
                                            p_email text DEFAULT NULL, p_so_dien_thoai text DEFAULT NULL)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ho_so, core, tuyen_dung, pg_catalog
AS $$
DECLARE
  v_nguoi uuid := core.nguoi_dung_hien_tai();
  d record;
  v_ho_ten text;
  v_email core.d_email;
  v_sdt core.d_dien_thoai;
  v_nd uuid;
  v_uv uuid;
  v_cv uuid;
  v_don uuid;
  v_nguon_tk core.e_nguon_tai_khoan;
  v_ly_do text;
  v_ghi_chu text;
BEGIN
  -- current_user ở đây là chủ hàm; role người gọi đã SET ROLE nằm trong tham số 'role'.
  IF v_nguoi IS NULL OR current_setting('role') <> 'dis_tuyen_dung' THEN
    RAISE EXCEPTION 'Chỉ chuyên viên tuyển dụng nhập CV hộ được' USING ERRCODE = 'insufficient_privilege';
  END IF;
  SELECT dl.*, lo.vi_tri_id, lo.nguon_ung_tuyen, vt.phong_ban_id, vt.trang_thai AS trang_thai_tin
    INTO d
    FROM tuyen_dung.dong_lo_nhap dl
    JOIN tuyen_dung.lo_nhap_cv lo         ON lo.lo_id = dl.lo_id
    JOIN tuyen_dung.vi_tri_tuyen_dung vt  ON vt.vi_tri_id = lo.vi_tri_id
   WHERE dl.dong_id = p_dong_id
     FOR UPDATE OF dl;
  IF NOT FOUND OR NOT core.trong_pham_vi(d.phong_ban_id) THEN
    RAISE EXCEPTION 'Dòng nhập không tồn tại hoặc ngoài phạm vi của bạn' USING ERRCODE = 'insufficient_privilege';
  END IF;
  IF d.trang_thai NOT IN ('da_doc', 'loi_doc') THEN
    RAISE EXCEPTION 'Dòng nhập đang ở trạng thái %, không xác nhận được', d.trang_thai
      USING ERRCODE = 'check_violation';
  END IF;
  IF d.trang_thai_tin NOT IN ('dang_dang', 'tam_dung') THEN
    RAISE EXCEPTION 'Tin không còn nhận hồ sơ (%)', d.trang_thai_tin USING ERRCODE = 'check_violation';
  END IF;

  -- Chuyên viên sửa / bổ sung thì dùng giá trị của chuyên viên, không thì dùng giá trị worker đọc được.
  -- Gán vào biến kiểu domain: email / SĐT sai định dạng ném check_violation ngay tại đây.
  v_ho_ten := coalesce(nullif(btrim(p_ho_ten), ''), d.ho_ten_doc_duoc);
  v_email  := coalesce(nullif(btrim(p_email), ''), d.email_doc_duoc::text);
  v_sdt    := coalesce(nullif(btrim(p_so_dien_thoai), ''), d.sdt_doc_duoc::text);
  IF v_ho_ten IS NULL OR v_email IS NULL THEN
    RAISE EXCEPTION 'Cần họ tên và email của ứng viên' USING ERRCODE = 'not_null_violation';
  END IF;

  -- 1. Cùng tệp với một CV đã có.
  SELECT cv.ung_vien_id, cv.cv_id INTO v_uv, v_cv
    FROM ho_so.ho_so_cv cv
   WHERE cv.ma_bam_tep = d.ma_bam_tep AND cv.ngay_xoa IS NULL
   ORDER BY cv.ngay_tai_len
   LIMIT 1;
  IF v_uv IS NOT NULL THEN
    v_ghi_chu := 'Trùng tệp với một CV đã có trong hệ thống';
  END IF;

  -- 2. Cùng email.
  IF v_uv IS NULL THEN
    SELECT nd.nguoi_dung_id, nd.nguon_tai_khoan, uv.ung_vien_id INTO v_nd, v_nguon_tk, v_uv
      FROM core.nguoi_dung nd
      LEFT JOIN core.ung_vien uv ON uv.nguoi_dung_id = nd.nguoi_dung_id
     WHERE nd.email OPERATOR(ext.=) v_email AND nd.ngay_xoa IS NULL;   -- citext: không phân biệt hoa thường
    IF v_nd IS NOT NULL AND v_uv IS NULL THEN
      v_ly_do := 'Email trùng một tài khoản nội bộ';
    ELSIF v_nd IS NOT NULL AND v_nguon_tk <> 'chuyen_vien_nhap' THEN
      v_ly_do := 'Email trùng một tài khoản ứng viên tự đăng ký — chưa gộp tự động vì email lúc đăng ký chưa '
              || 'được xác minh; mời ứng viên nộp qua link của tin';
    ELSIF v_uv IS NOT NULL THEN
      v_ghi_chu := 'Gộp với hồ sơ đã nhập trước đó (cùng email)';
    END IF;
    IF v_ly_do IS NOT NULL THEN
      UPDATE tuyen_dung.dong_lo_nhap
         SET trang_thai = 'bo_qua', loi = v_ly_do, nguoi_xac_nhan_id = v_nguoi, ngay_xac_nhan = now()
       WHERE dong_id = p_dong_id;
      RETURN jsonb_build_object('trang_thai', 'bo_qua', 'ghi_chu', v_ly_do);
    END IF;
  END IF;

  -- 3. Cùng số điện thoại — chỉ trong các hồ sơ nhập hộ, cùng lý do như email.
  IF v_uv IS NULL AND v_sdt IS NOT NULL THEN
    SELECT uv.ung_vien_id INTO v_uv
      FROM core.nguoi_dung nd
      JOIN core.ung_vien uv ON uv.nguoi_dung_id = nd.nguoi_dung_id
     WHERE nd.nguon_tai_khoan = 'chuyen_vien_nhap' AND nd.ngay_xoa IS NULL
       AND core.so_dien_thoai_chuan(nd.so_dien_thoai) = core.so_dien_thoai_chuan(v_sdt)
     ORDER BY nd.ngay_tao
     LIMIT 1;
    IF v_uv IS NOT NULL THEN
      v_ghi_chu := 'Gộp với hồ sơ đã nhập trước đó (cùng số điện thoại)';
    END IF;
  END IF;

  -- Đã có đơn chưa khép ở tin này (như chỉ mục don_dang_xu_ly_uq, DON_DA_KHEP trong db/models/kieu.py).
  IF v_uv IS NOT NULL THEN
    SELECT dn.don_id INTO v_don
      FROM tuyen_dung.don_ung_tuyen dn
     WHERE dn.vi_tri_id = d.vi_tri_id AND dn.ung_vien_id = v_uv
       AND dn.trang_thai NOT IN ('khong_trung_tuyen', 'ung_vien_tu_choi', 'rut_ho_so', 'khong_phan_hoi');
    IF v_don IS NOT NULL THEN
      UPDATE tuyen_dung.dong_lo_nhap
         SET trang_thai = 'da_co_don', ung_vien_id = v_uv, don_id = v_don, loi = NULL,
             nguoi_xac_nhan_id = v_nguoi, ngay_xac_nhan = now()
       WHERE dong_id = p_dong_id;
      RETURN jsonb_build_object('trang_thai', 'da_co_don', 'ung_vien_id', v_uv, 'don_id', v_don,
                                'ghi_chu', 'Ứng viên đã có đơn đang xử lý ở tin này');
    END IF;
  END IF;

  -- 4. Hồ sơ mới: chưa có mật khẩu, chưa đăng nhập được, chưa đồng ý xử lý dữ liệu trên hệ thống — căn cứ
  -- thu thập là lô nhập (ứng viên đã tự gửi CV cho công ty qua kênh của lô). Kích hoạt qua email: giai đoạn 2.
  IF v_uv IS NULL THEN
    INSERT INTO core.nguoi_dung (ho_ten, email, so_dien_thoai, mat_khau_hash, trang_thai, nguon_tai_khoan,
                                 nguoi_tao_id)
    VALUES (btrim(v_ho_ten), v_email, v_sdt, NULL, 'cho_kich_hoat', 'chuyen_vien_nhap', v_nguoi)
    RETURNING nguoi_dung_id INTO v_nd;
    INSERT INTO core.ung_vien (nguoi_dung_id) VALUES (v_nd) RETURNING ung_vien_id INTO v_uv;
    INSERT INTO core.nguoi_dung_vai_tro (nguoi_dung_id, vai_tro_id, nguoi_gan_id, ghi_chu)
    SELECT v_nd, vt.vai_tro_id, v_nguoi, 'Chuyên viên nhập CV hộ'
      FROM core.vai_tro vt WHERE vt.ma_vai_tro = 'ung_vien';
    v_ghi_chu := 'Hồ sơ mới';
  END IF;

  IF v_cv IS NULL THEN
    INSERT INTO ho_so.ho_so_cv (ung_vien_id, ten_tep, khoa_luu_tru, dinh_dang, kich_thuoc_byte, ma_bam_tep,
                                phien_ban)
    VALUES (v_uv, d.ten_tep, d.khoa_luu_tru, d.dinh_dang, d.kich_thuoc_byte, d.ma_bam_tep,
            coalesce((SELECT max(c.phien_ban) FROM ho_so.ho_so_cv c
                       WHERE c.ung_vien_id = v_uv AND c.ngay_xoa IS NULL), 0) + 1)
    RETURNING cv_id INTO v_cv;
  END IF;

  INSERT INTO tuyen_dung.don_ung_tuyen (vi_tri_id, ung_vien_id, cv_id, nguon_ung_tuyen, nguoi_nhap_id)
  VALUES (d.vi_tri_id, v_uv, v_cv, d.nguon_ung_tuyen, v_nguoi)
  RETURNING don_id INTO v_don;
  UPDATE tuyen_dung.dong_lo_nhap
     SET trang_thai = 'da_nhap', ung_vien_id = v_uv, cv_id = v_cv, don_id = v_don, loi = NULL,
         nguoi_xac_nhan_id = v_nguoi, ngay_xac_nhan = now()
   WHERE dong_id = p_dong_id;
  RETURN jsonb_build_object('trang_thai', 'da_nhap', 'ung_vien_id', v_uv, 'cv_id', v_cv, 'don_id', v_don,
                            'ghi_chu', v_ghi_chu);
END $$;
"""

MUC_12 = r"""
-- Ứng viên tự nộp đơn (kể cả xác nhận ứng tuyển nhanh) → thư "đã nhận hồ sơ". Đơn chuyên viên nhập hộ thì không:
-- người đó nhận thư kích hoạt từ ho_so.nhap_cv_ho.
CREATE OR REPLACE FUNCTION tuyen_dung.thu_da_nhan_ho_so()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = tuyen_dung, core, pg_catalog
AS $$
BEGIN
  IF NEW.nguoi_nhap_id IS NULL THEN
    PERFORM core.xep_thu(uv.nguoi_dung_id, 'da_nhan_ho_so',
                         jsonb_build_object('don_id', NEW.don_id, 'tieu_de', vt.tieu_de, 'ma_vi_tri', vt.ma_vi_tri))
       FROM core.ung_vien uv, tuyen_dung.vi_tri_tuyen_dung vt
      WHERE uv.ung_vien_id = NEW.ung_vien_id AND vt.vi_tri_id = NEW.vi_tri_id;
  END IF;
  RETURN NULL;
END $$;

CREATE TRIGGER trg_thu_da_nhan_ho_so
  AFTER INSERT ON tuyen_dung.don_ung_tuyen
  FOR EACH ROW EXECUTE FUNCTION tuyen_dung.thu_da_nhan_ho_so();

-- Xếp thư báo kết quả cho một đơn đã khép (dis_tuyen_dung, dis_truong_bo_phan): người bấm chọn gửi, đơn trong phạm
-- vi, mỗi loại thư một lần cho mỗi đơn. Trả false nếu đã xếp trước đó.
CREATE OR REPLACE FUNCTION tuyen_dung.xep_thu_ket_qua(p_don_id uuid)
RETURNS boolean
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = tuyen_dung, core, pg_catalog
AS $$
DECLARE
  d record;
  v_loai core.e_loai_thu;
BEGIN
  IF core.nguoi_dung_hien_tai() IS NULL OR current_setting('role') NOT IN ('dis_tuyen_dung', 'dis_truong_bo_phan')
     OR NOT core.don_trong_pham_vi(p_don_id) THEN
    RAISE EXCEPTION 'Đơn không tồn tại hoặc ngoài phạm vi của bạn' USING ERRCODE = 'insufficient_privilege';
  END IF;
  SELECT dn.trang_thai, uv.nguoi_dung_id, vt.tieu_de, vt.ma_vi_tri INTO d
    FROM tuyen_dung.don_ung_tuyen dn
    JOIN core.ung_vien uv ON uv.ung_vien_id = dn.ung_vien_id
    JOIN tuyen_dung.vi_tri_tuyen_dung vt ON vt.vi_tri_id = dn.vi_tri_id
   WHERE dn.don_id = p_don_id;
  v_loai := CASE d.trang_thai WHEN 'khong_trung_tuyen' THEN 'ket_qua_chua_phu_hop'::core.e_loai_thu
                              WHEN 'trung_tuyen' THEN 'ket_qua_trung_tuyen'::core.e_loai_thu END;
  IF v_loai IS NULL THEN
    RAISE EXCEPTION 'Chỉ gửi thư kết quả cho đơn đã ở "không trúng tuyển" hoặc "trúng tuyển"'
      USING ERRCODE = 'check_violation';
  END IF;
  IF EXISTS (SELECT 1 FROM core.thu_cho_gui t
              WHERE t.loai_thu = v_loai AND t.du_lieu ->> 'don_id' = p_don_id::text) THEN
    RETURN false;
  END IF;
  RETURN core.xep_thu(d.nguoi_dung_id, v_loai, jsonb_build_object('don_id', p_don_id, 'tieu_de', d.tieu_de,
                                                                  'ma_vi_tri', d.ma_vi_tri)) IS NOT NULL;
END $$;

-- Ứng tuyển nhanh từ trang tin công khai (dis_app, chưa đăng nhập): họ tên, email, CV, đồng ý xử lý dữ liệu.
-- Email đã có tài khoản thì không tạo gì, chỉ gửi thư nhắc đăng nhập tới email đó — kết quả trả về cho người gửi
-- biểu mẫu như nhau ở cả hai nhánh (ứng dụng luôn báo "kiểm tra hộp thư"), nên không dò được email nào đã đăng ký.
-- Email mới: tài khoản chờ kích hoạt + CV; ĐƠN chỉ tạo khi người nhận bấm đường dẫn (core.dat_mat_khau_bang_ma).
-- Kênh và định dạng nhận dạng text, ép kiểu bên trong: dis_app không có USAGE trên schema tuyen_dung / ho_so nên
-- không tự viết được kiểu ENUM của hai schema đó (phép thử 13 giữ dis_app trắng quyền).
CREATE OR REPLACE FUNCTION core.ung_tuyen_nhanh(p_ma_vi_tri text, p_ho_ten text, p_email text, p_so_dien_thoai text,
                                                p_nguon text, p_ten_tep text, p_khoa_luu_tru text, p_dinh_dang text,
                                                p_kich_thuoc integer, p_ma_bam bytea, p_dong_y_xu_ly_dlcn boolean)
RETURNS text
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = core, ho_so, tuyen_dung, pg_catalog
AS $$
DECLARE
  vt record;
  v_email core.d_email := p_email;
  v_sdt core.d_dien_thoai := nullif(btrim(p_so_dien_thoai), '');
  v_nd uuid;
  v_uv uuid;
  v_cv uuid;
BEGIN
  IF p_dong_y_xu_ly_dlcn IS NOT TRUE THEN
    RAISE EXCEPTION 'Phải đồng ý cho xử lý dữ liệu cá nhân mới nộp được' USING ERRCODE = 'check_violation';
  END IF;
  SELECT x.vi_tri_id, x.tieu_de, x.ma_vi_tri INTO vt
    FROM tuyen_dung.vi_tri_tuyen_dung x
   WHERE x.ma_vi_tri = p_ma_vi_tri AND x.trang_thai = 'dang_dang'
     AND (x.han_nop_ho_so IS NULL OR x.han_nop_ho_so >= CURRENT_DATE);
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Tin này hiện không nhận hồ sơ';
  END IF;
  SELECT nd.nguoi_dung_id INTO v_nd
    FROM core.nguoi_dung nd WHERE nd.email OPERATOR(ext.=) v_email AND nd.ngay_xoa IS NULL;
  IF v_nd IS NOT NULL THEN
    IF NOT EXISTS (SELECT 1 FROM core.thu_cho_gui t
                    WHERE t.nguoi_dung_id = v_nd AND t.loai_thu = 'email_da_co_tai_khoan'
                      AND t.ngay_tao > now() - interval '10 minutes') THEN
      PERFORM core.xep_thu(v_nd, 'email_da_co_tai_khoan',
                           jsonb_build_object('tieu_de', vt.tieu_de, 'ma_vi_tri', vt.ma_vi_tri));
    END IF;
    RETURN 'da_co_tai_khoan';
  END IF;
  INSERT INTO core.nguoi_dung (ho_ten, email, so_dien_thoai, mat_khau_hash, trang_thai, nguon_tai_khoan,
                               dong_y_xu_ly_dlcn, ngay_dong_y_dlcn)
  VALUES (btrim(p_ho_ten), v_email, v_sdt, NULL, 'cho_kich_hoat', 'tu_dang_ky', true, now())
  RETURNING nguoi_dung_id INTO v_nd;
  INSERT INTO core.ung_vien (nguoi_dung_id) VALUES (v_nd) RETURNING ung_vien_id INTO v_uv;
  INSERT INTO core.nguoi_dung_vai_tro (nguoi_dung_id, vai_tro_id, ghi_chu)
  SELECT v_nd, x.vai_tro_id, 'Ứng tuyển nhanh' FROM core.vai_tro x WHERE x.ma_vai_tro = 'ung_vien';
  INSERT INTO ho_so.ho_so_cv (ung_vien_id, ten_tep, khoa_luu_tru, dinh_dang, kich_thuoc_byte, ma_bam_tep, phien_ban)
  VALUES (v_uv, p_ten_tep, p_khoa_luu_tru, p_dinh_dang::ho_so.e_dinh_dang_cv, p_kich_thuoc, p_ma_bam, 1)
  RETURNING cv_id INTO v_cv;
  PERFORM core.xep_thu(v_nd, 'ung_tuyen_nhanh',
                       jsonb_build_object('vi_tri_id', vt.vi_tri_id, 'cv_id', v_cv,
                                          'nguon', p_nguon::tuyen_dung.e_nguon_ung_tuyen,
                                          'tieu_de', vt.tieu_de, 'ma_vi_tri', vt.ma_vi_tri));
  RETURN 'da_tao';
END $$;

COMMENT ON FUNCTION core.ung_tuyen_nhanh(text, text, text, text, text, text, text, text, integer, bytea, boolean) IS
  'Ứng tuyển nhanh không cần tài khoản: tài khoản chờ kích hoạt + CV; đơn tạo khi bấm đường dẫn trong thư';
"""

RLS = r"""
CREATE POLICY thu_gui_thu ON core.thu_cho_gui
  FOR ALL TO dis_gui_thu USING (true) WITH CHECK (true);
CREATE POLICY thu_quan_tri ON core.thu_cho_gui
  FOR SELECT TO dis_quan_tri USING (true);
"""

HAM_MOI = ("core.xep_thu(uuid, core.e_loai_thu, jsonb), core.yeu_cau_dat_lai_mat_khau(text), core.ghi_ma_cho_thu(uuid, bytea), core.xem_ma_xac_thuc(bytea), core.dat_mat_khau_bang_ma(bytea, text, text, boolean), core.xac_minh_email_bang_ma(bytea), core.gui_lai_xac_minh(), tuyen_dung.thu_da_nhan_ho_so(), tuyen_dung.xep_thu_ket_qua(uuid), core.ung_tuyen_nhanh(text, text, text, text, text, text, text, text, integer, bytea, boolean)")


def upgrade() -> None:
    op.execute("RESET ROLE")
    op.execute("""
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'dis_gui_thu') THEN
    CREATE ROLE dis_gui_thu NOLOGIN;
  END IF;
  IF current_setting('server_version_num')::int >= 160000 THEN
    GRANT dis_gui_thu TO dis_app WITH INHERIT FALSE, SET TRUE;
  ELSE
    GRANT dis_gui_thu TO dis_app;
  END IF;
END $$""")
    op.execute("SET ROLE dis_owner")
    op.execute(KIEU)
    op.execute("ALTER TABLE core.nguoi_dung ADD COLUMN ngay_xac_minh_email TIMESTAMP WITH TIME ZONE")
    op.execute(COT_XAC_MINH)
    op.execute(BANG)
    op.execute("""CREATE TRIGGER trg_thu_cho_gui_ngay_cap_nhat BEFORE UPDATE ON core.thu_cho_gui
                    FOR EACH ROW EXECUTE FUNCTION core.dat_ngay_cap_nhat()""")
    op.execute(HAM_THU)
    op.execute(DANG_KY_MOI)
    op.execute(NHAP_MOI)
    op.execute(MUC_12)
    op.execute(f"REVOKE ALL ON FUNCTION {HAM_MOI} FROM PUBLIC")

    # GRANT như 12_phan_quyen.sql (dis_app, mục 1 – 3, 7d).
    op.execute("GRANT EXECUTE ON FUNCTION core.yeu_cau_dat_lai_mat_khau(text), core.xem_ma_xac_thuc(bytea), "
               "core.dat_mat_khau_bang_ma(bytea, text, text, boolean), core.xac_minh_email_bang_ma(bytea), "
               "core.ung_tuyen_nhanh(text, text, text, text, text, text, text, text, integer, bytea, boolean) TO dis_app")
    op.execute("GRANT SELECT (ngay_xac_minh_email) ON core.nguoi_dung "
               "TO dis_ung_vien, dis_tuyen_dung, dis_truong_bo_phan")
    op.execute("GRANT EXECUTE ON FUNCTION core.gui_lai_xac_minh() TO dis_ung_vien")
    op.execute("GRANT USAGE ON SCHEMA core TO dis_gui_thu")
    op.execute("GRANT SELECT (thu_id, email_nhan, loai_thu, du_lieu, trang_thai, so_lan_thu, gui_sau, ngay_tao, "
               "ngay_cap_nhat) ON core.thu_cho_gui TO dis_gui_thu")
    op.execute("GRANT UPDATE (trang_thai, so_lan_thu, gui_sau, loi_gan_nhat, ngay_gui) ON core.thu_cho_gui TO dis_gui_thu")
    op.execute("GRANT EXECUTE ON FUNCTION core.ghi_ma_cho_thu(uuid, bytea) TO dis_gui_thu")
    op.execute("GRANT EXECUTE ON FUNCTION tuyen_dung.xep_thu_ket_qua(uuid) TO dis_tuyen_dung, dis_truong_bo_phan")
    op.execute("GRANT SELECT ON core.thu_cho_gui TO dis_quan_tri")

    # Như lệnh thu quyền đồng loạt ở 12_phan_quyen.sql: ACL tường minh, PUBLIC không có gì.
    op.execute("REVOKE ALL ON core.thu_cho_gui, core.ma_xac_thuc FROM PUBLIC")
    op.execute("ALTER TABLE core.thu_cho_gui ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE core.ma_xac_thuc ENABLE ROW LEVEL SECURITY")
    op.execute(RLS)


def downgrade() -> None:
    op.execute("SET ROLE dis_owner")
    op.execute("DROP TRIGGER trg_thu_da_nhan_ho_so ON tuyen_dung.don_ung_tuyen")
    op.execute("DROP FUNCTION tuyen_dung.thu_da_nhan_ho_so(), tuyen_dung.xep_thu_ket_qua(uuid), "
               "core.ung_tuyen_nhanh(text, text, text, text, text, text, text, text, integer, bytea, boolean), core.yeu_cau_dat_lai_mat_khau(text), "
               "core.ghi_ma_cho_thu(uuid, bytea), core.xem_ma_xac_thuc(bytea), "
               "core.dat_mat_khau_bang_ma(bytea, text, text, boolean), core.xac_minh_email_bang_ma(bytea), "
               "core.gui_lai_xac_minh()")
    op.execute(DANG_KY_CU)
    op.execute(NHAP_CU)
    op.execute("DROP FUNCTION core.xep_thu(uuid, core.e_loai_thu, jsonb)")
    op.execute("DROP TABLE core.ma_xac_thuc")
    op.execute("DROP TABLE core.thu_cho_gui")
    op.execute("ALTER TABLE core.nguoi_dung DROP COLUMN ngay_xac_minh_email")
    op.execute("DROP TYPE core.e_muc_dich_ma")
    op.execute("DROP TYPE core.e_trang_thai_thu")
    op.execute("DROP TYPE core.e_loai_thu")
    op.execute("REVOKE USAGE ON SCHEMA core FROM dis_gui_thu")
