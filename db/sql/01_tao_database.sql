-- ========================================================================
-- TỆP NÀY ĐƯỢC SINH RA TỰ ĐỘNG — KHÔNG SỬA TRỰC TIẾP.
--   Bảng, cột, ràng buộc, chỉ mục  ->  sửa ở db/models/*.py
--   Role, hàm, trigger, view, GRANT, RLS  ->  sửa ở db/ddl/*.sql
--   Sinh lại bằng:  python3 tools/build_sql.py
-- ========================================================================

-- =====================================================================
-- 01_tao_database.sql — Tạo database
-- Chạy bằng superuser, KHÔNG nằm trong transaction (CREATE DATABASE).
--   psql -U postgres -f db/sql/01_tao_database.sql                      # tên mặc định
--   psql -U postgres -v ten_db=sang_loc_cv_thu -f db/sql/01_tao_database.sql
-- Tên database là biến psql ten_db (install.sh truyền từ biến môi trường DB), để dựng
-- được database thử và database production trên cùng một cụm.
-- =====================================================================
\if :{?ten_db}
\else
  \set ten_db sang_loc_cv
\endif

CREATE DATABASE :"ten_db"
    OWNER      dis_owner
    ENCODING   'UTF8'
    LC_COLLATE 'C.UTF-8'
    LC_CTYPE   'C.UTF-8'
    TEMPLATE   template0;

COMMENT ON DATABASE :"ten_db" IS
  'Đề tài 70 – Hệ thống sàng lọc CV hỗ trợ nhà tuyển dụng có tích hợp AI';

-- Thu hồi quyền mặc định mà PostgreSQL cấp cho PUBLIC:
-- không cho mọi role kết nối và tạo bảng lung tung.
REVOKE ALL ON DATABASE :"ten_db" FROM PUBLIC;
GRANT  CONNECT ON DATABASE :"ten_db" TO dis_app, dis_bi, dis_sao_luu;

-- Cấu hình mặc định cho database (áp dụng cho mọi phiên kết nối).
ALTER DATABASE :"ten_db" SET timezone            = 'Asia/Ho_Chi_Minh';
ALTER DATABASE :"ten_db" SET statement_timeout   = '30s';
ALTER DATABASE :"ten_db" SET idle_in_transaction_session_timeout = '60s';
ALTER DATABASE :"ten_db" SET lock_timeout        = '5s';
ALTER DATABASE :"ten_db" SET default_transaction_isolation = 'read committed';

-- Dịch vụ AI chạy nền, một số tác vụ bóc tách CV lâu hơn 30 giây.
ALTER ROLE dis_dich_vu_ai IN DATABASE :"ten_db" SET statement_timeout = '120s';
-- Truy vấn báo cáo thường nặng, cho chạy lâu hơn nhưng chỉ đọc.
ALTER ROLE dis_bao_cao    IN DATABASE :"ten_db" SET statement_timeout = '300s';
ALTER ROLE dis_bao_cao    IN DATABASE :"ten_db" SET default_transaction_read_only = on;
