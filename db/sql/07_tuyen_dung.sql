-- ========================================================================
-- TỆP NÀY ĐƯỢC SINH RA TỰ ĐỘNG — KHÔNG SỬA TRỰC TIẾP.
--   Bảng, cột, ràng buộc, chỉ mục  ->  sửa ở db/models/*.py
--   Role, hàm, trigger, view, GRANT, RLS  ->  sửa ở db/ddl/*.sql
--   Sinh lại bằng:  python3 tools/build_sql.py
-- ========================================================================

-- =====================================================================
-- 07_tuyen_dung.sql — Vị trí, tiêu chí, đơn ứng tuyển, chấm điểm
-- =====================================================================
SET search_path = core, danh_muc, ho_so, tuyen_dung, audit, public, ext;

CREATE TABLE tuyen_dung.vi_tri_tuyen_dung (
	vi_tri_id UUID DEFAULT core.id_moi() NOT NULL, 
	ma_vi_tri TEXT NOT NULL, 
	tieu_de TEXT NOT NULL, 
	phong_ban_id UUID NOT NULL, 
	mo_ta_cong_viec TEXT NOT NULL, 
	yeu_cau TEXT, 
	quyen_loi TEXT, 
	so_luong_can_tuyen SMALLINT DEFAULT 1 NOT NULL, 
	muc_luong_tu INTEGER, 
	muc_luong_den INTEGER, 
	dia_diem TEXT, 
	nguoi_tao_id UUID NOT NULL, 
	nguoi_duyet_id UUID, 
	trang_thai tuyen_dung.e_trang_thai_vi_tri DEFAULT 'nhap' NOT NULL, 
	ly_do_tu_choi TEXT, 
	han_nop_ho_so DATE, 
	ngay_duyet TIMESTAMP WITH TIME ZONE, 
	ngay_dang TIMESTAMP WITH TIME ZONE, 
	ngay_tao TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	ngay_cap_nhat TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (vi_tri_id), 
	CHECK (length(btrim(tieu_de)) > 0), 
	CHECK (so_luong_can_tuyen > 0), 
	CHECK (muc_luong_tu >= 0), 
	CHECK (muc_luong_den >= 0), 
	CONSTRAINT vi_tri_luong_ck CHECK (muc_luong_tu IS NULL OR muc_luong_den IS NULL OR muc_luong_den >= muc_luong_tu), 
	CONSTRAINT vi_tri_da_duyet_ck CHECK (trang_thai <> 'dang_dang' OR (nguoi_duyet_id IS NOT NULL AND ngay_duyet IS NOT NULL AND ngay_dang IS NOT NULL)), 
	CONSTRAINT vi_tri_tu_choi_ck CHECK (trang_thai <> 'bi_tu_choi' OR ly_do_tu_choi IS NOT NULL), 
	UNIQUE (ma_vi_tri), 
	FOREIGN KEY(phong_ban_id) REFERENCES core.phong_ban (phong_ban_id), 
	FOREIGN KEY(nguoi_tao_id) REFERENCES core.nguoi_dung (nguoi_dung_id), 
	FOREIGN KEY(nguoi_duyet_id) REFERENCES core.nguoi_dung (nguoi_dung_id)
);

CREATE INDEX vi_tri_dang_dang_idx ON tuyen_dung.vi_tri_tuyen_dung (ngay_dang DESC) WHERE trang_thai = 'dang_dang';

CREATE INDEX vi_tri_nguoi_tao_idx ON tuyen_dung.vi_tri_tuyen_dung (nguoi_tao_id);

CREATE INDEX vi_tri_phong_ban_idx ON tuyen_dung.vi_tri_tuyen_dung (phong_ban_id, trang_thai);

CREATE TABLE tuyen_dung.lo_nhap_cv (
	lo_id UUID DEFAULT core.id_moi() NOT NULL, 
	vi_tri_id UUID NOT NULL, 
	nguon_ung_tuyen tuyen_dung.e_nguon_ung_tuyen NOT NULL, 
	nguoi_nhap_id UUID NOT NULL, 
	so_tep SMALLINT NOT NULL, 
	ghi_chu TEXT, 
	ngay_tao TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (lo_id), 
	CHECK (so_tep BETWEEN 1 AND 50), 
	FOREIGN KEY(vi_tri_id) REFERENCES tuyen_dung.vi_tri_tuyen_dung (vi_tri_id), 
	FOREIGN KEY(nguoi_nhap_id) REFERENCES core.nguoi_dung (nguoi_dung_id)
);

CREATE INDEX lo_nhap_vi_tri_idx ON tuyen_dung.lo_nhap_cv (vi_tri_id, ngay_tao DESC);

CREATE TABLE tuyen_dung.tieu_chi_sang_loc (
	tieu_chi_id UUID DEFAULT core.id_moi() NOT NULL, 
	vi_tri_id UUID NOT NULL, 
	loai_tieu_chi tuyen_dung.e_loai_tieu_chi NOT NULL, 
	ky_nang_id UUID, 
	ngon_ngu_id UUID, 
	bac_id UUID, 
	muc_yeu_cau NUMERIC(6, 2), 
	mo_ta TEXT, 
	bat_buoc BOOLEAN DEFAULT false NOT NULL, 
	trong_so tuyen_dung.d_ty_le NOT NULL, 
	ngay_tao TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (tieu_chi_id), 
	CONSTRAINT tieu_chi_tham_chieu_ck CHECK ((loai_tieu_chi = 'ky_nang'    AND ky_nang_id IS NOT NULL AND ngon_ngu_id IS NULL AND bac_id IS NULL) OR (loai_tieu_chi = 'ngoai_ngu'  AND ngon_ngu_id IS NOT NULL AND ky_nang_id IS NULL AND bac_id IS NULL) OR (loai_tieu_chi = 'hoc_van'    AND bac_id IS NOT NULL AND ky_nang_id IS NULL AND ngon_ngu_id IS NULL) OR (loai_tieu_chi = 'kinh_nghiem' AND ky_nang_id IS NULL AND ngon_ngu_id IS NULL AND bac_id IS NULL AND muc_yeu_cau IS NOT NULL)), 
	FOREIGN KEY(vi_tri_id) REFERENCES tuyen_dung.vi_tri_tuyen_dung (vi_tri_id) ON DELETE CASCADE, 
	FOREIGN KEY(ky_nang_id) REFERENCES danh_muc.ky_nang (ky_nang_id), 
	FOREIGN KEY(ngon_ngu_id) REFERENCES danh_muc.ngon_ngu (ngon_ngu_id), 
	FOREIGN KEY(bac_id) REFERENCES danh_muc.bac_hoc_van (bac_id)
);

CREATE UNIQUE INDEX tieu_chi_ky_nang_uq ON tuyen_dung.tieu_chi_sang_loc (vi_tri_id, ky_nang_id) WHERE ky_nang_id IS NOT NULL;

CREATE INDEX tieu_chi_vi_tri_idx ON tuyen_dung.tieu_chi_sang_loc (vi_tri_id);

COMMENT ON COLUMN tuyen_dung.tieu_chi_sang_loc.muc_yeu_cau IS 'Mức yêu cầu: số năm kinh nghiệm, bậc ngoại ngữ, mức thành thạo...';

COMMENT ON COLUMN tuyen_dung.tieu_chi_sang_loc.trong_so IS 'Trọng số 0-1; tổng trọng số của một vị trí phải bằng 1 (kiểm tra bằng constraint trigger)';

CREATE TABLE tuyen_dung.don_ung_tuyen (
	don_id UUID DEFAULT core.id_moi() NOT NULL, 
	vi_tri_id UUID NOT NULL, 
	ung_vien_id UUID NOT NULL, 
	cv_id UUID NOT NULL, 
	trang_thai tuyen_dung.e_trang_thai_don DEFAULT 'moi_nop' NOT NULL, 
	thu_tuyen TEXT, 
	ghi_chu TEXT, 
	nguoi_phu_trach_id UUID, 
	nguon_ung_tuyen tuyen_dung.e_nguon_ung_tuyen DEFAULT 'trang_cong_ty' NOT NULL, 
	nguoi_nhap_id UUID, 
	ngay_vao_phong_van TIMESTAMP WITH TIME ZONE, 
	ngay_nop TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	ngay_cap_nhat TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (don_id), 
	FOREIGN KEY(vi_tri_id) REFERENCES tuyen_dung.vi_tri_tuyen_dung (vi_tri_id), 
	FOREIGN KEY(ung_vien_id) REFERENCES core.ung_vien (ung_vien_id), 
	FOREIGN KEY(cv_id) REFERENCES ho_so.ho_so_cv (cv_id), 
	FOREIGN KEY(nguoi_phu_trach_id) REFERENCES core.nguoi_dung (nguoi_dung_id), 
	FOREIGN KEY(nguoi_nhap_id) REFERENCES core.nguoi_dung (nguoi_dung_id)
);

CREATE INDEX don_cv_idx ON tuyen_dung.don_ung_tuyen (cv_id);

CREATE UNIQUE INDEX don_dang_xu_ly_uq ON tuyen_dung.don_ung_tuyen (vi_tri_id, ung_vien_id) WHERE trang_thai NOT IN ('khong_trung_tuyen', 'ung_vien_tu_choi', 'rut_ho_so', 'khong_phan_hoi');

CREATE INDEX don_phu_trach_idx ON tuyen_dung.don_ung_tuyen (nguoi_phu_trach_id) WHERE nguoi_phu_trach_id IS NOT NULL;

CREATE INDEX don_ung_vien_idx ON tuyen_dung.don_ung_tuyen (ung_vien_id, ngay_nop DESC);

CREATE INDEX don_vi_tri_idx ON tuyen_dung.don_ung_tuyen (vi_tri_id, trang_thai);

COMMENT ON COLUMN tuyen_dung.don_ung_tuyen.thu_tuyen IS 'Thư giới thiệu ứng viên tự viết';

COMMENT ON COLUMN tuyen_dung.don_ung_tuyen.ghi_chu IS 'Ghi chú nội bộ của chuyên viên tuyển dụng';

COMMENT ON COLUMN tuyen_dung.don_ung_tuyen.nguon_ung_tuyen IS 'Kênh đưa ứng viên tới: link ?nguon= trên tin đăng ở TopCV, LinkedIn…';

COMMENT ON COLUMN tuyen_dung.don_ung_tuyen.nguoi_nhap_id IS 'Chuyên viên nhập hộ (lô nhập CV); NULL = ứng viên tự nộp';

COMMENT ON COLUMN tuyen_dung.don_ung_tuyen.ngay_vao_phong_van IS 'Lần đầu đơn vào vòng phỏng vấn — mốc của phễu tuyển dụng, giữ lại cả khi đơn bị loại sau đó (0012)';

CREATE TABLE tuyen_dung.dong_lo_nhap (
	dong_id UUID DEFAULT core.id_moi() NOT NULL, 
	lo_id UUID NOT NULL, 
	thu_tu SMALLINT NOT NULL, 
	ten_tep TEXT NOT NULL, 
	khoa_luu_tru TEXT NOT NULL, 
	dinh_dang ho_so.e_dinh_dang_cv NOT NULL, 
	kich_thuoc_byte INTEGER NOT NULL, 
	ma_bam_tep BYTEA NOT NULL, 
	trang_thai tuyen_dung.e_trang_thai_dong_nhap DEFAULT 'cho_doc' NOT NULL, 
	so_lan_thu SMALLINT DEFAULT 0 NOT NULL, 
	ho_ten_doc_duoc TEXT, 
	email_doc_duoc core.d_email, 
	sdt_doc_duoc core.d_dien_thoai, 
	loi TEXT, 
	ung_vien_id UUID, 
	cv_id UUID, 
	don_id UUID, 
	nguoi_xac_nhan_id UUID, 
	ngay_xac_nhan TIMESTAMP WITH TIME ZONE, 
	ngay_xoa_tep TIMESTAMP WITH TIME ZONE, 
	ngay_tao TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	ngay_cap_nhat TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (dong_id), 
	UNIQUE (lo_id, thu_tu), 
	CHECK (kich_thuoc_byte > 0 AND kich_thuoc_byte <= 5 * 1024 * 1024), 
	CHECK (octet_length(ma_bam_tep) = 32), 
	CHECK (so_lan_thu BETWEEN 0 AND 3), 
	CONSTRAINT dong_lo_nhap_da_nhap_ck CHECK (trang_thai <> 'da_nhap' OR (ung_vien_id IS NOT NULL AND cv_id IS NOT NULL AND don_id IS NOT NULL)), 
	CONSTRAINT dong_lo_nhap_da_co_don_ck CHECK (trang_thai <> 'da_co_don' OR (ung_vien_id IS NOT NULL AND don_id IS NOT NULL)), 
	CONSTRAINT dong_lo_nhap_co_ly_do_ck CHECK (trang_thai NOT IN ('loi_doc', 'bo_qua') OR loi IS NOT NULL), 
	FOREIGN KEY(lo_id) REFERENCES tuyen_dung.lo_nhap_cv (lo_id) ON DELETE CASCADE, 
	UNIQUE (khoa_luu_tru), 
	FOREIGN KEY(ung_vien_id) REFERENCES core.ung_vien (ung_vien_id), 
	FOREIGN KEY(cv_id) REFERENCES ho_so.ho_so_cv (cv_id), 
	FOREIGN KEY(don_id) REFERENCES tuyen_dung.don_ung_tuyen (don_id), 
	FOREIGN KEY(nguoi_xac_nhan_id) REFERENCES core.nguoi_dung (nguoi_dung_id)
);

CREATE INDEX dong_lo_nhap_hang_doi_idx ON tuyen_dung.dong_lo_nhap (ngay_tao) WHERE trang_thai = 'cho_doc';

COMMENT ON COLUMN tuyen_dung.dong_lo_nhap.loi IS 'Lý do đọc lỗi / bỏ qua';

COMMENT ON COLUMN tuyen_dung.dong_lo_nhap.ngay_xoa_tep IS 'Lúc worker xoá tệp của dòng không thành CV (hết hạn giữ tệp lô nhập, 0017) và gỡ liên hệ đọc được';

CREATE TABLE tuyen_dung.ket_qua_cham_diem (
	cham_diem_id UUID DEFAULT core.id_moi() NOT NULL, 
	don_id UUID NOT NULL, 
	trich_xuat_id UUID NOT NULL, 
	phien_ban_cham SMALLINT DEFAULT 1 NOT NULL, 
	nguon_cham TEXT DEFAULT 'cong_thuc' NOT NULL, 
	dat_tieu_chi_bat_buoc BOOLEAN DEFAULT true NOT NULL, 
	ly_do_khong_dat TEXT[] DEFAULT '{}' NOT NULL, 
	diem_ky_nang tuyen_dung.d_diem NOT NULL, 
	diem_kinh_nghiem tuyen_dung.d_diem NOT NULL, 
	diem_hoc_van tuyen_dung.d_diem NOT NULL, 
	diem_ngoai_ngu tuyen_dung.d_diem NOT NULL, 
	diem_tong tuyen_dung.d_diem NOT NULL, 
	trong_so_da_dung JSONB NOT NULL, 
	thu_hang INTEGER, 
	giai_thich TEXT NOT NULL, 
	phien_ban_mo_hinh_id UUID NOT NULL, 
	thoi_gian_xu_ly_ms INTEGER, 
	la_ban_moi_nhat BOOLEAN DEFAULT true NOT NULL, 
	ngay_cham TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (cham_diem_id), 
	CHECK (phien_ban_cham > 0), 
	CHECK (thu_hang IS NULL OR thu_hang > 0), 
	CHECK (thoi_gian_xu_ly_ms >= 0), 
	CONSTRAINT cham_diem_ly_do_ck CHECK (dat_tieu_chi_bat_buoc OR cardinality(ly_do_khong_dat) > 0), 
	CHECK (nguon_cham IN ('cong_thuc', 'mo_hinh')), 
	UNIQUE (don_id, nguon_cham, phien_ban_cham), 
	FOREIGN KEY(don_id) REFERENCES tuyen_dung.don_ung_tuyen (don_id) ON DELETE CASCADE, 
	FOREIGN KEY(trich_xuat_id) REFERENCES ho_so.thong_tin_trich_xuat (trich_xuat_id), 
	FOREIGN KEY(phien_ban_mo_hinh_id) REFERENCES danh_muc.phien_ban_mo_hinh (phien_ban_id)
);

CREATE UNIQUE INDEX cham_diem_moi_nhat_uq ON tuyen_dung.ket_qua_cham_diem (don_id, nguon_cham) WHERE la_ban_moi_nhat;

CREATE INDEX cham_diem_xep_hang_idx ON tuyen_dung.ket_qua_cham_diem (don_id, nguon_cham, diem_tong DESC) WHERE la_ban_moi_nhat;

COMMENT ON COLUMN tuyen_dung.ket_qua_cham_diem.nguon_cham IS '''cong_thuc'' = công thức trọng số (đối chứng); ''mo_hinh'' = mô hình xếp hạng đã huấn luyện';

COMMENT ON COLUMN tuyen_dung.ket_qua_cham_diem.ly_do_khong_dat IS 'Lý do không đạt tiêu chí bắt buộc. Hồ sơ vẫn giữ trong danh sách, hệ thống không tự loại';

COMMENT ON COLUMN tuyen_dung.ket_qua_cham_diem.trong_so_da_dung IS 'Trọng số thực tế đã dùng, chụp lại tại thời điểm chấm để tái lập kết quả. Với nguon_cham = ''mo_hinh'' đây là trọng số đưa vào mô hình dưới dạng đặc trưng';

CREATE TABLE tuyen_dung.chi_tiet_diem_ky_nang (
	chi_tiet_id UUID DEFAULT core.id_moi() NOT NULL, 
	cham_diem_id UUID NOT NULL, 
	tieu_chi_id UUID, 
	ky_nang_id UUID, 
	cach_khop TEXT NOT NULL, 
	muc_khop tuyen_dung.d_ty_le NOT NULL, 
	diem_dong_gop tuyen_dung.d_diem NOT NULL, 
	ghi_chu TEXT, 
	PRIMARY KEY (chi_tiet_id), 
	CHECK (cach_khop IN ('ten_chuan', 'tu_dong_nghia', 'ngu_nghia', 'khong_khop')), 
	UNIQUE (cham_diem_id, tieu_chi_id), 
	FOREIGN KEY(cham_diem_id) REFERENCES tuyen_dung.ket_qua_cham_diem (cham_diem_id) ON DELETE CASCADE, 
	FOREIGN KEY(tieu_chi_id) REFERENCES tuyen_dung.tieu_chi_sang_loc (tieu_chi_id) ON DELETE SET NULL, 
	FOREIGN KEY(ky_nang_id) REFERENCES danh_muc.ky_nang (ky_nang_id)
);

CREATE INDEX chi_tiet_diem_cham_idx ON tuyen_dung.chi_tiet_diem_ky_nang (cham_diem_id);

CREATE INDEX chi_tiet_diem_thieu_idx ON tuyen_dung.chi_tiet_diem_ky_nang (cham_diem_id) WHERE cach_khop = 'khong_khop';

CREATE TABLE tuyen_dung.phan_hoi_ket_qua (
	phan_hoi_id UUID DEFAULT core.id_moi() NOT NULL, 
	cham_diem_id UUID NOT NULL, 
	nguoi_bao_id UUID NOT NULL, 
	loai_loi TEXT NOT NULL, 
	mo_ta TEXT NOT NULL, 
	da_xu_ly BOOLEAN DEFAULT false NOT NULL, 
	nguoi_xu_ly_id UUID, 
	ket_qua_xu_ly TEXT, 
	ngay_bao TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	ngay_xu_ly TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (phan_hoi_id), 
	CHECK (loai_loi IN ('trich_xuat_sai', 'thieu_ky_nang', 'khop_sai_ky_nang', 'diem_khong_hop_ly', 'khac')), 
	FOREIGN KEY(cham_diem_id) REFERENCES tuyen_dung.ket_qua_cham_diem (cham_diem_id) ON DELETE CASCADE, 
	FOREIGN KEY(nguoi_bao_id) REFERENCES core.nguoi_dung (nguoi_dung_id), 
	FOREIGN KEY(nguoi_xu_ly_id) REFERENCES core.nguoi_dung (nguoi_dung_id)
);

CREATE INDEX phan_hoi_chua_xu_ly_idx ON tuyen_dung.phan_hoi_ket_qua (ngay_bao DESC) WHERE da_xu_ly = false;
