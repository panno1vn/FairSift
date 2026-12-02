-- ========================================================================
-- TỆP NÀY ĐƯỢC SINH RA TỰ ĐỘNG — KHÔNG SỬA TRỰC TIẾP.
--   Bảng, cột, ràng buộc, chỉ mục  ->  sửa ở db/models/*.py
--   Role, hàm, trigger, view, GRANT, RLS  ->  sửa ở db/ddl/*.sql
--   Sinh lại bằng:  python3 tools/build_sql.py
-- ========================================================================

-- =====================================================================
-- 15_pgvector_tuy_chon.sql — Lưu vector ngữ nghĩa (TUỲ CHỌN)
--
-- Cần gói pgvector trên máy chủ:
--   sudo apt install postgresql-18-pgvector      (Debian/Ubuntu)
-- Nếu chưa cài thì bỏ qua tệp này; toàn bộ phần còn lại của CSDL vẫn chạy,
-- chỉ là bước "đối sánh theo ngữ nghĩa" lùi về tra từ đồng nghĩa.
--
-- Số chiều 768 khớp với mô hình embedding đa ngữ chạy TẠI CHỖ (multilingual-e5-base)
-- khai trong danh_muc.phien_ban_mo_hinh. Không gọi dịch vụ vector bên ngoài:
-- dữ liệu ứng viên không rời khỏi máy chủ — xem mục 6.2 của báo cáo.
-- Đổi sang mô hình khác số chiều thì phải sửa cả ba bảng vector và chỉ mục HNSW.
-- =====================================================================
CREATE EXTENSION IF NOT EXISTS vector SCHEMA ext;
SET search_path = core, danh_muc, ho_so, tuyen_dung, audit, public, ext;

-- Vector của tên kỹ năng chuẩn: dùng để so "ReactJS" với "React.js" và
-- với cả những chuỗi chưa có trong từ điển từ đồng nghĩa.
CREATE TABLE danh_muc.vector_ky_nang (
    ky_nang_id     uuid PRIMARY KEY REFERENCES danh_muc.ky_nang(ky_nang_id) ON DELETE CASCADE,
    phien_ban_id   uuid NOT NULL REFERENCES danh_muc.phien_ban_mo_hinh(phien_ban_id),
    vector_ngu_nghia ext.vector(768) NOT NULL,
    ngay_tao       timestamptz NOT NULL DEFAULT now()
);
-- HNSW: tìm k láng giềng gần nhất nhanh, phù hợp khi số kỹ năng còn tăng dần.
CREATE INDEX vector_ky_nang_hnsw
  ON danh_muc.vector_ky_nang USING hnsw (vector_ngu_nghia ext.vector_cosine_ops);

-- Vector của mô tả công việc, tính lại mỗi khi tin tuyển dụng được sửa.
CREATE TABLE tuyen_dung.vector_vi_tri (
    vi_tri_id      uuid PRIMARY KEY REFERENCES tuyen_dung.vi_tri_tuyen_dung(vi_tri_id) ON DELETE CASCADE,
    phien_ban_id   uuid NOT NULL REFERENCES danh_muc.phien_ban_mo_hinh(phien_ban_id),
    vector_ngu_nghia ext.vector(768) NOT NULL,
    ngay_tao       timestamptz NOT NULL DEFAULT now()
);

-- Vector của hồ sơ đã trích xuất.
CREATE TABLE ho_so.vector_ho_so (
    trich_xuat_id  uuid PRIMARY KEY REFERENCES ho_so.thong_tin_trich_xuat(trich_xuat_id) ON DELETE CASCADE,
    phien_ban_id   uuid NOT NULL REFERENCES danh_muc.phien_ban_mo_hinh(phien_ban_id),
    vector_ngu_nghia ext.vector(768) NOT NULL,
    ngay_tao       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX vector_ho_so_hnsw
  ON ho_so.vector_ho_so USING hnsw (vector_ngu_nghia ext.vector_cosine_ops);

GRANT SELECT, INSERT, UPDATE, DELETE
  ON danh_muc.vector_ky_nang, tuyen_dung.vector_vi_tri, ho_so.vector_ho_so TO dis_dich_vu_ai;
GRANT SELECT ON danh_muc.vector_ky_nang TO dis_quan_tri;

ALTER TABLE ho_so.vector_ho_so ENABLE ROW LEVEL SECURITY;
CREATE POLICY vector_ho_so_ai ON ho_so.vector_ho_so
  FOR ALL TO dis_dich_vu_ai USING (true) WITH CHECK (true);
-- Hàm ho_so.sua_trich_xuat (chủ dis_owner, 0014) chép vector của bản AI sang bản người sửa — vector tính từ văn bản
-- CV, không đổi khi sửa thông tin. Bảng này do superuser tạo nên dis_owner cần quyền và chính sách như mọi role khác.
GRANT SELECT, INSERT ON ho_so.vector_ho_so TO dis_owner;
CREATE POLICY vector_ho_so_ban_sua ON ho_so.vector_ho_so
  FOR ALL TO dis_owner USING (true) WITH CHECK (true);
