-- Số đếm để đối chiếu bản sao lưu với bản khôi phục (deploy/sao_luu.sh ghi vào thong_tin.txt, deploy/khoi_phuc.sh so
-- lại). Gồm cả cấu trúc — khôi phục thiếu chính sách RLS / trigger / chỉ mục cũng là khôi phục hỏng.
-- Chạy: psql -XAt -F= (mỗi dòng "ten=so").
SELECT 'alembic', version_num FROM core.alembic_version
UNION ALL SELECT 'nguoi_dung', count(*)::text FROM core.nguoi_dung
UNION ALL SELECT 'ho_so_cv', count(*)::text FROM ho_so.ho_so_cv
UNION ALL SELECT 'don_ung_tuyen', count(*)::text FROM tuyen_dung.don_ung_tuyen
UNION ALL SELECT 'ket_qua_cham_diem', count(*)::text FROM tuyen_dung.ket_qua_cham_diem
UNION ALL SELECT 'lich_phong_van', count(*)::text FROM tuyen_dung.lich_phong_van
UNION ALL SELECT 'nhat_ky_hoat_dong', count(*)::text FROM audit.nhat_ky_hoat_dong
UNION ALL SELECT 'chinh_sach_rls', count(*)::text FROM pg_policies
UNION ALL SELECT 'trigger', count(*)::text FROM pg_trigger WHERE NOT tgisinternal
UNION ALL SELECT 'chi_muc', count(*)::text FROM pg_indexes
           WHERE schemaname IN ('core', 'danh_muc', 'ho_so', 'tuyen_dung', 'audit')
UNION ALL SELECT 'ham', count(*)::text FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
           WHERE n.nspname IN ('core', 'danh_muc', 'ho_so', 'tuyen_dung', 'audit');
