-- ========================================================================
-- TỆP NÀY ĐƯỢC SINH RA TỰ ĐỘNG — KHÔNG SỬA TRỰC TIẾP.
--   Bảng, cột, ràng buộc, chỉ mục  ->  sửa ở db/models/*.py
--   Role, hàm, trigger, view, GRANT, RLS  ->  sửa ở db/ddl/*.sql
--   Sinh lại bằng:  python3 tools/build_sql.py
-- ========================================================================

-- =====================================================================
-- 02_schema_extension.sql — Extension và schema
-- Chạy trong database của hệ thống (mặc định sang_loc_cv) bằng superuser.
--   psql -U postgres -d sang_loc_cv -f db/02_schema_extension.sql
-- =====================================================================

-- ---------------------------------------------------------------- extension
-- Đặt riêng trong schema ext để không làm bẩn public và để cố định search_path.
CREATE SCHEMA IF NOT EXISTS ext;

CREATE EXTENSION IF NOT EXISTS pgcrypto  SCHEMA ext;  -- gen_random_uuid, băm mật khẩu
CREATE EXTENSION IF NOT EXISTS citext    SCHEMA ext;  -- email không phân biệt hoa thường
CREATE EXTENSION IF NOT EXISTS unaccent  SCHEMA ext;  -- bỏ dấu tiếng Việt khi tìm kiếm
CREATE EXTENSION IF NOT EXISTS pg_trgm   SCHEMA ext;  -- tìm gần đúng tên kỹ năng
CREATE EXTENSION IF NOT EXISTS btree_gist SCHEMA ext; -- ràng buộc chống trùng lịch phỏng vấn

-- pgvector (lưu vector ngữ nghĩa) cài riêng ở 15_pgvector_tuy_chon.sql
-- vì trên máy chưa cài gói postgresql-NN-pgvector thì lệnh sẽ lỗi.

-- ------------------------------------------------------------------- schema
-- Chia theo 4 nhóm nghiệp vụ trong báo cáo, cộng thêm ext và audit.
CREATE SCHEMA IF NOT EXISTS core      AUTHORIZATION dis_owner; -- tài khoản, phân quyền
CREATE SCHEMA IF NOT EXISTS danh_muc  AUTHORIZATION dis_owner; -- kỹ năng, cấu hình dùng chung
CREATE SCHEMA IF NOT EXISTS ho_so     AUTHORIZATION dis_owner; -- CV và dữ liệu AI trích xuất
CREATE SCHEMA IF NOT EXISTS tuyen_dung AUTHORIZATION dis_owner;-- vị trí, đơn, chấm điểm, phỏng vấn
CREATE SCHEMA IF NOT EXISTS audit     AUTHORIZATION dis_owner; -- nhật ký, không sửa không xoá

COMMENT ON SCHEMA core       IS 'Tài khoản, vai trò, quyền, phiên đăng nhập, thông báo';
COMMENT ON SCHEMA danh_muc   IS 'Danh mục dùng chung: kỹ năng, từ đồng nghĩa, tham số hệ thống';
COMMENT ON SCHEMA ho_so      IS 'Tệp CV gốc và thông tin do dịch vụ AI trích xuất';
COMMENT ON SCHEMA tuyen_dung IS 'Vị trí tuyển dụng, tiêu chí, đơn ứng tuyển, chấm điểm, phỏng vấn';
COMMENT ON SCHEMA audit      IS 'Nhật ký hoạt động và nhật ký truy cập tệp CV (chỉ ghi thêm)';

-- Không cho tạo object trong public (khuyến nghị bảo mật của PostgreSQL).
REVOKE CREATE ON SCHEMA public FROM PUBLIC;

-- Ai cũng cần đọc được extension.
GRANT USAGE ON SCHEMA ext TO PUBLIC;

-- search_path cố định, tránh bị chiếm quyền qua schema giả mạo.
-- Áp cho chính database đang kết nối, nên chạy được với mọi tên database.
DO $$ BEGIN
  EXECUTE format('ALTER DATABASE %I SET search_path = core, danh_muc, ho_so, tuyen_dung, audit, public, ext',
                 current_database());
END $$;
