-- ========================================================================
-- TỆP NÀY ĐƯỢC SINH RA TỰ ĐỘNG — KHÔNG SỬA TRỰC TIẾP.
--   Bảng, cột, ràng buộc, chỉ mục  ->  sửa ở db/models/*.py
--   Role, hàm, trigger, view, GRANT, RLS  ->  sửa ở db/ddl/*.sql
--   Sinh lại bằng:  python3 tools/build_sql.py
-- ========================================================================

-- =====================================================================
-- 09_audit.sql — Nhật ký (schema audit)
-- =====================================================================
SET search_path = core, danh_muc, ho_so, tuyen_dung, audit, public, ext;

CREATE TABLE audit.lan_xem_xep_hang (
	lan_xem_id UUID DEFAULT core.id_moi() NOT NULL, 
	vi_tri_id UUID NOT NULL, 
	nguoi_xem_id UUID NOT NULL, 
	role_database name DEFAULT current_user NOT NULL, 
	cot_sap_xep TEXT NOT NULL, 
	loc_trang_thai TEXT, 
	bo_qua INTEGER DEFAULT 0 NOT NULL, 
	so_dong INTEGER NOT NULL, 
	phien_ban_mo_hinh TEXT, 
	thoi_diem TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (lan_xem_id), 
	CHECK (cot_sap_xep IN ('cong_thuc', 'mo_hinh', 'ngay_nop')), 
	CHECK (bo_qua >= 0), 
	CHECK (so_dong >= 0)
);

CREATE INDEX lan_xem_nguoi_xem_idx ON audit.lan_xem_xep_hang (nguoi_xem_id, thoi_diem DESC);

CREATE INDEX lan_xem_vi_tri_idx ON audit.lan_xem_xep_hang (vi_tri_id, thoi_diem DESC);

COMMENT ON TABLE audit.lan_xem_xep_hang IS 'Bản chụp hiển thị: mỗi lần mở bảng xếp hạng — để nhãn người (quyết định của chuyên viên) tách được khỏi thiên lệch theo vị trí hiển thị';

COMMENT ON COLUMN audit.lan_xem_xep_hang.cot_sap_xep IS 'Cột đang sắp xếp: cong_thuc (cột chính), mo_hinh, ngay_nop';

COMMENT ON COLUMN audit.lan_xem_xep_hang.phien_ban_mo_hinh IS 'ma_phien_ban của mô hình đứng ở cột gợi ý lúc xem';

CREATE TABLE audit.nhat_ky_hoat_dong (
	nhat_ky_id UUID DEFAULT core.id_moi() NOT NULL, 
	thoi_diem TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	nguoi_dung_id UUID, 
	role_database name DEFAULT current_user NOT NULL, 
	hanh_dong audit.e_hanh_dong NOT NULL, 
	doi_tuong TEXT NOT NULL, 
	doi_tuong_id TEXT, 
	du_lieu_cu JSONB, 
	du_lieu_moi JSONB, 
	dia_chi_ip INET, 
	user_agent TEXT, 
	ghi_chu TEXT, 
	PRIMARY KEY (nhat_ky_id, thoi_diem)
)
 PARTITION BY RANGE (thoi_diem);

CREATE INDEX nhat_ky_doi_tuong_idx ON audit.nhat_ky_hoat_dong (doi_tuong, doi_tuong_id, thoi_diem DESC);

CREATE INDEX nhat_ky_hanh_dong_idx ON audit.nhat_ky_hoat_dong (hanh_dong, thoi_diem DESC);

CREATE INDEX nhat_ky_nguoi_dung_idx ON audit.nhat_ky_hoat_dong (nguoi_dung_id, thoi_diem DESC);

COMMENT ON COLUMN audit.nhat_ky_hoat_dong.doi_tuong IS 'Tên bảng hoặc tên nghiệp vụ';

COMMENT ON COLUMN audit.nhat_ky_hoat_dong.doi_tuong_id IS 'Khoá của bản ghi bị tác động, để dạng text vì khoá chính của các bảng không đồng nhất';

CREATE TABLE audit.nhat_ky_truy_cap_cv (
	truy_cap_id UUID DEFAULT core.id_moi() NOT NULL, 
	cv_id UUID NOT NULL, 
	nguoi_dung_id UUID, 
	muc_dich TEXT NOT NULL, 
	dia_chi_ip INET, 
	duong_dan_het_han TIMESTAMP WITH TIME ZONE, 
	thoi_diem TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (truy_cap_id), 
	CHECK (muc_dich IN ('xem', 'tai_ve', 'boc_tach_ai', 'xuat_bao_cao'))
);

CREATE INDEX truy_cap_cv_idx ON audit.nhat_ky_truy_cap_cv (cv_id, thoi_diem DESC);

CREATE INDEX truy_cap_nguoi_dung_idx ON audit.nhat_ky_truy_cap_cv (nguoi_dung_id, thoi_diem DESC);

CREATE TABLE audit.thong_ke_thien_lech (
	thong_ke_id UUID DEFAULT core.id_moi() NOT NULL, 
	vi_tri_id UUID, 
	ky_thong_ke DATERANGE NOT NULL, 
	tieu_chi_nhom TEXT NOT NULL, 
	gia_tri_nhom TEXT NOT NULL, 
	so_ho_so INTEGER NOT NULL, 
	so_qua_vong INTEGER NOT NULL, 
	diem_trung_binh tuyen_dung.d_diem, 
	ngay_tinh TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (thong_ke_id), 
	CHECK (so_ho_so >= 0), 
	CHECK (so_qua_vong >= 0), 
	CONSTRAINT thong_ke_so_luong_ck CHECK (so_qua_vong <= so_ho_so)
);

CREATE INDEX thong_ke_vi_tri_idx ON audit.thong_ke_thien_lech (vi_tri_id, ngay_tinh DESC);

COMMENT ON COLUMN audit.thong_ke_thien_lech.tieu_chi_nhom IS 'Ví dụ: ''nhom_tuoi'', ''gioi_tinh'', ''khu_vuc''';

CREATE TABLE audit.dong_xem_xep_hang (
	lan_xem_id UUID NOT NULL, 
	thu_tu_hien_thi SMALLINT NOT NULL, 
	don_id UUID NOT NULL, 
	thu_hang_cong_thuc INTEGER, 
	thu_hang_mo_hinh INTEGER, 
	diem_cong_thuc tuyen_dung.d_diem, 
	diem_mo_hinh tuyen_dung.d_diem, 
	PRIMARY KEY (lan_xem_id, thu_tu_hien_thi), 
	CHECK (thu_tu_hien_thi > 0), 
	FOREIGN KEY(lan_xem_id) REFERENCES audit.lan_xem_xep_hang (lan_xem_id) ON DELETE CASCADE
);

CREATE INDEX dong_xem_don_idx ON audit.dong_xem_xep_hang (don_id);

COMMENT ON COLUMN audit.dong_xem_xep_hang.thu_tu_hien_thi IS 'Vị trí trên màn hình, tính cả phần bỏ qua khi phân trang';

-- =====================================================================
-- 09_phan_manh.sql — Phân mảnh của audit.nhat_ky_hoat_dong
--
-- SQLAlchemy mô tả được bảng cha (PARTITION BY RANGE) nhưng không mô tả
-- được từng phân mảnh con, nên phần này giữ ở dạng SQL thuần.
-- =====================================================================

-- Phân mảnh mặc định: hứng mọi bản ghi rơi ngoài các tháng đã tạo, để không
-- bao giờ mất nhật ký vì quên tạo phân mảnh.
CREATE TABLE audit.nhat_ky_hoat_dong_mac_dinh
  PARTITION OF audit.nhat_ky_hoat_dong DEFAULT;

-- Hàm tạo phân mảnh cho một tháng bất kỳ; gọi định kỳ bằng cron/pg_cron.
CREATE OR REPLACE FUNCTION audit.tao_phan_manh_thang(p_thang date)
RETURNS text
LANGUAGE plpgsql
SET search_path = audit, pg_catalog
AS $$
DECLARE
  v_dau  date := date_trunc('month', p_thang)::date;
  v_cuoi date := (date_trunc('month', p_thang) + interval '1 month')::date;
  v_ten  text := format('nhat_ky_hoat_dong_%s', to_char(v_dau, 'YYYY_MM'));
BEGIN
  IF EXISTS (SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
              WHERE n.nspname = 'audit' AND c.relname = v_ten) THEN
    RETURN v_ten || ' (đã có)';
  END IF;
  EXECUTE format(
    'CREATE TABLE audit.%I PARTITION OF audit.nhat_ky_hoat_dong FOR VALUES FROM (%L) TO (%L)',
    v_ten, v_dau, v_cuoi);
  EXECUTE format('ALTER TABLE audit.%I OWNER TO dis_owner', v_ten);
  RETURN v_ten;
END $$;

COMMENT ON FUNCTION audit.tao_phan_manh_thang(date) IS
  'Tạo phân mảnh nhật ký cho một tháng; nên chạy trước ngày 25 hằng tháng cho tháng kế tiếp';

-- Tạo sẵn phân mảnh cho tháng này và 2 tháng tới.
SELECT audit.tao_phan_manh_thang((CURRENT_DATE + (n || ' month')::interval)::date)
  FROM generate_series(0, 2) AS n;
