-- ========================================================================
-- TỆP NÀY ĐƯỢC SINH RA TỰ ĐỘNG — KHÔNG SỬA TRỰC TIẾP.
--   Bảng, cột, ràng buộc, chỉ mục  ->  sửa ở db/models/*.py
--   Role, hàm, trigger, view, GRANT, RLS  ->  sửa ở db/ddl/*.sql
--   Sinh lại bằng:  python3 tools/build_sql.py
-- ========================================================================

-- =====================================================================
-- 05_danh_muc.sql — Danh mục dùng chung (schema danh_muc)
-- =====================================================================
SET search_path = core, danh_muc, ho_so, tuyen_dung, audit, public, ext;

CREATE TABLE danh_muc.bac_hoc_van (
	bac_id UUID DEFAULT core.id_moi() NOT NULL, 
	ma_bac TEXT NOT NULL, 
	ten_bac TEXT NOT NULL, 
	thu_bac SMALLINT NOT NULL, 
	diem_quy_doi tuyen_dung.d_diem NOT NULL, 
	PRIMARY KEY (bac_id), 
	CHECK (thu_bac BETWEEN 1 AND 10), 
	UNIQUE (ma_bac), 
	UNIQUE (thu_bac)
);

COMMENT ON TABLE danh_muc.bac_hoc_van IS 'Bảng quy đổi bậc học sang thang 0-100, phục vụ thành phần điểm học vấn';

CREATE TABLE danh_muc.ngon_ngu (
	ngon_ngu_id UUID DEFAULT core.id_moi() NOT NULL, 
	ma_ngon_ngu TEXT NOT NULL, 
	ten_ngon_ngu TEXT NOT NULL, 
	PRIMARY KEY (ngon_ngu_id), 
	CHECK (ma_ngon_ngu ~ '^[a-z]{2,3}$'), 
	UNIQUE (ma_ngon_ngu)
);

CREATE TABLE danh_muc.nhom_ky_nang (
	nhom_id UUID DEFAULT core.id_moi() NOT NULL, 
	ma_nhom TEXT NOT NULL, 
	ten_nhom TEXT NOT NULL, 
	thu_tu_hien_thi SMALLINT DEFAULT 0 NOT NULL, 
	ngay_tao TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (nhom_id), 
	UNIQUE (ma_nhom)
);

CREATE TABLE danh_muc.phien_ban_mo_hinh (
	phien_ban_id UUID DEFAULT core.id_moi() NOT NULL, 
	ma_phien_ban TEXT NOT NULL, 
	loai_mo_hinh TEXT NOT NULL, 
	nha_cung_cap TEXT NOT NULL, 
	ten_mo_hinh TEXT NOT NULL, 
	so_chieu_vector INTEGER, 
	tham_so JSONB DEFAULT '{}'::jsonb NOT NULL, 
	dang_su_dung BOOLEAN DEFAULT false NOT NULL, 
	ngay_bat_dau TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	ngay_ket_thuc TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (phien_ban_id), 
	CHECK (loai_mo_hinh IN ('trich_xuat', 'embedding', 'ocr', 'giai_thich', 'cham_diem')), 
	CHECK (so_chieu_vector IS NULL OR so_chieu_vector BETWEEN 64 AND 8192), 
	UNIQUE (ma_phien_ban)
);

CREATE UNIQUE INDEX phien_ban_dang_dung_uq ON danh_muc.phien_ban_mo_hinh (loai_mo_hinh) WHERE dang_su_dung;

CREATE TABLE danh_muc.quy_doi_ngoai_ngu (
	quy_doi_id UUID DEFAULT core.id_moi() NOT NULL, 
	ngon_ngu_id UUID NOT NULL, 
	ten_chung_chi TEXT NOT NULL, 
	diem_tu NUMERIC(6, 2), 
	diem_den NUMERIC(6, 2), 
	bac_quy_doi SMALLINT NOT NULL, 
	diem_thang_100 tuyen_dung.d_diem NOT NULL, 
	PRIMARY KEY (quy_doi_id), 
	CHECK (bac_quy_doi BETWEEN 1 AND 6), 
	UNIQUE (ngon_ngu_id, ten_chung_chi, bac_quy_doi), 
	CONSTRAINT quy_doi_khoang_ck CHECK (diem_tu IS NULL OR diem_den IS NULL OR diem_den >= diem_tu), 
	FOREIGN KEY(ngon_ngu_id) REFERENCES danh_muc.ngon_ngu (ngon_ngu_id)
);

CREATE TABLE danh_muc.ky_nang (
	ky_nang_id UUID DEFAULT core.id_moi() NOT NULL, 
	ten_chuan TEXT NOT NULL, 
	nhom_id UUID, 
	mo_ta TEXT, 
	da_duyet BOOLEAN DEFAULT true NOT NULL, 
	dang_hoat_dong BOOLEAN DEFAULT true NOT NULL, 
	nguoi_tao_id UUID, 
	ngay_tao TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	ngay_cap_nhat TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (ky_nang_id), 
	CHECK (length(btrim(ten_chuan)) > 0), 
	FOREIGN KEY(nhom_id) REFERENCES danh_muc.nhom_ky_nang (nhom_id), 
	FOREIGN KEY(nguoi_tao_id) REFERENCES core.nguoi_dung (nguoi_dung_id)
);

CREATE INDEX ky_nang_nhom_idx ON danh_muc.ky_nang (nhom_id);

CREATE UNIQUE INDEX ky_nang_ten_chuan_uq ON danh_muc.ky_nang (lower(core.bo_dau(ten_chuan)));

CREATE INDEX ky_nang_ten_trgm_idx ON danh_muc.ky_nang USING gin (ten_chuan ext.gin_trgm_ops);

CREATE TABLE danh_muc.tham_so_he_thong (
	ma_tham_so TEXT NOT NULL, 
	gia_tri JSONB NOT NULL, 
	kieu_du_lieu TEXT NOT NULL, 
	mo_ta TEXT NOT NULL, 
	nhom_tham_so TEXT DEFAULT 'chung' NOT NULL, 
	nguoi_sua_id UUID, 
	ngay_cap_nhat TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (ma_tham_so), 
	CHECK (ma_tham_so ~ '^[a-z][a-z0-9_.]{2,60}$'), 
	CHECK (kieu_du_lieu IN ('so', 'chuoi', 'luan_ly', 'danh_sach', 'doi_tuong')), 
	FOREIGN KEY(nguoi_sua_id) REFERENCES core.nguoi_dung (nguoi_dung_id)
);

COMMENT ON TABLE danh_muc.tham_so_he_thong IS 'Tham số cấu hình: định dạng tệp, dung lượng tối đa, ngưỡng độ tin cậy, ngưỡng điểm...';

CREATE TABLE danh_muc.tu_dong_nghia (
	tu_dong_nghia_id UUID DEFAULT core.id_moi() NOT NULL, 
	ky_nang_id UUID NOT NULL, 
	tu_dong_nghia TEXT NOT NULL, 
	nguon TEXT DEFAULT 'quan_tri' NOT NULL, 
	ngay_tao TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (tu_dong_nghia_id), 
	CHECK (length(btrim(tu_dong_nghia)) > 0), 
	CHECK (nguon IN ('quan_tri', 'ai_de_xuat', 'phan_hoi_nguoi_dung')), 
	FOREIGN KEY(ky_nang_id) REFERENCES danh_muc.ky_nang (ky_nang_id) ON DELETE CASCADE
);

CREATE INDEX tu_dong_nghia_ky_nang_idx ON danh_muc.tu_dong_nghia (ky_nang_id);

CREATE UNIQUE INDEX tu_dong_nghia_uq ON danh_muc.tu_dong_nghia (lower(core.bo_dau(tu_dong_nghia)));

COMMENT ON COLUMN danh_muc.tu_dong_nghia.nguon IS 'Nguồn: quản trị viên nhập, AI đề xuất, hay chuyên viên báo sai kết quả';
