-- ========================================================================
-- TỆP NÀY ĐƯỢC SINH RA TỰ ĐỘNG — KHÔNG SỬA TRỰC TIẾP.
--   Bảng, cột, ràng buộc, chỉ mục  ->  sửa ở db/models/*.py
--   Role, hàm, trigger, view, GRANT, RLS  ->  sửa ở db/ddl/*.sql
--   Sinh lại bằng:  python3 tools/build_sql.py
-- ========================================================================

-- =====================================================================
-- 08_phong_van.sql — Lịch phỏng vấn, đánh giá, quyết định tuyển dụng
-- =====================================================================
SET search_path = core, danh_muc, ho_so, tuyen_dung, audit, public, ext;

CREATE TABLE tuyen_dung.lich_phong_van (
	lich_id UUID DEFAULT core.id_moi() NOT NULL, 
	don_id UUID NOT NULL, 
	vong_phong_van SMALLINT DEFAULT 1 NOT NULL, 
	thoi_gian_bat_dau TIMESTAMP WITH TIME ZONE NOT NULL, 
	thoi_luong_phut SMALLINT DEFAULT 60 NOT NULL, 
	khoang_thoi_gian TSTZRANGE NOT NULL, 
	hinh_thuc tuyen_dung.e_hinh_thuc_phong_van NOT NULL, 
	dia_diem_hoac_link TEXT, 
	trang_thai tuyen_dung.e_trang_thai_lich DEFAULT 'da_len_lich' NOT NULL, 
	ghi_chu TEXT, 
	phan_hoi_ung_vien TEXT, 
	lan_moi SMALLINT DEFAULT 0 NOT NULL, 
	nguoi_tao_id UUID NOT NULL, 
	ngay_tao TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	ngay_cap_nhat TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (lich_id), 
	CHECK (vong_phong_van BETWEEN 1 AND 5), 
	CHECK (thoi_luong_phut BETWEEN 15 AND 480), 
	CHECK (length(phan_hoi_ung_vien) <= 1000), 
	CHECK (lan_moi >= 0), 
	CONSTRAINT lich_truc_tuyen_co_link_ck CHECK (hinh_thuc = 'dien_thoai' OR dia_diem_hoac_link IS NOT NULL), 
	FOREIGN KEY(don_id) REFERENCES tuyen_dung.don_ung_tuyen (don_id) ON DELETE CASCADE, 
	FOREIGN KEY(nguoi_tao_id) REFERENCES core.nguoi_dung (nguoi_dung_id)
);

CREATE INDEX lich_don_idx ON tuyen_dung.lich_phong_van (don_id);

CREATE INDEX lich_thoi_gian_idx ON tuyen_dung.lich_phong_van (thoi_gian_bat_dau) WHERE trang_thai NOT IN ('da_huy', 'hoan_thanh');

CREATE UNIQUE INDEX lich_vong_con_hieu_luc_uq ON tuyen_dung.lich_phong_van (don_id, vong_phong_van) WHERE trang_thai <> 'da_huy';

COMMENT ON COLUMN tuyen_dung.lich_phong_van.ghi_chu IS 'Lời nhắn gửi ứng viên, in trong thư mời (mang giấy tờ gì, hỏi ai ở lễ tân…)';

COMMENT ON COLUMN tuyen_dung.lich_phong_van.phan_hoi_ung_vien IS 'Lý do ứng viên xin đổi lịch, hoặc lời nhắn khi xác nhận';

COMMENT ON COLUMN tuyen_dung.lich_phong_van.lan_moi IS 'Số lần đã gửi thư mời — SEQUENCE của tệp .ics, để lịch Outlook / Google thay sự kiện cũ';

CREATE TABLE tuyen_dung.quyet_dinh_tuyen_dung (
	quyet_dinh_id UUID DEFAULT core.id_moi() NOT NULL, 
	don_id UUID NOT NULL, 
	nguoi_quyet_dinh_id UUID NOT NULL, 
	ket_qua tuyen_dung.e_ket_qua_tuyen_dung NOT NULL, 
	ly_do TEXT NOT NULL, 
	diem_ho_so tuyen_dung.d_diem, 
	diem_phong_van NUMERIC(4, 2), 
	muc_luong_de_xuat INTEGER, 
	ngay_du_kien_nhan_viec DATE, 
	ung_vien_phan_hoi TEXT, 
	ngay_quyet_dinh TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (quyet_dinh_id), 
	CHECK (length(btrim(ly_do)) >= 10), 
	CHECK (diem_phong_van BETWEEN 0 AND 10), 
	CHECK (muc_luong_de_xuat >= 0), 
	CHECK (ung_vien_phan_hoi IS NULL OR ung_vien_phan_hoi IN ('dong_y', 'tu_choi', 'chua_phan_hoi')), 
	CONSTRAINT quyet_dinh_luong_ck CHECK (ket_qua <> 'trung_tuyen' OR muc_luong_de_xuat IS NOT NULL), 
	UNIQUE (don_id), 
	FOREIGN KEY(don_id) REFERENCES tuyen_dung.don_ung_tuyen (don_id) ON DELETE CASCADE, 
	FOREIGN KEY(nguoi_quyet_dinh_id) REFERENCES core.nguoi_dung (nguoi_dung_id)
);

CREATE INDEX quyet_dinh_nguoi_qd_idx ON tuyen_dung.quyet_dinh_tuyen_dung (nguoi_quyet_dinh_id);

COMMENT ON COLUMN tuyen_dung.quyet_dinh_tuyen_dung.diem_ho_so IS 'Điểm hồ sơ tại thời điểm quyết định, chụp lại để đối chiếu';

CREATE TABLE tuyen_dung.nguoi_phong_van (
	lich_id UUID NOT NULL, 
	nguoi_dung_id UUID NOT NULL, 
	vai_tro_phong_van TEXT DEFAULT 'nguoi_phong_van' NOT NULL, 
	da_xac_nhan BOOLEAN DEFAULT false NOT NULL, 
	khoang_thoi_gian TSTZRANGE NOT NULL, 
	PRIMARY KEY (lich_id, nguoi_dung_id), 
	CHECK (vai_tro_phong_van IN ('chu_tri', 'nguoi_phong_van', 'quan_sat')), 
	EXCLUDE USING gist (nguoi_dung_id WITH =, khoang_thoi_gian WITH &&), 
	FOREIGN KEY(lich_id) REFERENCES tuyen_dung.lich_phong_van (lich_id) ON DELETE CASCADE, 
	FOREIGN KEY(nguoi_dung_id) REFERENCES core.nguoi_dung (nguoi_dung_id)
);

CREATE INDEX nguoi_pv_nguoi_dung_idx ON tuyen_dung.nguoi_phong_van (nguoi_dung_id);

COMMENT ON COLUMN tuyen_dung.nguoi_phong_van.khoang_thoi_gian IS 'Cùng khoảng thời gian với lịch, để chặn xếp trùng hai cuộc phỏng vấn';

CREATE TABLE tuyen_dung.danh_gia_phong_van (
	danh_gia_id UUID DEFAULT core.id_moi() NOT NULL, 
	lich_id UUID NOT NULL, 
	nguoi_danh_gia_id UUID NOT NULL, 
	diem_chuyen_mon SMALLINT NOT NULL, 
	diem_thai_do SMALLINT NOT NULL, 
	diem_giao_tiep SMALLINT, 
	nhan_xet TEXT NOT NULL, 
	de_xuat tuyen_dung.e_de_xuat_phong_van NOT NULL, 
	ngay_danh_gia TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (danh_gia_id), 
	CHECK (diem_chuyen_mon BETWEEN 1 AND 10), 
	CHECK (diem_thai_do BETWEEN 1 AND 10), 
	CHECK (diem_giao_tiep BETWEEN 1 AND 10), 
	CHECK (length(btrim(nhan_xet)) >= 10), 
	UNIQUE (lich_id, nguoi_danh_gia_id), 
	FOREIGN KEY(lich_id, nguoi_danh_gia_id) REFERENCES tuyen_dung.nguoi_phong_van (lich_id, nguoi_dung_id), 
	FOREIGN KEY(lich_id) REFERENCES tuyen_dung.lich_phong_van (lich_id) ON DELETE CASCADE, 
	FOREIGN KEY(nguoi_danh_gia_id) REFERENCES core.nguoi_dung (nguoi_dung_id)
);

CREATE INDEX danh_gia_lich_idx ON tuyen_dung.danh_gia_phong_van (lich_id);

-- =====================================================================
-- 08_binh_luan.sql — Bình luận cho ràng buộc của schema tuyen_dung
--
-- SQLAlchemy phát sinh được COMMENT ON TABLE và COMMENT ON COLUMN nhưng
-- không phát sinh được COMMENT ON CONSTRAINT, nên câu này giữ ở dạng SQL thuần.
-- =====================================================================

COMMENT ON CONSTRAINT nguoi_phong_van_nguoi_dung_id_khoang_thoi_gian_excl
  ON tuyen_dung.nguoi_phong_van IS
  'Chặn xếp trùng lịch: một người phỏng vấn không nhận hai cuộc giao nhau về thời gian';
