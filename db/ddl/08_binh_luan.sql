-- =====================================================================
-- 08_binh_luan.sql — Bình luận cho ràng buộc của schema tuyen_dung
--
-- SQLAlchemy phát sinh được COMMENT ON TABLE và COMMENT ON COLUMN nhưng
-- không phát sinh được COMMENT ON CONSTRAINT, nên câu này giữ ở dạng SQL thuần.
-- =====================================================================
SET search_path = core, danh_muc, ho_so, tuyen_dung, audit, public, ext;

COMMENT ON CONSTRAINT nguoi_phong_van_nguoi_dung_id_khoang_thoi_gian_excl
  ON tuyen_dung.nguoi_phong_van IS
  'Chặn xếp trùng lịch: một người phỏng vấn không nhận hai cuộc giao nhau về thời gian';
