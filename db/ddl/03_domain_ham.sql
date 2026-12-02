-- =====================================================================
-- 03_domain_ham.sql — Hàm nền của lược đồ
--
-- Domain và enum KHÔNG khai ở đây: 4 miền giá trị và 14 kiểu ENUM nằm trong
-- db/models/base.py và db/models/kieu.py; tools/build_sql.py chèn chúng vào
-- hai chỗ đánh dấu @DOMAIN@ và @ENUM@ bên dưới khi sinh db/sql/03_kieu_du_lieu.sql.
-- Chạy bằng dis_owner.
-- =====================================================================
SET search_path = core, danh_muc, ho_so, tuyen_dung, audit, public, ext;

-- @DOMAIN@

-- @ENUM@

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
