-- =====================================================================
-- 04_ham_view_core.sql — Hàm tra quyền và view của schema core
-- Chạy bằng dis_owner, sau khi đã có bảng của schema core.
-- =====================================================================
SET search_path = core, danh_muc, ho_so, tuyen_dung, audit, public, ext;

-- ===================================================================
-- Hàm tra quyền — dùng cho cả ứng dụng lẫn chính sách RLS
-- ===================================================================

-- Danh sách quyền hiệu lực của một người dùng tại thời điểm hiện tại.
CREATE OR REPLACE FUNCTION core.quyen_cua(p_nguoi_dung_id uuid)
RETURNS TABLE (ma_quyen text, pham_vi_phong_ban_id uuid)
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = core, pg_catalog
AS $$
  SELECT q.ma_quyen, ndvt.pham_vi_phong_ban_id
    FROM core.nguoi_dung_vai_tro ndvt
    JOIN core.vai_tro_quyen vtq ON vtq.vai_tro_id = ndvt.vai_tro_id
    JOIN core.quyen         q   ON q.quyen_id     = vtq.quyen_id
   WHERE ndvt.nguoi_dung_id = p_nguoi_dung_id
     AND ndvt.hieu_luc_tu <= now()
     AND (ndvt.hieu_luc_den IS NULL OR ndvt.hieu_luc_den > now())
$$;

-- Người dùng của phiên hiện tại có quyền này không?
CREATE OR REPLACE FUNCTION core.co_quyen(p_ma_quyen text)
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = core, pg_catalog
AS $$
  SELECT EXISTS (SELECT 1 FROM core.quyen_cua(core.nguoi_dung_hien_tai()) q
                  WHERE q.ma_quyen = p_ma_quyen)
$$;

-- Các phòng ban mà người dùng hiện tại được phép thao tác.
-- Trả về rỗng nghĩa là không giới hạn phòng ban nào (vai trò toàn hệ thống).
CREATE OR REPLACE FUNCTION core.pham_vi_phong_ban()
RETURNS SETOF uuid
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = core, pg_catalog
AS $$
  SELECT DISTINCT ndvt.pham_vi_phong_ban_id
    FROM core.nguoi_dung_vai_tro ndvt
   WHERE ndvt.nguoi_dung_id = core.nguoi_dung_hien_tai()
     AND ndvt.pham_vi_phong_ban_id IS NOT NULL
     AND ndvt.hieu_luc_tu <= now()
     AND (ndvt.hieu_luc_den IS NULL OR ndvt.hieu_luc_den > now())
$$;

-- Như pham_vi_phong_ban() nhưng trả MỘT mảng; NULL = không giới hạn (vai trò toàn hệ thống).
-- Các hàm hỗ trợ RLS (13_rls.sql) tính mảng này một lần rồi so bằng "= ANY", thay vì gọi
-- trong_pham_vi() trên từng dòng của phép join: cách cũ làm bộ lập kế hoạch chạy hàm cho MỌI tin
-- tuyển dụng mỗi lần kiểm một đơn — bảng xếp hạng 1.000 hồ sơ mất 11 giây (migration 0008).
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

-- Ứng viên tương ứng với người dùng đang đăng nhập (dùng nhiều trong RLS).
CREATE OR REPLACE FUNCTION core.ung_vien_hien_tai()
RETURNS uuid
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = core, pg_catalog
AS $$
  SELECT uv.ung_vien_id
    FROM core.ung_vien uv
   WHERE uv.nguoi_dung_id = core.nguoi_dung_hien_tai()
$$;

-- Ghép người dùng với toàn bộ vai trò đang hiệu lực — dùng cho màn hình quản trị.
CREATE VIEW core.v_nguoi_dung_vai_tro AS
SELECT nd.nguoi_dung_id,
       nd.ho_ten,
       nd.email,
       nd.trang_thai,
       pb_nd.ten_phong_ban          AS phong_ban,
       vt.ma_vai_tro,
       vt.ten_vai_tro,
       vt.role_database,
       pb.ten_phong_ban             AS pham_vi_phong_ban,
       ndvt.hieu_luc_tu,
       ndvt.hieu_luc_den,
       (ndvt.hieu_luc_tu <= now()
        AND (ndvt.hieu_luc_den IS NULL OR ndvt.hieu_luc_den > now())) AS dang_hieu_luc
  FROM core.nguoi_dung nd
  JOIN core.nguoi_dung_vai_tro ndvt ON ndvt.nguoi_dung_id = nd.nguoi_dung_id
  JOIN core.vai_tro vt              ON vt.vai_tro_id = ndvt.vai_tro_id
  LEFT JOIN core.phong_ban pb       ON pb.phong_ban_id = ndvt.pham_vi_phong_ban_id
  LEFT JOIN core.phong_ban pb_nd    ON pb_nd.phong_ban_id = nd.phong_ban_id
 WHERE nd.ngay_xoa IS NULL;

-- ===================================================================
-- Hàm xác thực — đường duy nhất dis_app tự gọi khi CHƯA biết người dùng là ai
-- ===================================================================
-- Lúc đăng nhập, đăng ký hay làm mới phiên, ứng dụng chưa có danh tính để SET ROLE:
-- không role nghiệp vụ nào đọc được mat_khau_hash (12_phan_quyen.sql), cũng không role
-- nào tạo được tài khoản ứng viên. Các hàm dưới đây là SECURITY DEFINER, cấp EXECUTE
-- thẳng cho dis_app (không qua SET ROLE), và mỗi hàm chỉ làm đúng một việc hẹp: không
-- hàm nào trả về dữ liệu của tài khoản khác ngoài tài khoản đang xác thực.
-- Viết bằng plpgsql vì có hàm chạm tới bảng audit (tạo sau tệp này).

-- Thông tin để kiểm mật khẩu. Không có tài khoản thì trả rỗng — ứng dụng vẫn phải băm
-- thử một lần để thời gian trả lời không lộ email nào đã đăng ký.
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

-- Ghi kết quả một lần đăng nhập: đếm lần sai, khoá tạm sau 5 lần sai liên tiếp
-- (15 phút), ghi nhật ký. p_nguoi_dung_id NULL = email không tồn tại.
CREATE OR REPLACE FUNCTION core.ghi_dang_nhap(p_nguoi_dung_id uuid, p_email text,
                                              p_thanh_cong boolean, p_dia_chi_ip inet)
RETURNS void
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = core, audit, pg_catalog
AS $$
DECLARE
  c_so_lan_toi_da constant int      := 5;
  c_thoi_gian_khoa constant interval := '15 minutes';
BEGIN
  IF p_nguoi_dung_id IS NOT NULL THEN
    IF p_thanh_cong THEN
      UPDATE core.nguoi_dung
         SET so_lan_dang_nhap_sai = 0, khoa_den = NULL, lan_dang_nhap_cuoi = now()
       WHERE nguoi_dung_id = p_nguoi_dung_id;
    ELSE
      UPDATE core.nguoi_dung
         SET so_lan_dang_nhap_sai = least(so_lan_dang_nhap_sai + 1, 32767),
             khoa_den = CASE WHEN so_lan_dang_nhap_sai + 1 >= c_so_lan_toi_da
                             THEN now() + c_thoi_gian_khoa ELSE khoa_den END
       WHERE nguoi_dung_id = p_nguoi_dung_id;
    END IF;
  END IF;
  INSERT INTO audit.nhat_ky_hoat_dong
         (nguoi_dung_id, hanh_dong, doi_tuong, doi_tuong_id, du_lieu_moi, dia_chi_ip)
  VALUES (p_nguoi_dung_id,
          (CASE WHEN p_thanh_cong THEN 'dang_nhap' ELSE 'dang_nhap_that_bai' END)::audit.e_hanh_dong,
          'core.nguoi_dung', p_nguoi_dung_id::text,
          CASE WHEN p_nguoi_dung_id IS NULL THEN jsonb_build_object('email', left(p_email, 254)) END,
          p_dia_chi_ip);
END $$;

-- Đăng ký tài khoản ứng viên (UC-01). Tài khoản nội bộ do quản trị viên tạo, không qua đây.
-- Bắt buộc đồng ý xử lý dữ liệu cá nhân (Luật Bảo vệ dữ liệu cá nhân 2025, Điều 25 khoản 1 điểm b).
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

-- Phiên đăng nhập: chỉ lưu mã băm của refresh token. Tạo sau khi ứng dụng đã kiểm
-- xong mật khẩu.
CREATE OR REPLACE FUNCTION core.tao_phien(p_nguoi_dung_id uuid, p_token_hash bytea,
                                          p_het_han timestamptz, p_dia_chi_ip inet, p_thiet_bi text)
RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = core, pg_catalog
AS $$
DECLARE v_id uuid;
BEGIN
  INSERT INTO core.phien_dang_nhap (nguoi_dung_id, token_hash, het_han_luc, dia_chi_ip, thiet_bi)
  VALUES (p_nguoi_dung_id, p_token_hash, p_het_han, p_dia_chi_ip, left(p_thiet_bi, 300))
  RETURNING phien_id INTO v_id;
  RETURN v_id;
END $$;

-- Làm mới phiên theo kiểu xoay vòng: token cũ bị thu hồi, token mới thay chỗ.
-- Token cũ đã bị thu hồi mà còn được dùng lại nghĩa là token đã lộ — thu hồi mọi phiên
-- của tài khoản đó và trả rỗng. Tài khoản bị khoá hay xoá thì cũng trả rỗng.
CREATE OR REPLACE FUNCTION core.doi_phien(p_token_hash_cu bytea, p_token_hash_moi bytea,
                                          p_het_han timestamptz)
RETURNS TABLE (nguoi_dung_id uuid, vai_tro text[])
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = core, pg_catalog
AS $$
#variable_conflict use_column
DECLARE
  v_phien core.phien_dang_nhap;
BEGIN
  SELECT * INTO v_phien FROM core.phien_dang_nhap p
   WHERE p.token_hash = p_token_hash_cu FOR UPDATE;
  IF NOT FOUND OR v_phien.het_han_luc <= now() THEN
    RETURN;
  END IF;
  IF v_phien.thu_hoi_luc IS NOT NULL THEN
    UPDATE core.phien_dang_nhap p SET thu_hoi_luc = now()
     WHERE p.nguoi_dung_id = v_phien.nguoi_dung_id AND p.thu_hoi_luc IS NULL;
    RETURN;
  END IF;
  UPDATE core.phien_dang_nhap p SET thu_hoi_luc = now() WHERE p.phien_id = v_phien.phien_id;
  IF NOT EXISTS (SELECT 1 FROM core.nguoi_dung nd
                  WHERE nd.nguoi_dung_id = v_phien.nguoi_dung_id
                    AND nd.ngay_xoa IS NULL
                    AND nd.trang_thai = 'dang_hoat_dong'
                    AND (nd.khoa_den IS NULL OR nd.khoa_den <= now())) THEN
    RETURN;
  END IF;
  INSERT INTO core.phien_dang_nhap (nguoi_dung_id, token_hash, het_han_luc, dia_chi_ip, thiet_bi)
  VALUES (v_phien.nguoi_dung_id, p_token_hash_moi, p_het_han, v_phien.dia_chi_ip, v_phien.thiet_bi);
  RETURN QUERY
  SELECT v_phien.nguoi_dung_id,
         coalesce((SELECT array_agg(DISTINCT vt.role_database::text)
                     FROM core.nguoi_dung_vai_tro ndvt
                     JOIN core.vai_tro vt ON vt.vai_tro_id = ndvt.vai_tro_id
                    WHERE ndvt.nguoi_dung_id = v_phien.nguoi_dung_id
                      AND ndvt.hieu_luc_tu <= now()
                      AND (ndvt.hieu_luc_den IS NULL OR ndvt.hieu_luc_den > now())),
                  '{}'::text[]);
END $$;

-- Đăng xuất: thu hồi đúng phiên mang token này.
CREATE OR REPLACE FUNCTION core.thu_hoi_phien(p_token_hash bytea)
RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = core, pg_catalog
AS $$
BEGIN
  UPDATE core.phien_dang_nhap SET thu_hoi_luc = now()
   WHERE token_hash = p_token_hash AND thu_hoi_luc IS NULL;
  RETURN FOUND;
END $$;


-- ===================================================================
-- Thư và mã dùng một lần (kế hoạch cải tiến đợt 2, giai đoạn 2; migration 0011)
-- ===================================================================
-- Sự kiện nghiệp vụ xếp thư vào core.thu_cho_gui trong CÙNG giao dịch; tiến trình gui_thu (role dis_gui_thu) gửi
-- qua SMTP. Thư cần đường dẫn có mã thì mã được sinh LÚC GỬI (core.ghi_ma_cho_thu): database chỉ giữ SHA-256 của mã,
-- mã thô chỉ nằm trong thư. Một đường "đặt mật khẩu bằng mã" dùng chung cho quên mật khẩu, kích hoạt hồ sơ nhập hộ và
-- xác nhận ứng tuyển nhanh — bấm được đường dẫn gửi tới email nghĩa là sở hữu email đó, nên email cũng được xác minh.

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

-- Thông tin của một mã cho trang "đặt mật khẩu" (dis_app): mục đích, họ tên, có cần đồng ý xử lý dữ liệu không, tin
-- của ứng tuyển nhanh, có phải nhân viên không (0015: thư mời nhân viên cũng dùng mã kich_hoat — trang phải nói đúng người).
-- Không tiêu mã. Mã lạ thì trả rỗng.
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

