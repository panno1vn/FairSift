-- ========================================================================
-- TỆP NÀY ĐƯỢC SINH RA TỰ ĐỘNG — KHÔNG SỬA TRỰC TIẾP.
--   Bảng, cột, ràng buộc, chỉ mục  ->  sửa ở db/models/*.py
--   Role, hàm, trigger, view, GRANT, RLS  ->  sửa ở db/ddl/*.sql
--   Sinh lại bằng:  python3 tools/build_sql.py
-- ========================================================================

-- =====================================================================
-- 03_domain_ham.sql — Hàm nền của lược đồ
--
-- Domain và enum KHÔNG khai ở đây: 4 miền giá trị và 14 kiểu ENUM nằm trong
-- db/models/base.py và db/models/kieu.py; tools/build_sql.py chèn chúng vào
-- hai chỗ đánh dấu @DOMAIN@ và @ENUM@ bên dưới khi sinh db/sql/03_kieu_du_lieu.sql.
-- Chạy bằng dis_owner.
-- =====================================================================
SET search_path = core, danh_muc, ho_so, tuyen_dung, audit, public, ext;

CREATE DOMAIN core.d_email AS ext.citext CHECK (VALUE ~ '^[^@[:space:]]+@[^@[:space:]]+\.[A-Za-z]{2,}$');

CREATE DOMAIN core.d_dien_thoai AS TEXT CHECK (VALUE ~ '^[0-9+][0-9 .()-]{7,19}$');

CREATE DOMAIN tuyen_dung.d_diem AS NUMERIC(5, 2) CHECK (VALUE >= 0 AND VALUE <= 100);

CREATE DOMAIN tuyen_dung.d_ty_le AS NUMERIC(5, 4) CHECK (VALUE >= 0 AND VALUE <= 1);

CREATE TYPE core.e_trang_thai_tai_khoan AS ENUM ('cho_kich_hoat', 'dang_hoat_dong', 'tam_khoa', 'da_khoa');

CREATE TYPE core.e_nguon_tai_khoan AS ENUM ('tu_dang_ky', 'chuyen_vien_nhap', 'sso', 'quan_tri_tao');

CREATE TYPE core.e_loai_thong_bao AS ENUM ('he_thong', 'ho_so', 'moi_phong_van', 'ket_qua', 'nhac_viec');

CREATE TYPE core.e_loai_thu AS ENUM ('xac_minh_email', 'dat_lai_mat_khau', 'kich_hoat_nhap_ho', 'ung_tuyen_nhanh', 'email_da_co_tai_khoan', 'da_nhan_ho_so', 'ket_qua_chua_phu_hop', 'ket_qua_trung_tuyen', 'moi_phong_van', 'phan_cong_phong_van', 'huy_phong_van', 'moi_nhan_vien', 'nhac_phong_van');

CREATE TYPE core.e_trang_thai_thu AS ENUM ('cho_gui', 'dang_gui', 'da_gui', 'loi');

CREATE TYPE core.e_muc_dich_ma AS ENUM ('xac_minh_email', 'dat_lai_mat_khau', 'kich_hoat', 'ung_tuyen_nhanh');

CREATE TYPE ho_so.e_dinh_dang_cv AS ENUM ('pdf', 'docx', 'doc', 'jpg', 'png');

CREATE TYPE ho_so.e_trang_thai_boc_tach AS ENUM ('cho_xu_ly', 'dang_xu_ly', 'thanh_cong', 'that_bai', 'cho_xu_ly_lai');

CREATE TYPE ho_so.e_nguon_trich_xuat AS ENUM ('ai_trich_xuat', 'ung_vien_sua', 'chuyen_vien_bo_sung');

CREATE TYPE ho_so.e_muc_do_ky_nang AS ENUM ('co_ban', 'trung_binh', 'thanh_thao', 'chuyen_sau');

CREATE TYPE tuyen_dung.e_trang_thai_vi_tri AS ENUM ('nhap', 'cho_duyet', 'bi_tu_choi', 'dang_dang', 'tam_dung', 'da_dong');

CREATE TYPE tuyen_dung.e_loai_tieu_chi AS ENUM ('ky_nang', 'kinh_nghiem', 'hoc_van', 'ngoai_ngu');

CREATE TYPE tuyen_dung.e_trang_thai_don AS ENUM ('moi_nop', 'dang_sang_loc', 'da_cham_diem', 'can_kiem_tra_tay', 'vao_vong_phong_van', 'da_phong_van', 'trung_tuyen', 'khong_trung_tuyen', 'ung_vien_tu_choi', 'khong_phan_hoi', 'rut_ho_so');

CREATE TYPE tuyen_dung.e_nguon_ung_tuyen AS ENUM ('trang_cong_ty', 'topcv', 'vietnamworks', 'linkedin', 'facebook', 'email', 'gioi_thieu', 'khac');

CREATE TYPE tuyen_dung.e_trang_thai_dong_nhap AS ENUM ('cho_doc', 'dang_doc', 'da_doc', 'loi_doc', 'da_nhap', 'da_co_don', 'bo_qua');

CREATE TYPE tuyen_dung.e_hinh_thuc_phong_van AS ENUM ('truc_tiep', 'truc_tuyen', 'dien_thoai');

CREATE TYPE tuyen_dung.e_trang_thai_lich AS ENUM ('da_len_lich', 'cho_xac_nhan', 'da_xac_nhan', 'doi_lich', 'hoan_thanh', 'ung_vien_vang', 'da_huy');

CREATE TYPE tuyen_dung.e_de_xuat_phong_van AS ENUM ('tuyen', 'can_can_nhac', 'khong_tuyen');

CREATE TYPE tuyen_dung.e_ket_qua_tuyen_dung AS ENUM ('trung_tuyen', 'khong_trung_tuyen', 'du_phong');

CREATE TYPE audit.e_hanh_dong AS ENUM ('them', 'sua', 'xoa', 'dang_nhap', 'dang_nhap_that_bai', 'dang_xuat', 'xem_ho_so', 'tai_tep_cv', 'doi_quyen', 'xuat_du_lieu');

-- ------------------------------------------------------------ hàm sinh khoá
-- UUID v7 có tính tăng dần theo thời gian nên chỉ mục B-tree ít phân mảnh hơn
-- UUID v4. PostgreSQL 18 có sẵn uuidv7(); bản cũ hơn lùi về gen_random_uuid().
CREATE OR REPLACE FUNCTION core.id_moi()
RETURNS uuid
LANGUAGE plpgsql
VOLATILE
SET search_path = pg_catalog, ext
AS $$
BEGIN
  RETURN uuidv7();
EXCEPTION WHEN undefined_function THEN
  RETURN ext.gen_random_uuid();
END $$;

COMMENT ON FUNCTION core.id_moi() IS
  'Sinh khoá chính dạng UUID: ưu tiên uuidv7() (PG18+), lùi về gen_random_uuid()';

-- --------------------------------------------- danh tính người dùng của phiên
-- Ứng dụng đặt: SET LOCAL app.nguoi_dung_id = '<uuid>' ở đầu mỗi transaction.
-- Toàn bộ chính sách RLS và trigger ghi nhật ký đều đọc qua hàm này.
CREATE OR REPLACE FUNCTION core.nguoi_dung_hien_tai()
RETURNS uuid
LANGUAGE sql
STABLE
SET search_path = pg_catalog
AS $$
  SELECT NULLIF(current_setting('app.nguoi_dung_id', true), '')::uuid
$$;

COMMENT ON FUNCTION core.nguoi_dung_hien_tai() IS
  'UUID người dùng của phiên hiện tại, lấy từ tham số app.nguoi_dung_id; NULL nếu chưa đặt';

-- Bỏ dấu tiếng Việt để so sánh và đánh chỉ mục.
-- Bản unaccent(text) một tham số KHÔNG phải IMMUTABLE (phụ thuộc từ điển đang
-- nạp) nên không dùng được trong chỉ mục; bản hai tham số thì IMMUTABLE.
CREATE OR REPLACE FUNCTION core.bo_dau(p_chuoi text)
RETURNS text
LANGUAGE sql
IMMUTABLE STRICT PARALLEL SAFE
SET search_path = pg_catalog, ext
AS $$
  SELECT ext.unaccent('ext.unaccent'::regdictionary, p_chuoi)
$$;

-- Hàm tiện ích cho trigger cập nhật ngay_cap_nhat.
CREATE OR REPLACE FUNCTION core.dat_ngay_cap_nhat()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog
AS $$
BEGIN
  NEW.ngay_cap_nhat := clock_timestamp();
  RETURN NEW;
END $$;
