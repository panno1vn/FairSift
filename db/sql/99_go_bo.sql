-- ========================================================================
-- TỆP NÀY ĐƯỢC SINH RA TỰ ĐỘNG — KHÔNG SỬA TRỰC TIẾP.
--   Bảng, cột, ràng buộc, chỉ mục  ->  sửa ở db/models/*.py
--   Role, hàm, trigger, view, GRANT, RLS  ->  sửa ở db/ddl/*.sql
--   Sinh lại bằng:  python3 tools/build_sql.py
-- ========================================================================

-- =====================================================================
-- 99_go_bo.sql — Gỡ toàn bộ cấu trúc (chỉ dùng khi dựng lại môi trường thử)
-- CẢNH BÁO: xoá sạch dữ liệu. Không chạy trên môi trường thật.
-- =====================================================================
DROP SCHEMA IF EXISTS audit      CASCADE;
DROP SCHEMA IF EXISTS tuyen_dung CASCADE;
DROP SCHEMA IF EXISTS ho_so      CASCADE;
DROP SCHEMA IF EXISTS danh_muc   CASCADE;
DROP SCHEMA IF EXISTS core       CASCADE;
-- Giữ lại schema ext để khỏi cài lại extension.
