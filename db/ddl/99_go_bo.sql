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
