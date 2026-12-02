"""Nhập CV hàng loạt: lô nhập, tài khoản nhập hộ chưa có mật khẩu, đơn ghi người nhập

Revision ID: 0010
Revises: 0009
Ngày tạo: 2026-10-16

Kế hoạch cải tiến đợt 2, giai đoạn 1b (``docs/ke-hoach-cai-tien-dot-2.md``): chuyên viên nhập CV tải về từ TopCV,
VietnamWorks, đính kèm email… vào một tin.

1. ``core.nguoi_dung``: ``mat_khau_hash`` cho NULL; cột ``nguon_tai_khoan`` (ENUM ``core.e_nguon_tai_khoan``; tài khoản
   cũ không phải ứng viên → ``quan_tri_tao``); ràng buộc ``nguoi_dung_mat_khau_ck``.
2. ``don_ung_tuyen.nguoi_nhap_id``; cột ``nhap_ho`` ở cuối ``v_bang_xep_hang``. Ứng viên chỉ INSERT đơn theo cột.
3. Bảng ``tuyen_dung.lo_nhap_cv``, ``tuyen_dung.dong_lo_nhap`` (ENUM ``e_trang_thai_dong_nhap``), GRANT, RLS.
4. Hàm ``ho_so.nhap_cv_ho`` (SECURITY DEFINER: gộp hồ sơ trùng, tạo tài khoản chờ kích hoạt + CV + đơn),
   ``core.so_dien_thoai_chuan``, ``core.lo_nhap_trong_pham_vi``. Phép thử phân quyền 26.
5. Sửa ``core.tai_khoan_dang_nhap``: so email bằng toán tử của citext (không phân biệt hoa thường) — trước đây "="
   trơn so như text vì schema ``ext`` không nằm trong search_path của hàm.
6. Hai chỗ database đang chạy lệch bản dựng mới từ trước, phát hiện khi so định nghĩa: 8 hàm hỗ trợ RLS còn cho
   PUBLIC gọi (thu lại — 13_rls.sql nay thu cả ở bản dựng mới); ``v_ket_qua_cua_toi`` thiếu SELECT cho quản trị viên
   (0004 quên cấp).

SQL dưới đây chép nguyên văn từ ``db/sql`` / ``db/ddl`` lúc viết migration, để bảng, ràng buộc, chỉ mục mang đúng
tên như bản dựng mới.
"""
from __future__ import annotations

from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None

BANG_LO = r"""
CREATE TABLE tuyen_dung.lo_nhap_cv (
	lo_id UUID DEFAULT core.id_moi() NOT NULL, 
	vi_tri_id UUID NOT NULL, 
	nguon_ung_tuyen tuyen_dung.e_nguon_ung_tuyen NOT NULL, 
	nguoi_nhap_id UUID NOT NULL, 
	so_tep SMALLINT NOT NULL, 
	ghi_chu TEXT, 
	ngay_tao TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (lo_id), 
	CHECK (so_tep BETWEEN 1 AND 50), 
	FOREIGN KEY(vi_tri_id) REFERENCES tuyen_dung.vi_tri_tuyen_dung (vi_tri_id), 
	FOREIGN KEY(nguoi_nhap_id) REFERENCES core.nguoi_dung (nguoi_dung_id)
);

CREATE INDEX lo_nhap_vi_tri_idx ON tuyen_dung.lo_nhap_cv (vi_tri_id, ngay_tao DESC);
"""

BANG_DONG = r"""
CREATE TABLE tuyen_dung.dong_lo_nhap (
	dong_id UUID DEFAULT core.id_moi() NOT NULL, 
	lo_id UUID NOT NULL, 
	thu_tu SMALLINT NOT NULL, 
	ten_tep TEXT NOT NULL, 
	khoa_luu_tru TEXT NOT NULL, 
	dinh_dang ho_so.e_dinh_dang_cv NOT NULL, 
	kich_thuoc_byte INTEGER NOT NULL, 
	ma_bam_tep BYTEA NOT NULL, 
	trang_thai tuyen_dung.e_trang_thai_dong_nhap DEFAULT 'cho_doc' NOT NULL, 
	so_lan_thu SMALLINT DEFAULT 0 NOT NULL, 
	ho_ten_doc_duoc TEXT, 
	email_doc_duoc core.d_email, 
	sdt_doc_duoc core.d_dien_thoai, 
	loi TEXT, 
	ung_vien_id UUID, 
	cv_id UUID, 
	don_id UUID, 
	nguoi_xac_nhan_id UUID, 
	ngay_xac_nhan TIMESTAMP WITH TIME ZONE, 
	ngay_tao TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	ngay_cap_nhat TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (dong_id), 
	UNIQUE (lo_id, thu_tu), 
	CHECK (kich_thuoc_byte > 0 AND kich_thuoc_byte <= 5 * 1024 * 1024), 
	CHECK (octet_length(ma_bam_tep) = 32), 
	CHECK (so_lan_thu BETWEEN 0 AND 3), 
	CONSTRAINT dong_lo_nhap_da_nhap_ck CHECK (trang_thai <> 'da_nhap' OR (ung_vien_id IS NOT NULL AND cv_id IS NOT NULL AND don_id IS NOT NULL)), 
	CONSTRAINT dong_lo_nhap_da_co_don_ck CHECK (trang_thai <> 'da_co_don' OR (ung_vien_id IS NOT NULL AND don_id IS NOT NULL)), 
	CONSTRAINT dong_lo_nhap_co_ly_do_ck CHECK (trang_thai NOT IN ('loi_doc', 'bo_qua') OR loi IS NOT NULL), 
	FOREIGN KEY(lo_id) REFERENCES tuyen_dung.lo_nhap_cv (lo_id) ON DELETE CASCADE, 
	UNIQUE (khoa_luu_tru), 
	FOREIGN KEY(ung_vien_id) REFERENCES core.ung_vien (ung_vien_id), 
	FOREIGN KEY(cv_id) REFERENCES ho_so.ho_so_cv (cv_id), 
	FOREIGN KEY(don_id) REFERENCES tuyen_dung.don_ung_tuyen (don_id), 
	FOREIGN KEY(nguoi_xac_nhan_id) REFERENCES core.nguoi_dung (nguoi_dung_id)
);

CREATE INDEX dong_lo_nhap_hang_doi_idx ON tuyen_dung.dong_lo_nhap (ngay_tao) WHERE trang_thai = 'cho_doc';

COMMENT ON COLUMN tuyen_dung.dong_lo_nhap.loi IS 'Lý do đọc lỗi / bỏ qua';
"""

HAM_NHAP = r"""
CREATE OR REPLACE FUNCTION core.so_dien_thoai_chuan(p_sdt text)
RETURNS text
LANGUAGE sql IMMUTABLE
SET search_path = pg_catalog
AS $$
  -- Chỉ giữ chữ số; "+84 912…" và "0912…" là một số.
  SELECT CASE WHEN s ~ '^84[0-9]{9}$' THEN '0' || substr(s, 3) ELSE s END
    FROM (SELECT regexp_replace(p_sdt, '[^0-9]', '', 'g') AS s) x
$$;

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

COMMENT ON FUNCTION ho_so.nhap_cv_ho(uuid, text, text, text) IS
  'Chuyên viên xác nhận một dòng của lô nhập CV: gộp hồ sơ trùng, tạo tài khoản chờ kích hoạt + CV + đơn';
"""

HAM_LO = r"""
CREATE OR REPLACE FUNCTION core.lo_nhap_trong_pham_vi(p_lo_id uuid)
RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = core, tuyen_dung, pg_catalog
AS $$
  SELECT EXISTS (SELECT 1
                   FROM tuyen_dung.lo_nhap_cv lo
                   JOIN tuyen_dung.vi_tri_tuyen_dung vt ON vt.vi_tri_id = lo.vi_tri_id
                  WHERE lo.lo_id = p_lo_id
                    AND (s.pv IS NULL OR vt.phong_ban_id = ANY (s.pv)))
    FROM (SELECT core.pham_vi_mang() AS pv) s
$$;
"""

RLS = r"""
-- Đọc thẳng vi_tri_id của dòng, không qua lo_nhap_trong_pham_vi(lo_id): INSERT … RETURNING kiểm dòng MỚI theo
-- chính sách SELECT, mà hàm STABLE tra lại bảng thì chưa thấy dòng đang thêm.
CREATE POLICY lo_noi_bo_xem ON tuyen_dung.lo_nhap_cv
  FOR SELECT TO dis_tuyen_dung, dis_truong_bo_phan
  USING (EXISTS (SELECT 1 FROM tuyen_dung.vi_tri_tuyen_dung vt
                  WHERE vt.vi_tri_id = lo_nhap_cv.vi_tri_id AND core.trong_pham_vi(vt.phong_ban_id)));
CREATE POLICY lo_chuyen_vien_tao ON tuyen_dung.lo_nhap_cv
  FOR INSERT TO dis_tuyen_dung
  WITH CHECK (nguoi_nhap_id = core.nguoi_dung_hien_tai()
              AND EXISTS (SELECT 1 FROM tuyen_dung.vi_tri_tuyen_dung vt
                           WHERE vt.vi_tri_id = lo_nhap_cv.vi_tri_id
                             AND vt.trang_thai IN ('dang_dang', 'tam_dung')
                             AND core.trong_pham_vi(vt.phong_ban_id)));
CREATE POLICY lo_quan_tri ON tuyen_dung.lo_nhap_cv
  FOR SELECT TO dis_quan_tri USING (true);

CREATE POLICY dong_noi_bo_xem ON tuyen_dung.dong_lo_nhap
  FOR SELECT TO dis_tuyen_dung, dis_truong_bo_phan
  USING (core.lo_nhap_trong_pham_vi(lo_id));
-- Chỉ người tạo lô thêm được dòng (cột trạng thái / kết quả không có quyền INSERT: luôn bắt đầu cho_doc).
CREATE POLICY dong_chuyen_vien_tao ON tuyen_dung.dong_lo_nhap
  FOR INSERT TO dis_tuyen_dung
  WITH CHECK (EXISTS (SELECT 1 FROM tuyen_dung.lo_nhap_cv lo
                       WHERE lo.lo_id = dong_lo_nhap.lo_id
                         AND lo.nguoi_nhap_id = core.nguoi_dung_hien_tai()));
-- Chuyên viên chỉ được bỏ qua dòng đã đọc xong; nhập thành hồ sơ thì đi qua ho_so.nhap_cv_ho.
CREATE POLICY dong_chuyen_vien_bo_qua ON tuyen_dung.dong_lo_nhap
  FOR UPDATE TO dis_tuyen_dung
  USING (core.lo_nhap_trong_pham_vi(lo_id) AND trang_thai IN ('da_doc', 'loi_doc'))
  WITH CHECK (trang_thai = 'bo_qua'
              AND (nguoi_xac_nhan_id IS NULL OR nguoi_xac_nhan_id = core.nguoi_dung_hien_tai()));
-- Worker AI chỉ sửa được dòng đang chờ / đang đọc; dòng đã đọc xong là của chuyên viên. Chính sách SELECT phải
-- gồm cả da_doc / loi_doc: UPDATE có WHERE thì PostgreSQL kiểm cả dòng MỚI theo chính sách SELECT. Worker vẫn chỉ
-- đọc được cột kỹ thuật (quyền theo cột), và không thấy dòng đã nhập / bỏ qua.
CREATE POLICY dong_ai_doc ON tuyen_dung.dong_lo_nhap
  FOR SELECT TO dis_dich_vu_ai
  USING (trang_thai IN ('cho_doc', 'dang_doc', 'da_doc', 'loi_doc'));
CREATE POLICY dong_ai_ghi ON tuyen_dung.dong_lo_nhap
  FOR UPDATE TO dis_dich_vu_ai
  USING (trang_thai IN ('cho_doc', 'dang_doc'))
  WITH CHECK (trang_thai IN ('cho_doc', 'dang_doc', 'da_doc', 'loi_doc'));
CREATE POLICY dong_quan_tri ON tuyen_dung.dong_lo_nhap
  FOR SELECT TO dis_quan_tri USING (true);
"""

TAI_KHOAN_MOI = r"""
CREATE OR REPLACE FUNCTION core.tai_khoan_dang_nhap(p_email text)
RETURNS TABLE (nguoi_dung_id uuid, mat_khau_hash text, thuat_toan_bam text,
               trang_thai core.e_trang_thai_tai_khoan, khoa_den timestamptz,
               vai_tro text[])
LANGUAGE plpgsql STABLE SECURITY DEFINER
SET search_path = core, pg_catalog
AS $$
#variable_conflict use_column
BEGIN
  RETURN QUERY
  SELECT nd.nguoi_dung_id, nd.mat_khau_hash, nd.thuat_toan_bam, nd.trang_thai, nd.khoa_den,
         -- role_database của các vai trò đang hiệu lực (Bảng 7): ứng dụng chỉ SET ROLE
         -- được sang những role có trong danh sách này.
         coalesce((SELECT array_agg(DISTINCT vt.role_database::text)
                     FROM core.nguoi_dung_vai_tro ndvt
                     JOIN core.vai_tro vt ON vt.vai_tro_id = ndvt.vai_tro_id
                    WHERE ndvt.nguoi_dung_id = nd.nguoi_dung_id
                      AND ndvt.hieu_luc_tu <= now()
                      AND (ndvt.hieu_luc_den IS NULL OR ndvt.hieu_luc_den > now())),
                  '{}'::text[])
    FROM core.nguoi_dung nd
   -- citext nằm ở schema ext, không có trong search_path: viết "=" trơn thì so như text, phân biệt hoa
   -- thường — "Ha.Pham@…" đăng ký xong gõ "ha.pham@…" không đăng nhập được (sửa ở 0010).
   WHERE nd.email OPERATOR(ext.=) p_email::core.d_email
     AND nd.ngay_xoa IS NULL;
EXCEPTION WHEN check_violation THEN
  RETURN;   -- chuỗi không phải email hợp lệ: coi như không có tài khoản
END $$;
"""

TAI_KHOAN_CU = r"""
CREATE OR REPLACE FUNCTION core.tai_khoan_dang_nhap(p_email text)
RETURNS TABLE (nguoi_dung_id uuid, mat_khau_hash text, thuat_toan_bam text,
               trang_thai core.e_trang_thai_tai_khoan, khoa_den timestamptz,
               vai_tro text[])
LANGUAGE plpgsql STABLE SECURITY DEFINER
SET search_path = core, pg_catalog
AS $$
#variable_conflict use_column
BEGIN
  RETURN QUERY
  SELECT nd.nguoi_dung_id, nd.mat_khau_hash, nd.thuat_toan_bam, nd.trang_thai, nd.khoa_den,
         -- role_database của các vai trò đang hiệu lực (Bảng 7): ứng dụng chỉ SET ROLE
         -- được sang những role có trong danh sách này.
         coalesce((SELECT array_agg(DISTINCT vt.role_database::text)
                     FROM core.nguoi_dung_vai_tro ndvt
                     JOIN core.vai_tro vt ON vt.vai_tro_id = ndvt.vai_tro_id
                    WHERE ndvt.nguoi_dung_id = nd.nguoi_dung_id
                      AND ndvt.hieu_luc_tu <= now()
                      AND (ndvt.hieu_luc_den IS NULL OR ndvt.hieu_luc_den > now())),
                  '{}'::text[])
    FROM core.nguoi_dung nd
   WHERE nd.email = p_email::core.d_email
     AND nd.ngay_xoa IS NULL;
EXCEPTION WHEN check_violation THEN
  RETURN;   -- chuỗi không phải email hợp lệ: coi như không có tài khoản
END $$;
"""

V_BANG_XEP_HANG_MOI = r"""
CREATE OR REPLACE VIEW tuyen_dung.v_bang_xep_hang
WITH (security_invoker = true) AS
SELECT d.don_id,
       d.vi_tri_id,
       vt.tieu_de            AS vi_tri,
       d.ung_vien_id,
       nd.ho_ten             AS ung_vien,
       nd.email,
       d.trang_thai          AS trang_thai_don,
       kq.thu_hang,
       kq.diem_tong,
       kq.diem_ky_nang,
       kq.diem_kinh_nghiem,
       kq.diem_hoc_van,
       kq.diem_ngoai_ngu,
       kq.dat_tieu_chi_bat_buoc,
       kq.ly_do_khong_dat,
       tx.can_kiem_tra_tay,
       -- Nhãn hiển thị theo ngưỡng ở mục 6.4 — chỉ để tô màu, KHÔNG dùng để loại hồ sơ.
       CASE WHEN kq.diem_tong >= 80 THEN 'rat_phu_hop'
            WHEN kq.diem_tong >= 60 THEN 'phu_hop'
            ELSE 'can_xem_xet_them' END AS nhan_hien_thi,
       (SELECT count(*) FROM tuyen_dung.chi_tiet_diem_ky_nang ct
         WHERE ct.cham_diem_id = kq.cham_diem_id AND ct.cach_khop <> 'khong_khop') AS so_ky_nang_khop,
       (SELECT count(*) FROM tuyen_dung.chi_tiet_diem_ky_nang ct
         WHERE ct.cham_diem_id = kq.cham_diem_id AND ct.cach_khop = 'khong_khop') AS so_ky_nang_thieu,
       kq.giai_thich,
       pbmh.ma_phien_ban     AS phien_ban_mo_hinh,
       -- Cột đối chứng: thứ hạng do mô hình đã huấn luyện đề xuất.
       -- Hiển thị song song để chuyên viên so sánh, KHÔNG thay thế cột chính.
       mh.thu_hang           AS thu_hang_mo_hinh,
       mh.diem_tong          AS diem_mo_hinh,
       kq.ngay_cham,
       d.ngay_nop,
       -- Thêm ở 0009 / 0010, đặt cuối để CREATE OR REPLACE VIEW nâng được mà không phải xoá view.
       d.nguon_ung_tuyen,
       d.nguoi_nhap_id IS NOT NULL AS nhap_ho
  FROM tuyen_dung.don_ung_tuyen d
  JOIN tuyen_dung.vi_tri_tuyen_dung vt ON vt.vi_tri_id = d.vi_tri_id
  JOIN core.ung_vien uv                ON uv.ung_vien_id = d.ung_vien_id
  JOIN core.nguoi_dung nd              ON nd.nguoi_dung_id = uv.nguoi_dung_id
  LEFT JOIN tuyen_dung.ket_qua_cham_diem kq
         ON kq.don_id = d.don_id AND kq.la_ban_moi_nhat
        AND kq.nguon_cham = 'cong_thuc'
  LEFT JOIN tuyen_dung.ket_qua_cham_diem mh
         ON mh.don_id = d.don_id AND mh.la_ban_moi_nhat
        AND mh.nguon_cham = 'mo_hinh'
  LEFT JOIN ho_so.thong_tin_trich_xuat tx
         ON tx.cv_id = d.cv_id AND tx.la_ban_moi_nhat
  LEFT JOIN danh_muc.phien_ban_mo_hinh pbmh
         ON pbmh.phien_ban_id = kq.phien_ban_mo_hinh_id;
"""

V_BANG_XEP_HANG_CU = r"""
CREATE VIEW tuyen_dung.v_bang_xep_hang
WITH (security_invoker = true) AS
SELECT d.don_id,
       d.vi_tri_id,
       vt.tieu_de            AS vi_tri,
       d.ung_vien_id,
       nd.ho_ten             AS ung_vien,
       nd.email,
       d.trang_thai          AS trang_thai_don,
       kq.thu_hang,
       kq.diem_tong,
       kq.diem_ky_nang,
       kq.diem_kinh_nghiem,
       kq.diem_hoc_van,
       kq.diem_ngoai_ngu,
       kq.dat_tieu_chi_bat_buoc,
       kq.ly_do_khong_dat,
       tx.can_kiem_tra_tay,
       -- Nhãn hiển thị theo ngưỡng ở mục 6.4 — chỉ để tô màu, KHÔNG dùng để loại hồ sơ.
       CASE WHEN kq.diem_tong >= 80 THEN 'rat_phu_hop'
            WHEN kq.diem_tong >= 60 THEN 'phu_hop'
            ELSE 'can_xem_xet_them' END AS nhan_hien_thi,
       (SELECT count(*) FROM tuyen_dung.chi_tiet_diem_ky_nang ct
         WHERE ct.cham_diem_id = kq.cham_diem_id AND ct.cach_khop <> 'khong_khop') AS so_ky_nang_khop,
       (SELECT count(*) FROM tuyen_dung.chi_tiet_diem_ky_nang ct
         WHERE ct.cham_diem_id = kq.cham_diem_id AND ct.cach_khop = 'khong_khop') AS so_ky_nang_thieu,
       kq.giai_thich,
       pbmh.ma_phien_ban     AS phien_ban_mo_hinh,
       -- Cột đối chứng: thứ hạng do mô hình đã huấn luyện đề xuất.
       -- Hiển thị song song để chuyên viên so sánh, KHÔNG thay thế cột chính.
       mh.thu_hang           AS thu_hang_mo_hinh,
       mh.diem_tong          AS diem_mo_hinh,
       kq.ngay_cham,
       d.ngay_nop,
       -- Thêm ở 0009, đặt cuối để CREATE OR REPLACE VIEW nâng được mà không phải xoá view.
       d.nguon_ung_tuyen
  FROM tuyen_dung.don_ung_tuyen d
  JOIN tuyen_dung.vi_tri_tuyen_dung vt ON vt.vi_tri_id = d.vi_tri_id
  JOIN core.ung_vien uv                ON uv.ung_vien_id = d.ung_vien_id
  JOIN core.nguoi_dung nd              ON nd.nguoi_dung_id = uv.nguoi_dung_id
  LEFT JOIN tuyen_dung.ket_qua_cham_diem kq
         ON kq.don_id = d.don_id AND kq.la_ban_moi_nhat
        AND kq.nguon_cham = 'cong_thuc'
  LEFT JOIN tuyen_dung.ket_qua_cham_diem mh
         ON mh.don_id = d.don_id AND mh.la_ban_moi_nhat
        AND mh.nguon_cham = 'mo_hinh'
  LEFT JOIN ho_so.thong_tin_trich_xuat tx
         ON tx.cv_id = d.cv_id AND tx.la_ban_moi_nhat
  LEFT JOIN danh_muc.phien_ban_mo_hinh pbmh
         ON pbmh.phien_ban_id = kq.phien_ban_mo_hinh_id;
"""


HAM_RLS_CU = ("core.trong_pham_vi(uuid), core.co_the_xem_ung_vien(uuid), core.co_the_xem_cv(uuid), "
              "core.cv_cua_toi(uuid), core.trich_xuat_cua_toi(uuid), core.trich_xuat_trong_pham_vi(uuid), "
              "core.don_cua_toi(uuid), core.don_trong_pham_vi(uuid)")


def upgrade() -> None:
    op.execute("SET ROLE dis_owner")
    op.execute("CREATE TYPE core.e_nguon_tai_khoan AS ENUM ('tu_dang_ky', 'chuyen_vien_nhap', 'sso', 'quan_tri_tao')")
    op.execute("CREATE TYPE tuyen_dung.e_trang_thai_dong_nhap AS ENUM "
               "('cho_doc', 'dang_doc', 'da_doc', 'loi_doc', 'da_nhap', 'da_co_don', 'bo_qua')")

    # 1. Tài khoản
    op.execute("ALTER TABLE core.nguoi_dung ALTER COLUMN mat_khau_hash DROP NOT NULL")
    op.execute("ALTER TABLE core.nguoi_dung "
               "ADD COLUMN nguon_tai_khoan core.e_nguon_tai_khoan NOT NULL DEFAULT 'tu_dang_ky'")
    op.execute("""UPDATE core.nguoi_dung nd SET nguon_tai_khoan = 'quan_tri_tao'
                   WHERE NOT EXISTS (SELECT 1 FROM core.ung_vien uv WHERE uv.nguoi_dung_id = nd.nguoi_dung_id)""")
    op.execute("""ALTER TABLE core.nguoi_dung ADD CONSTRAINT nguoi_dung_mat_khau_ck
                  CHECK (mat_khau_hash IS NOT NULL OR trang_thai <> 'dang_hoat_dong' OR nguon_tai_khoan = 'sso')""")
    op.execute("COMMENT ON COLUMN core.nguoi_dung.mat_khau_hash IS "
               "'Chuỗi băm mật khẩu, không bao giờ lưu mật khẩu gốc; NULL = chưa đặt (tài khoản nhập hộ, SSO)'")
    op.execute(TAI_KHOAN_MOI)

    # 2. Đơn
    op.execute("ALTER TABLE tuyen_dung.don_ung_tuyen "
               "ADD COLUMN nguoi_nhap_id UUID REFERENCES core.nguoi_dung (nguoi_dung_id)")
    op.execute("COMMENT ON COLUMN tuyen_dung.don_ung_tuyen.nguoi_nhap_id IS "
               "'Chuyên viên nhập hộ (lô nhập CV); NULL = ứng viên tự nộp'")
    op.execute(V_BANG_XEP_HANG_MOI)
    op.execute("REVOKE INSERT ON tuyen_dung.don_ung_tuyen FROM dis_ung_vien")
    op.execute("GRANT INSERT (vi_tri_id, ung_vien_id, cv_id, thu_tuyen, nguon_ung_tuyen) "
               "ON tuyen_dung.don_ung_tuyen TO dis_ung_vien")

    # 3. Lô nhập
    op.execute(BANG_LO)
    op.execute(BANG_DONG)
    op.execute("""CREATE TRIGGER trg_dong_lo_nhap_ngay_cap_nhat BEFORE UPDATE ON tuyen_dung.dong_lo_nhap
                    FOR EACH ROW EXECUTE FUNCTION core.dat_ngay_cap_nhat()""")
    op.execute("""CREATE TRIGGER trg_nhat_ky_lo_nhap AFTER INSERT OR UPDATE OR DELETE ON tuyen_dung.lo_nhap_cv
                    FOR EACH ROW EXECUTE FUNCTION audit.ghi_nhat_ky('lo_id')""")

    # 4. Hàm
    op.execute(HAM_NHAP)
    op.execute(HAM_LO)
    op.execute("REVOKE ALL ON FUNCTION core.so_dien_thoai_chuan(text), ho_so.nhap_cv_ho(uuid, text, text, text), "
               "core.lo_nhap_trong_pham_vi(uuid) FROM PUBLIC")

    # GRANT như 12_phan_quyen.sql mục 7c (quản trị viên: như "SELECT ON ALL TABLES IN SCHEMA tuyen_dung").
    op.execute("GRANT SELECT ON tuyen_dung.lo_nhap_cv, tuyen_dung.dong_lo_nhap "
               "TO dis_tuyen_dung, dis_truong_bo_phan, dis_quan_tri")
    op.execute("GRANT INSERT (vi_tri_id, nguon_ung_tuyen, nguoi_nhap_id, so_tep, ghi_chu) "
               "ON tuyen_dung.lo_nhap_cv TO dis_tuyen_dung")
    op.execute("GRANT INSERT (lo_id, thu_tu, ten_tep, khoa_luu_tru, dinh_dang, kich_thuoc_byte, ma_bam_tep) "
               "ON tuyen_dung.dong_lo_nhap TO dis_tuyen_dung")
    op.execute("GRANT UPDATE (trang_thai, loi, nguoi_xac_nhan_id, ngay_xac_nhan) "
               "ON tuyen_dung.dong_lo_nhap TO dis_tuyen_dung")
    op.execute("GRANT EXECUTE ON FUNCTION ho_so.nhap_cv_ho(uuid, text, text, text) TO dis_tuyen_dung")
    op.execute("GRANT EXECUTE ON FUNCTION core.lo_nhap_trong_pham_vi(uuid) TO dis_tuyen_dung, dis_truong_bo_phan")
    op.execute("GRANT SELECT (dong_id, khoa_luu_tru, dinh_dang, ma_bam_tep, trang_thai, so_lan_thu, ngay_tao, "
               "ngay_cap_nhat) ON tuyen_dung.dong_lo_nhap TO dis_dich_vu_ai")
    op.execute("GRANT UPDATE (trang_thai, so_lan_thu, ho_ten_doc_duoc, email_doc_duoc, sdt_doc_duoc, loi) "
               "ON tuyen_dung.dong_lo_nhap TO dis_dich_vu_ai")

    # 6. Lệch có từ trước (xem đầu tệp).
    op.execute(f"REVOKE ALL ON FUNCTION {HAM_RLS_CU} FROM PUBLIC")
    op.execute("GRANT SELECT ON tuyen_dung.v_ket_qua_cua_toi TO dis_quan_tri")

    # 5. RLS
    op.execute("ALTER TABLE tuyen_dung.lo_nhap_cv ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE tuyen_dung.dong_lo_nhap ENABLE ROW LEVEL SECURITY")
    op.execute(RLS)


def downgrade() -> None:
    op.execute("SET ROLE dis_owner")
    op.execute("""DO $$ DECLARE n int; BEGIN
      SELECT count(*) INTO n FROM core.nguoi_dung WHERE mat_khau_hash IS NULL;
      IF n > 0 THEN
        RAISE EXCEPTION 'Còn % tài khoản chưa có mật khẩu (nhập hộ) — xử lý trước khi hạ xuống 0009', n;
      END IF;
    END $$""")
    op.execute("DROP FUNCTION ho_so.nhap_cv_ho(uuid, text, text, text)")
    op.execute("DROP FUNCTION core.so_dien_thoai_chuan(text)")
    op.execute("DROP TABLE tuyen_dung.dong_lo_nhap")
    op.execute("DROP FUNCTION core.lo_nhap_trong_pham_vi(uuid)")
    op.execute("DROP TABLE tuyen_dung.lo_nhap_cv")
    op.execute("DROP TYPE tuyen_dung.e_trang_thai_dong_nhap")
    # CREATE OR REPLACE VIEW không bỏ được cột → xoá rồi tạo lại, cấp lại quyền như 12_phan_quyen.sql.
    op.execute("DROP VIEW tuyen_dung.v_bang_xep_hang")
    op.execute(V_BANG_XEP_HANG_CU)
    op.execute("GRANT SELECT ON tuyen_dung.v_bang_xep_hang TO dis_tuyen_dung, dis_truong_bo_phan, dis_quan_tri")
    op.execute("REVOKE INSERT (vi_tri_id, ung_vien_id, cv_id, thu_tuyen, nguon_ung_tuyen) "
               "ON tuyen_dung.don_ung_tuyen FROM dis_ung_vien")
    op.execute("GRANT INSERT ON tuyen_dung.don_ung_tuyen TO dis_ung_vien")
    op.execute("ALTER TABLE tuyen_dung.don_ung_tuyen DROP COLUMN nguoi_nhap_id")
    op.execute(TAI_KHOAN_CU)
    op.execute("ALTER TABLE core.nguoi_dung DROP CONSTRAINT nguoi_dung_mat_khau_ck")
    op.execute("ALTER TABLE core.nguoi_dung DROP COLUMN nguon_tai_khoan")
    op.execute("ALTER TABLE core.nguoi_dung ALTER COLUMN mat_khau_hash SET NOT NULL")
    op.execute("COMMENT ON COLUMN core.nguoi_dung.mat_khau_hash IS "
               "'Chuỗi băm mật khẩu, không bao giờ lưu mật khẩu gốc'")
    op.execute("DROP TYPE core.e_nguon_tai_khoan")
    op.execute(f"GRANT EXECUTE ON FUNCTION {HAM_RLS_CU} TO PUBLIC")
    op.execute("REVOKE SELECT ON tuyen_dung.v_ket_qua_cua_toi FROM dis_quan_tri")
