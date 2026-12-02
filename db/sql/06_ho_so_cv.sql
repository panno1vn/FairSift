-- ========================================================================
-- TỆP NÀY ĐƯỢC SINH RA TỰ ĐỘNG — KHÔNG SỬA TRỰC TIẾP.
--   Bảng, cột, ràng buộc, chỉ mục  ->  sửa ở db/models/*.py
--   Role, hàm, trigger, view, GRANT, RLS  ->  sửa ở db/ddl/*.sql
--   Sinh lại bằng:  python3 tools/build_sql.py
-- ========================================================================

-- =====================================================================
-- 06_ho_so_cv.sql — Tệp CV gốc và dữ liệu AI trích xuất (schema ho_so)
-- =====================================================================
SET search_path = core, danh_muc, ho_so, tuyen_dung, audit, public, ext;

CREATE TABLE ho_so.ho_so_cv (
	cv_id UUID DEFAULT core.id_moi() NOT NULL, 
	ung_vien_id UUID NOT NULL, 
	ten_tep TEXT NOT NULL, 
	khoa_luu_tru TEXT NOT NULL, 
	dinh_dang ho_so.e_dinh_dang_cv NOT NULL, 
	kich_thuoc_byte INTEGER NOT NULL, 
	ma_bam_tep BYTEA NOT NULL, 
	phien_ban SMALLINT DEFAULT 1 NOT NULL, 
	trang_thai_boc_tach ho_so.e_trang_thai_boc_tach DEFAULT 'cho_xu_ly' NOT NULL, 
	so_lan_thu SMALLINT DEFAULT 0 NOT NULL, 
	loi_gan_nhat TEXT, 
	ngay_tai_len TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	ngay_cap_nhat TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	ngay_xoa TIMESTAMP WITH TIME ZONE, 
	ngay_xoa_tep TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (cv_id), 
	CHECK (kich_thuoc_byte > 0 AND kich_thuoc_byte <= 5 * 1024 * 1024), 
	CHECK (octet_length(ma_bam_tep) = 32), 
	CHECK (phien_ban > 0), 
	CHECK (so_lan_thu BETWEEN 0 AND 3), 
	CONSTRAINT cv_that_bai_co_loi_ck CHECK (trang_thai_boc_tach <> 'that_bai' OR loi_gan_nhat IS NOT NULL), 
	FOREIGN KEY(ung_vien_id) REFERENCES core.ung_vien (ung_vien_id) ON DELETE CASCADE, 
	UNIQUE (khoa_luu_tru)
);

CREATE INDEX ho_so_cv_hang_doi_idx ON ho_so.ho_so_cv (trang_thai_boc_tach, ngay_tai_len) WHERE trang_thai_boc_tach IN ('cho_xu_ly', 'cho_xu_ly_lai');

CREATE UNIQUE INDEX ho_so_cv_ma_bam_uq ON ho_so.ho_so_cv (ung_vien_id, ma_bam_tep) WHERE ngay_xoa IS NULL;

CREATE UNIQUE INDEX ho_so_cv_phien_ban_uq ON ho_so.ho_so_cv (ung_vien_id, phien_ban) WHERE ngay_xoa IS NULL;

CREATE INDEX ho_so_cv_ung_vien_idx ON ho_so.ho_so_cv (ung_vien_id, phien_ban DESC) WHERE ngay_xoa IS NULL;

COMMENT ON COLUMN ho_so.ho_so_cv.khoa_luu_tru IS 'Khoá tệp trong kho lưu trữ; tệp chỉ tải được qua API có xác thực, kiểm RLS và ghi nhật ký truy cập, không public';

COMMENT ON COLUMN ho_so.ho_so_cv.ngay_xoa_tep IS 'Lúc xoá tệp gốc khỏi kho lưu trữ (hồ sơ hết hạn lưu, Luật Bảo vệ dữ liệu cá nhân 2025) — dòng giữ lại cho thống kê';

CREATE TABLE ho_so.thong_tin_trich_xuat (
	trich_xuat_id UUID DEFAULT core.id_moi() NOT NULL, 
	cv_id UUID NOT NULL, 
	phien_ban_mo_hinh_id UUID NOT NULL, 
	ho_ten_tren_cv TEXT, 
	email_lien_he core.d_email, 
	dien_thoai core.d_dien_thoai, 
	tom_tat TEXT, 
	do_tin_cay NUMERIC(4, 3) NOT NULL, 
	can_kiem_tra_tay BOOLEAN DEFAULT false NOT NULL, 
	ly_do_kiem_tra_tay TEXT, 
	du_lieu_tho JSONB DEFAULT '{}'::jsonb NOT NULL, 
	la_ban_moi_nhat BOOLEAN DEFAULT true NOT NULL, 
	ngay_trich_xuat TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	nguoi_sua_id UUID, 
	ngay_sua TIMESTAMP WITH TIME ZONE, 
	nguon_trich_xuat ho_so.e_nguon_trich_xuat DEFAULT 'ai_trich_xuat' NOT NULL, 
	sua_tu_id UUID, 
	PRIMARY KEY (trich_xuat_id), 
	CHECK (do_tin_cay BETWEEN 0 AND 1), 
	CONSTRAINT trich_xuat_kiem_tra_tay_ck CHECK (can_kiem_tra_tay = false OR ly_do_kiem_tra_tay IS NOT NULL), 
	CONSTRAINT trich_xuat_ban_sua_ck CHECK (nguon_trich_xuat = 'ai_trich_xuat' OR nguoi_sua_id IS NOT NULL), 
	FOREIGN KEY(cv_id) REFERENCES ho_so.ho_so_cv (cv_id) ON DELETE CASCADE, 
	FOREIGN KEY(phien_ban_mo_hinh_id) REFERENCES danh_muc.phien_ban_mo_hinh (phien_ban_id), 
	FOREIGN KEY(nguoi_sua_id) REFERENCES core.nguoi_dung (nguoi_dung_id), 
	FOREIGN KEY(sua_tu_id) REFERENCES ho_so.thong_tin_trich_xuat (trich_xuat_id) ON DELETE SET NULL
);

CREATE INDEX trich_xuat_cv_idx ON ho_so.thong_tin_trich_xuat (cv_id, ngay_trich_xuat DESC);

CREATE INDEX trich_xuat_du_lieu_tho_idx ON ho_so.thong_tin_trich_xuat USING gin (du_lieu_tho jsonb_path_ops);

CREATE INDEX trich_xuat_kiem_tra_tay_idx ON ho_so.thong_tin_trich_xuat (ngay_trich_xuat DESC) WHERE can_kiem_tra_tay;

CREATE UNIQUE INDEX trich_xuat_moi_nhat_uq ON ho_so.thong_tin_trich_xuat (cv_id) WHERE la_ban_moi_nhat;

CREATE INDEX trich_xuat_sua_tu_idx ON ho_so.thong_tin_trich_xuat (sua_tu_id) WHERE sua_tu_id IS NOT NULL;

COMMENT ON COLUMN ho_so.thong_tin_trich_xuat.do_tin_cay IS 'Độ tin cậy do mô hình tự đánh giá, thang 0 – 1';

COMMENT ON COLUMN ho_so.thong_tin_trich_xuat.du_lieu_tho IS 'Bản JSON thô mô hình trả về, giữ lại để đối chiếu khi có khiếu nại; bản người sửa thì là bản của AI với số năm / bậc học người khai đè lên, kèm khoá nguoi_sua';

COMMENT ON COLUMN ho_so.thong_tin_trich_xuat.nguon_trich_xuat IS 'Ai làm ra bản này: bộ trích, ứng viên tự sửa, hay chuyên viên bổ sung';

COMMENT ON COLUMN ho_so.thong_tin_trich_xuat.sua_tu_id IS 'Bản được sửa (bản AI đọc); NULL nếu là bản AI hoặc người nhập khi AI không đọc được CV';

CREATE TABLE ho_so.cv_ky_nang (
	cv_ky_nang_id UUID DEFAULT core.id_moi() NOT NULL, 
	trich_xuat_id UUID NOT NULL, 
	ky_nang_id UUID, 
	ten_tho TEXT NOT NULL, 
	muc_do ho_so.e_muc_do_ky_nang, 
	so_nam_su_dung NUMERIC(4, 1), 
	nguon_trich_xuat ho_so.e_nguon_trich_xuat DEFAULT 'ai_trich_xuat' NOT NULL, 
	do_khop_danh_muc tuyen_dung.d_ty_le, 
	ngay_tao TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (cv_ky_nang_id), 
	CHECK (so_nam_su_dung BETWEEN 0 AND 60), 
	CONSTRAINT cv_ky_nang_khop_ck CHECK ((ky_nang_id IS NULL AND do_khop_danh_muc IS NULL) OR (ky_nang_id IS NOT NULL AND do_khop_danh_muc IS NOT NULL)), 
	FOREIGN KEY(trich_xuat_id) REFERENCES ho_so.thong_tin_trich_xuat (trich_xuat_id) ON DELETE CASCADE, 
	FOREIGN KEY(ky_nang_id) REFERENCES danh_muc.ky_nang (ky_nang_id)
);

CREATE INDEX cv_ky_nang_chua_khop_idx ON ho_so.cv_ky_nang (ten_tho) WHERE ky_nang_id IS NULL;

CREATE INDEX cv_ky_nang_ky_nang_idx ON ho_so.cv_ky_nang (ky_nang_id);

CREATE UNIQUE INDEX cv_ky_nang_uq ON ho_so.cv_ky_nang (trich_xuat_id, ky_nang_id) WHERE ky_nang_id IS NOT NULL;

COMMENT ON COLUMN ho_so.cv_ky_nang.ten_tho IS 'Chuỗi đúng như trong CV, giữ lại cả khi chưa khớp được danh mục nào';

COMMENT ON COLUMN ho_so.cv_ky_nang.do_khop_danh_muc IS 'Độ chắc chắn của bước chuẩn hoá tên kỹ năng về danh mục';

CREATE TABLE ho_so.hoc_van (
	hoc_van_id UUID DEFAULT core.id_moi() NOT NULL, 
	trich_xuat_id UUID NOT NULL, 
	truong TEXT NOT NULL, 
	bac_id UUID, 
	bang_cap TEXT, 
	chuyen_nganh TEXT, 
	nam_tot_nghiep SMALLINT, 
	diem_trung_binh NUMERIC(4, 2), 
	thang_diem SMALLINT DEFAULT 10, 
	thu_tu SMALLINT DEFAULT 1 NOT NULL, 
	PRIMARY KEY (hoc_van_id), 
	CHECK (nam_tot_nghiep BETWEEN 1950 AND EXTRACT(YEAR FROM CURRENT_DATE)::int + 6), 
	CHECK (diem_trung_binh BETWEEN 0 AND 10), 
	CHECK (thang_diem IN (4, 10, 100)), 
	FOREIGN KEY(trich_xuat_id) REFERENCES ho_so.thong_tin_trich_xuat (trich_xuat_id) ON DELETE CASCADE, 
	FOREIGN KEY(bac_id) REFERENCES danh_muc.bac_hoc_van (bac_id)
);

CREATE INDEX hoc_van_trich_xuat_idx ON ho_so.hoc_van (trich_xuat_id);

CREATE TABLE ho_so.kinh_nghiem (
	kinh_nghiem_id UUID DEFAULT core.id_moi() NOT NULL, 
	trich_xuat_id UUID NOT NULL, 
	cong_ty TEXT NOT NULL, 
	chuc_danh TEXT NOT NULL, 
	tu_thang DATE NOT NULL, 
	den_thang DATE, 
	mo_ta_cong_viec TEXT, 
	so_thang INTEGER GENERATED ALWAYS AS (
                      CASE WHEN den_thang IS NULL THEN NULL
                           ELSE GREATEST(0,
                                  (EXTRACT(YEAR  FROM age(den_thang::timestamp, tu_thang::timestamp)) * 12
                                 + EXTRACT(MONTH FROM age(den_thang::timestamp, tu_thang::timestamp)))::int)
                      END
                  ) STORED, 
	thu_tu SMALLINT DEFAULT 1 NOT NULL, 
	PRIMARY KEY (kinh_nghiem_id), 
	CONSTRAINT kinh_nghiem_khoang_ck CHECK (den_thang IS NULL OR den_thang >= tu_thang), 
	FOREIGN KEY(trich_xuat_id) REFERENCES ho_so.thong_tin_trich_xuat (trich_xuat_id) ON DELETE CASCADE
);

CREATE INDEX kinh_nghiem_trich_xuat_idx ON ho_so.kinh_nghiem (trich_xuat_id);

COMMENT ON COLUMN ho_so.kinh_nghiem.den_thang IS 'NULL = đang làm';

CREATE TABLE ho_so.ngoai_ngu_cv (
	ngoai_ngu_cv_id UUID DEFAULT core.id_moi() NOT NULL, 
	trich_xuat_id UUID NOT NULL, 
	ngon_ngu_id UUID NOT NULL, 
	ten_chung_chi TEXT, 
	diem_chung_chi NUMERIC(6, 2), 
	muc_tu_khai SMALLINT, 
	ngay_cap DATE, 
	ngay_het_han DATE, 
	PRIMARY KEY (ngoai_ngu_cv_id), 
	CHECK (muc_tu_khai BETWEEN 1 AND 6), 
	UNIQUE (trich_xuat_id, ngon_ngu_id), 
	CONSTRAINT ngoai_ngu_co_du_lieu_ck CHECK (ten_chung_chi IS NOT NULL OR muc_tu_khai IS NOT NULL), 
	FOREIGN KEY(trich_xuat_id) REFERENCES ho_so.thong_tin_trich_xuat (trich_xuat_id) ON DELETE CASCADE, 
	FOREIGN KEY(ngon_ngu_id) REFERENCES danh_muc.ngon_ngu (ngon_ngu_id)
);

-- =====================================================================
-- 06_ham_ho_so.sql — Hàm của schema ho_so
-- =====================================================================

-- Tổng số tháng kinh nghiệm của một bản trích xuất, tính cả giai đoạn đang làm.
--
-- SECURITY DEFINER là bắt buộc: hàm này được gọi bên trong view
-- ho_so.v_ho_so_khuyet_danh. View đó chạy bằng quyền của chủ sở hữu, nhưng hàm
-- thì mặc định chạy bằng quyền của người GỌI. Nếu để mặc định thì dịch vụ AI —
-- role duy nhất bắt buộc phải đi qua view khuyết danh — sẽ bị từ chối ngay ở
-- bảng ho_so.kinh_nghiem, tức là view khuyết danh vô dụng với đúng đối tượng
-- mà nó sinh ra để phục vụ.
--
-- Hàm chỉ trả về MỘT con số tổng số tháng, không trả về tên công ty hay chức
-- danh, nên nâng quyền ở đây không làm lộ thêm thông tin nhân thân nào.
CREATE OR REPLACE FUNCTION ho_so.so_thang_kinh_nghiem(p_trich_xuat_id uuid)
RETURNS integer
LANGUAGE sql STABLE
SECURITY DEFINER
SET search_path = ho_so, pg_catalog
AS $$
  SELECT COALESCE(sum(
           GREATEST(0,
             (EXTRACT(YEAR  FROM age(COALESCE(kn.den_thang, CURRENT_DATE), kn.tu_thang)) * 12
            + EXTRACT(MONTH FROM age(COALESCE(kn.den_thang, CURRENT_DATE), kn.tu_thang)))::int)
         ), 0)::int
    FROM ho_so.kinh_nghiem kn
   WHERE kn.trich_xuat_id = p_trich_xuat_id
$$;
