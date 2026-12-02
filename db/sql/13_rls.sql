-- ========================================================================
-- TỆP NÀY ĐƯỢC SINH RA TỰ ĐỘNG — KHÔNG SỬA TRỰC TIẾP.
--   Bảng, cột, ràng buộc, chỉ mục  ->  sửa ở db/models/*.py
--   Role, hàm, trigger, view, GRANT, RLS  ->  sửa ở db/ddl/*.sql
--   Sinh lại bằng:  python3 tools/build_sql.py
-- ========================================================================

-- =====================================================================
-- 13_rls.sql — Row Level Security: lọc theo DÒNG, không chỉ theo bảng
--
-- GRANT ở tệp 12 trả lời câu hỏi "role này được đụng vào bảng nào".
-- RLS ở tệp này trả lời câu hỏi "trong bảng đó, được nhìn thấy những DÒNG nào".
-- Hai lớp cộng lại: ứng viên A có quyền SELECT trên bảng đơn ứng tuyển, nhưng
-- câu SELECT của A chỉ trả về đơn của chính A — kể cả khi ứng dụng viết sai câu lệnh.
--
-- Ghi chú: dis_owner là chủ bảng nên mặc định KHÔNG bị RLS chặn; các job migrate
-- và sao lưu chạy bằng role đó. Ứng dụng thì luôn chạy bằng role nghiệp vụ.
-- =====================================================================
SET search_path = core, danh_muc, ho_so, tuyen_dung, audit, public, ext;

-- ===================================================================
-- Hàm hỗ trợ (SECURITY DEFINER để tránh đệ quy giữa các chính sách RLS)
-- ===================================================================
-- Tạo bằng dis_owner: tệp này chạy bằng superuser, mà hàm SECURITY DEFINER chạy với quyền của CHỦ
-- hàm — để superuser làm chủ thì hàm chạy toàn quyền. dis_owner là chủ các bảng nên vẫn đọc được mọi
-- dòng (chủ bảng không bị RLS chặn), không hơn.
-- Hiệu năng: phạm vi phòng ban tính một lần bằng core.pham_vi_mang() rồi so "= ANY" (0008).
SET ROLE dis_owner;

-- Phòng ban này có nằm trong phạm vi của người dùng hiện tại không?
-- Không gán phạm vi nào = vai trò toàn hệ thống = thấy tất cả.
CREATE OR REPLACE FUNCTION core.trong_pham_vi(p_phong_ban_id uuid)
RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = core, pg_catalog
AS $$
  SELECT s.pv IS NULL OR p_phong_ban_id = ANY (s.pv) FROM (SELECT core.pham_vi_mang() AS pv) s
$$;

-- Người dùng hiện tại có được xem hồ sơ của ứng viên này không?
-- Được, nếu ứng viên đã nộp đơn vào một vị trí thuộc phạm vi của họ.
CREATE OR REPLACE FUNCTION core.co_the_xem_ung_vien(p_ung_vien_id uuid)
RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = core, tuyen_dung, pg_catalog
AS $$
  SELECT EXISTS (
    SELECT 1
      FROM tuyen_dung.don_ung_tuyen d
      JOIN tuyen_dung.vi_tri_tuyen_dung vt ON vt.vi_tri_id = d.vi_tri_id
     WHERE d.ung_vien_id = p_ung_vien_id
       AND (s.pv IS NULL OR vt.phong_ban_id = ANY (s.pv)))
    FROM (SELECT core.pham_vi_mang() AS pv) s
$$;

-- Tương tự, nhưng tính theo tệp CV.
CREATE OR REPLACE FUNCTION core.co_the_xem_cv(p_cv_id uuid)
RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = core, tuyen_dung, pg_catalog
AS $$
  SELECT EXISTS (
    SELECT 1
      FROM tuyen_dung.don_ung_tuyen d
      JOIN tuyen_dung.vi_tri_tuyen_dung vt ON vt.vi_tri_id = d.vi_tri_id
     WHERE d.cv_id = p_cv_id
       AND (s.pv IS NULL OR vt.phong_ban_id = ANY (s.pv)))
    FROM (SELECT core.pham_vi_mang() AS pv) s
$$;

-- Tệp CV này có phải của ứng viên đang đăng nhập không?
CREATE OR REPLACE FUNCTION core.cv_cua_toi(p_cv_id uuid)
RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = core, ho_so, pg_catalog
AS $$
  SELECT EXISTS (SELECT 1 FROM ho_so.ho_so_cv cv
                  WHERE cv.cv_id = p_cv_id
                    AND cv.ung_vien_id = core.ung_vien_hien_tai())
$$;

-- Bản trích xuất này thuộc CV của ứng viên đang đăng nhập?
CREATE OR REPLACE FUNCTION core.trich_xuat_cua_toi(p_trich_xuat_id uuid)
RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = core, ho_so, pg_catalog
AS $$
  SELECT EXISTS (SELECT 1
                   FROM ho_so.thong_tin_trich_xuat tx
                   JOIN ho_so.ho_so_cv cv ON cv.cv_id = tx.cv_id
                  WHERE tx.trich_xuat_id = p_trich_xuat_id
                    AND cv.ung_vien_id = core.ung_vien_hien_tai())
$$;

CREATE OR REPLACE FUNCTION core.trich_xuat_trong_pham_vi(p_trich_xuat_id uuid)
RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = core, ho_so, pg_catalog
AS $$
  SELECT EXISTS (SELECT 1 FROM ho_so.thong_tin_trich_xuat tx
                  WHERE tx.trich_xuat_id = p_trich_xuat_id
                    AND core.co_the_xem_cv(tx.cv_id))
$$;

-- Đơn ứng tuyển: của tôi (ứng viên) hay thuộc phạm vi của tôi (nội bộ)?
CREATE OR REPLACE FUNCTION core.don_cua_toi(p_don_id uuid)
RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = core, tuyen_dung, pg_catalog
AS $$
  SELECT EXISTS (SELECT 1 FROM tuyen_dung.don_ung_tuyen d
                  WHERE d.don_id = p_don_id
                    AND d.ung_vien_id = core.ung_vien_hien_tai())
$$;

CREATE OR REPLACE FUNCTION core.don_trong_pham_vi(p_don_id uuid)
RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = core, tuyen_dung, pg_catalog
AS $$
  SELECT EXISTS (SELECT 1
                   FROM tuyen_dung.don_ung_tuyen d
                   JOIN tuyen_dung.vi_tri_tuyen_dung vt ON vt.vi_tri_id = d.vi_tri_id
                  WHERE d.don_id = p_don_id
                    AND (s.pv IS NULL OR vt.phong_ban_id = ANY (s.pv)))
    FROM (SELECT core.pham_vi_mang() AS pv) s
$$;

-- Lô nhập CV này có thuộc tin trong phạm vi của người dùng hiện tại không? (0010)
CREATE OR REPLACE FUNCTION core.lo_nhap_trong_pham_vi(p_lo_id uuid)
RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = core, tuyen_dung, pg_catalog
AS $$
  SELECT EXISTS (SELECT 1
                   FROM tuyen_dung.lo_nhap_cv lo
                   JOIN tuyen_dung.vi_tri_tuyen_dung vt ON vt.vi_tri_id = lo.vi_tri_id
                  WHERE lo.lo_id = p_lo_id
                    AND (s.pv IS NULL OR vt.phong_ban_id = ANY (s.pv)))
    FROM (SELECT core.pham_vi_mang() AS pv) s
$$;

RESET ROLE;

-- Tạo SAU lệnh thu hồi đồng loạt ở 12_phan_quyen.sql nên phải tự thu quyền PUBLIC (0010): hàm SECURITY DEFINER,
-- và với người không có danh tính (dis_khach) phạm vi rỗng bị hiểu là "toàn hệ thống".
REVOKE ALL ON FUNCTION
    core.trong_pham_vi(uuid), core.co_the_xem_ung_vien(uuid), core.co_the_xem_cv(uuid),
    core.cv_cua_toi(uuid), core.trich_xuat_cua_toi(uuid), core.trich_xuat_trong_pham_vi(uuid),
    core.don_cua_toi(uuid), core.don_trong_pham_vi(uuid), core.lo_nhap_trong_pham_vi(uuid)
  FROM PUBLIC;
GRANT EXECUTE ON FUNCTION
    core.trong_pham_vi(uuid), core.co_the_xem_ung_vien(uuid), core.co_the_xem_cv(uuid),
    core.cv_cua_toi(uuid), core.trich_xuat_cua_toi(uuid), core.trich_xuat_trong_pham_vi(uuid),
    core.don_cua_toi(uuid), core.don_trong_pham_vi(uuid)
  TO dis_ung_vien, dis_tuyen_dung, dis_truong_bo_phan, dis_quan_tri, dis_dich_vu_ai, dis_bao_cao;
GRANT EXECUTE ON FUNCTION core.lo_nhap_trong_pham_vi(uuid) TO dis_tuyen_dung, dis_truong_bo_phan;

-- ===================================================================
-- Bật RLS
-- ===================================================================
ALTER TABLE core.nguoi_dung        ENABLE ROW LEVEL SECURITY;
ALTER TABLE core.ung_vien          ENABLE ROW LEVEL SECURITY;
ALTER TABLE core.thong_bao         ENABLE ROW LEVEL SECURITY;
ALTER TABLE core.phien_dang_nhap   ENABLE ROW LEVEL SECURITY;
ALTER TABLE ho_so.ho_so_cv         ENABLE ROW LEVEL SECURITY;
ALTER TABLE ho_so.thong_tin_trich_xuat ENABLE ROW LEVEL SECURITY;
ALTER TABLE ho_so.hoc_van          ENABLE ROW LEVEL SECURITY;
ALTER TABLE ho_so.kinh_nghiem      ENABLE ROW LEVEL SECURITY;
ALTER TABLE ho_so.cv_ky_nang       ENABLE ROW LEVEL SECURITY;
ALTER TABLE ho_so.ngoai_ngu_cv     ENABLE ROW LEVEL SECURITY;
ALTER TABLE tuyen_dung.vi_tri_tuyen_dung ENABLE ROW LEVEL SECURITY;
ALTER TABLE tuyen_dung.tieu_chi_sang_loc ENABLE ROW LEVEL SECURITY;
ALTER TABLE tuyen_dung.don_ung_tuyen     ENABLE ROW LEVEL SECURITY;
ALTER TABLE tuyen_dung.ket_qua_cham_diem ENABLE ROW LEVEL SECURITY;
ALTER TABLE tuyen_dung.chi_tiet_diem_ky_nang ENABLE ROW LEVEL SECURITY;
ALTER TABLE tuyen_dung.lich_phong_van    ENABLE ROW LEVEL SECURITY;
ALTER TABLE tuyen_dung.nguoi_phong_van   ENABLE ROW LEVEL SECURITY;
ALTER TABLE tuyen_dung.danh_gia_phong_van ENABLE ROW LEVEL SECURITY;
ALTER TABLE tuyen_dung.quyet_dinh_tuyen_dung ENABLE ROW LEVEL SECURITY;
ALTER TABLE core.thu_cho_gui       ENABLE ROW LEVEL SECURITY;
ALTER TABLE core.ma_xac_thuc       ENABLE ROW LEVEL SECURITY;   -- không chính sách nào: chỉ hàm SECURITY DEFINER đọc
ALTER TABLE tuyen_dung.lo_nhap_cv        ENABLE ROW LEVEL SECURITY;
ALTER TABLE tuyen_dung.dong_lo_nhap      ENABLE ROW LEVEL SECURITY;

-- ===================================================================
-- core.nguoi_dung
-- ===================================================================
-- Ai cũng đọc và sửa được hồ sơ của chính mình.
CREATE POLICY nd_ban_than ON core.nguoi_dung
  FOR ALL TO dis_ung_vien, dis_tuyen_dung, dis_truong_bo_phan
  USING (nguoi_dung_id = core.nguoi_dung_hien_tai())
  WITH CHECK (nguoi_dung_id = core.nguoi_dung_hien_tai());

-- Nội bộ xem được ứng viên đã nộp vào vị trí thuộc phạm vi của mình,
-- và xem được đồng nghiệp cùng phòng ban.
CREATE POLICY nd_noi_bo_xem ON core.nguoi_dung
  FOR SELECT TO dis_tuyen_dung, dis_truong_bo_phan
  USING (core.trong_pham_vi(phong_ban_id)
         OR EXISTS (SELECT 1 FROM core.ung_vien uv
                     WHERE uv.nguoi_dung_id = nguoi_dung.nguoi_dung_id
                       AND core.co_the_xem_ung_vien(uv.ung_vien_id)));

-- Quản trị viên quản lý toàn bộ tài khoản.
CREATE POLICY nd_quan_tri ON core.nguoi_dung
  FOR ALL TO dis_quan_tri USING (true) WITH CHECK (true);

-- ===================================================================
-- core.ung_vien
-- ===================================================================
CREATE POLICY uv_ban_than ON core.ung_vien
  FOR ALL TO dis_ung_vien
  USING (nguoi_dung_id = core.nguoi_dung_hien_tai())
  WITH CHECK (nguoi_dung_id = core.nguoi_dung_hien_tai());

CREATE POLICY uv_noi_bo ON core.ung_vien
  FOR SELECT TO dis_tuyen_dung, dis_truong_bo_phan
  USING (core.co_the_xem_ung_vien(ung_vien_id));

CREATE POLICY uv_quan_tri ON core.ung_vien
  FOR SELECT TO dis_quan_tri USING (true);

-- ===================================================================
-- core.thong_bao, core.phien_dang_nhap — chỉ của chính mình
-- ===================================================================
CREATE POLICY tb_cua_toi ON core.thong_bao
  FOR ALL TO dis_ung_vien, dis_tuyen_dung, dis_truong_bo_phan
  USING (nguoi_dung_id = core.nguoi_dung_hien_tai())
  WITH CHECK (true);   -- gửi thông báo cho người khác thì được, đọc thì không

CREATE POLICY tb_he_thong ON core.thong_bao
  FOR ALL TO dis_quan_tri, dis_dich_vu_ai USING (true) WITH CHECK (true);

CREATE POLICY phien_cua_toi ON core.phien_dang_nhap
  FOR ALL TO dis_ung_vien, dis_tuyen_dung, dis_truong_bo_phan
  USING (nguoi_dung_id = core.nguoi_dung_hien_tai())
  WITH CHECK (nguoi_dung_id = core.nguoi_dung_hien_tai());

CREATE POLICY phien_quan_tri ON core.phien_dang_nhap
  FOR ALL TO dis_quan_tri USING (true) WITH CHECK (true);

-- ===================================================================
-- ho_so.* — tệp CV và dữ liệu trích xuất
-- ===================================================================
CREATE POLICY cv_cua_toi ON ho_so.ho_so_cv
  FOR ALL TO dis_ung_vien
  USING (ung_vien_id = core.ung_vien_hien_tai())
  WITH CHECK (ung_vien_id = core.ung_vien_hien_tai());

CREATE POLICY cv_noi_bo ON ho_so.ho_so_cv
  FOR SELECT TO dis_tuyen_dung, dis_truong_bo_phan
  USING (core.co_the_xem_cv(cv_id));

CREATE POLICY cv_cap_nhat_noi_bo ON ho_so.ho_so_cv
  FOR UPDATE TO dis_tuyen_dung USING (core.co_the_xem_cv(cv_id));

-- Dịch vụ AI nhìn thấy mọi CV cần xử lý, nhưng cột nó đọc được đã bị giới hạn
-- bằng GRANT theo cột ở tệp 12 (không có họ tên, email, điện thoại).
CREATE POLICY cv_dich_vu_ai ON ho_so.ho_so_cv
  FOR ALL TO dis_dich_vu_ai USING (true) WITH CHECK (true);

CREATE POLICY cv_quan_tri ON ho_so.ho_so_cv
  FOR SELECT TO dis_quan_tri USING (true);

CREATE POLICY tx_cua_toi ON ho_so.thong_tin_trich_xuat
  FOR ALL TO dis_ung_vien
  USING (core.cv_cua_toi(cv_id)) WITH CHECK (core.cv_cua_toi(cv_id));
CREATE POLICY tx_noi_bo ON ho_so.thong_tin_trich_xuat
  FOR ALL TO dis_tuyen_dung, dis_truong_bo_phan
  USING (core.co_the_xem_cv(cv_id)) WITH CHECK (core.co_the_xem_cv(cv_id));
CREATE POLICY tx_dich_vu_ai ON ho_so.thong_tin_trich_xuat
  FOR ALL TO dis_dich_vu_ai USING (true) WITH CHECK (true);
CREATE POLICY tx_quan_tri ON ho_so.thong_tin_trich_xuat
  FOR SELECT TO dis_quan_tri USING (true);

-- Ba bảng con dùng chung một khuôn chính sách: lần theo trich_xuat_id.
DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['hoc_van', 'kinh_nghiem', 'cv_ky_nang', 'ngoai_ngu_cv'] LOOP
    EXECUTE format($f$
      CREATE POLICY %1$s_cua_toi ON ho_so.%1$I
        FOR ALL TO dis_ung_vien
        USING (core.trich_xuat_cua_toi(trich_xuat_id))
        WITH CHECK (core.trich_xuat_cua_toi(trich_xuat_id));
      CREATE POLICY %1$s_noi_bo ON ho_so.%1$I
        FOR ALL TO dis_tuyen_dung, dis_truong_bo_phan
        USING (core.trich_xuat_trong_pham_vi(trich_xuat_id))
        WITH CHECK (core.trich_xuat_trong_pham_vi(trich_xuat_id));
      CREATE POLICY %1$s_dich_vu_ai ON ho_so.%1$I
        FOR ALL TO dis_dich_vu_ai USING (true) WITH CHECK (true);
      CREATE POLICY %1$s_quan_tri ON ho_so.%1$I
        FOR SELECT TO dis_quan_tri USING (true);
    $f$, t);
  END LOOP;
END $$;

-- ===================================================================
-- tuyen_dung.vi_tri_tuyen_dung
-- ===================================================================
-- Ứng viên chỉ nhìn thấy tin ĐANG ĐĂNG. Tin nháp, tin chờ duyệt, tin bị từ chối
-- không lọt ra cổng ứng viên, kể cả khi giao diện gọi nhầm API.
CREATE POLICY vt_cong_khai ON tuyen_dung.vi_tri_tuyen_dung
  FOR SELECT TO dis_ung_vien USING (trang_thai = 'dang_dang');
-- Tin mình đã nộp thì vẫn đọc được sau khi tin tạm dừng hoặc đóng, để trang "Hồ sơ của
-- tôi" còn tên vị trí (phép thử phân quyền 16). Chỉ mở thêm đúng các tin có đơn của
-- chính ứng viên; câu con chịu RLS don_cua_toi nên không thấy đơn người khác.
CREATE POLICY vt_da_nop ON tuyen_dung.vi_tri_tuyen_dung
  FOR SELECT TO dis_ung_vien
  USING (EXISTS (SELECT 1 FROM tuyen_dung.don_ung_tuyen d
                  WHERE d.vi_tri_id = vi_tri_tuyen_dung.vi_tri_id
                    AND d.ung_vien_id = core.ung_vien_hien_tai()));

CREATE POLICY vt_chuyen_vien ON tuyen_dung.vi_tri_tuyen_dung
  FOR ALL TO dis_tuyen_dung
  USING (core.trong_pham_vi(phong_ban_id))
  WITH CHECK (core.trong_pham_vi(phong_ban_id));

CREATE POLICY vt_truong_bo_phan ON tuyen_dung.vi_tri_tuyen_dung
  FOR ALL TO dis_truong_bo_phan
  USING (core.trong_pham_vi(phong_ban_id))
  WITH CHECK (core.trong_pham_vi(phong_ban_id));

CREATE POLICY vt_dich_vu_ai ON tuyen_dung.vi_tri_tuyen_dung
  FOR SELECT TO dis_dich_vu_ai USING (true);
CREATE POLICY vt_quan_tri ON tuyen_dung.vi_tri_tuyen_dung
  FOR SELECT TO dis_quan_tri USING (true);

-- ===================================================================
-- tuyen_dung.tieu_chi_sang_loc — đi theo vị trí
-- ===================================================================
CREATE POLICY tc_noi_bo ON tuyen_dung.tieu_chi_sang_loc
  FOR ALL TO dis_tuyen_dung, dis_truong_bo_phan
  USING (EXISTS (SELECT 1 FROM tuyen_dung.vi_tri_tuyen_dung vt
                  WHERE vt.vi_tri_id = tieu_chi_sang_loc.vi_tri_id
                    AND core.trong_pham_vi(vt.phong_ban_id)))
  WITH CHECK (EXISTS (SELECT 1 FROM tuyen_dung.vi_tri_tuyen_dung vt
                       WHERE vt.vi_tri_id = tieu_chi_sang_loc.vi_tri_id
                         AND core.trong_pham_vi(vt.phong_ban_id)));
CREATE POLICY tc_dich_vu_ai ON tuyen_dung.tieu_chi_sang_loc
  FOR SELECT TO dis_dich_vu_ai USING (true);
CREATE POLICY tc_quan_tri ON tuyen_dung.tieu_chi_sang_loc
  FOR SELECT TO dis_quan_tri USING (true);
-- Ứng viên xem được tiêu chí của tin đang đăng (minh bạch tiêu chí tuyển).
CREATE POLICY tc_cong_khai ON tuyen_dung.tieu_chi_sang_loc
  FOR SELECT TO dis_ung_vien
  USING (EXISTS (SELECT 1 FROM tuyen_dung.vi_tri_tuyen_dung vt
                  WHERE vt.vi_tri_id = tieu_chi_sang_loc.vi_tri_id
                    AND vt.trang_thai = 'dang_dang'));

-- ===================================================================
-- tuyen_dung.don_ung_tuyen
-- ===================================================================
CREATE POLICY don_cua_toi ON tuyen_dung.don_ung_tuyen
  FOR ALL TO dis_ung_vien
  USING (ung_vien_id = core.ung_vien_hien_tai())
  WITH CHECK (ung_vien_id = core.ung_vien_hien_tai());
CREATE POLICY don_noi_bo ON tuyen_dung.don_ung_tuyen
  FOR ALL TO dis_tuyen_dung, dis_truong_bo_phan
  USING (core.don_trong_pham_vi(don_id))
  WITH CHECK (core.don_trong_pham_vi(don_id));
CREATE POLICY don_dich_vu_ai ON tuyen_dung.don_ung_tuyen
  FOR ALL TO dis_dich_vu_ai USING (true) WITH CHECK (true);
CREATE POLICY don_quan_tri ON tuyen_dung.don_ung_tuyen
  FOR SELECT TO dis_quan_tri USING (true);
CREATE POLICY don_bao_cao ON tuyen_dung.don_ung_tuyen
  FOR SELECT TO dis_bao_cao USING (true);

-- ===================================================================
-- tuyen_dung.ket_qua_cham_diem và chi tiết điểm
-- ===================================================================
-- Ứng viên chỉ thấy điểm của chính mình — không thấy điểm người khác,
-- do đó không suy ra được thứ hạng của người khác.
CREATE POLICY kq_cua_toi ON tuyen_dung.ket_qua_cham_diem
  FOR SELECT TO dis_ung_vien USING (core.don_cua_toi(don_id));
CREATE POLICY kq_noi_bo ON tuyen_dung.ket_qua_cham_diem
  FOR SELECT TO dis_tuyen_dung, dis_truong_bo_phan USING (core.don_trong_pham_vi(don_id));
CREATE POLICY kq_dich_vu_ai ON tuyen_dung.ket_qua_cham_diem
  FOR ALL TO dis_dich_vu_ai USING (true) WITH CHECK (true);
CREATE POLICY kq_quan_tri ON tuyen_dung.ket_qua_cham_diem
  FOR SELECT TO dis_quan_tri USING (true);
CREATE POLICY kq_bao_cao ON tuyen_dung.ket_qua_cham_diem
  FOR SELECT TO dis_bao_cao USING (true);

CREATE POLICY ct_noi_bo ON tuyen_dung.chi_tiet_diem_ky_nang
  FOR SELECT TO dis_tuyen_dung, dis_truong_bo_phan, dis_quan_tri
  USING (EXISTS (SELECT 1 FROM tuyen_dung.ket_qua_cham_diem kq
                  WHERE kq.cham_diem_id = chi_tiet_diem_ky_nang.cham_diem_id));
CREATE POLICY ct_cua_toi ON tuyen_dung.chi_tiet_diem_ky_nang
  FOR SELECT TO dis_ung_vien
  USING (EXISTS (SELECT 1 FROM tuyen_dung.ket_qua_cham_diem kq
                  WHERE kq.cham_diem_id = chi_tiet_diem_ky_nang.cham_diem_id
                    AND core.don_cua_toi(kq.don_id)));
CREATE POLICY ct_dich_vu_ai ON tuyen_dung.chi_tiet_diem_ky_nang
  FOR ALL TO dis_dich_vu_ai USING (true) WITH CHECK (true);

-- ===================================================================
-- Phỏng vấn và quyết định
-- ===================================================================
CREATE POLICY lich_cua_toi ON tuyen_dung.lich_phong_van
  FOR ALL TO dis_ung_vien USING (core.don_cua_toi(don_id)) WITH CHECK (core.don_cua_toi(don_id));
CREATE POLICY lich_noi_bo ON tuyen_dung.lich_phong_van
  FOR ALL TO dis_tuyen_dung, dis_truong_bo_phan
  USING (core.don_trong_pham_vi(don_id)) WITH CHECK (core.don_trong_pham_vi(don_id));
CREATE POLICY lich_quan_tri ON tuyen_dung.lich_phong_van
  FOR SELECT TO dis_quan_tri USING (true);

CREATE POLICY npv_noi_bo ON tuyen_dung.nguoi_phong_van
  FOR ALL TO dis_tuyen_dung, dis_truong_bo_phan
  USING (EXISTS (SELECT 1 FROM tuyen_dung.lich_phong_van l
                  WHERE l.lich_id = nguoi_phong_van.lich_id))
  WITH CHECK (EXISTS (SELECT 1 FROM tuyen_dung.lich_phong_van l
                       WHERE l.lich_id = nguoi_phong_van.lich_id));
CREATE POLICY npv_quan_tri ON tuyen_dung.nguoi_phong_van
  FOR SELECT TO dis_quan_tri USING (true);

-- Người phỏng vấn chỉ sửa được phiếu đánh giá do chính mình viết;
-- phiếu của đồng nghiệp thì đọc được nhưng không sửa.
CREATE POLICY dg_doc ON tuyen_dung.danh_gia_phong_van
  FOR SELECT TO dis_tuyen_dung, dis_truong_bo_phan, dis_quan_tri
  USING (EXISTS (SELECT 1 FROM tuyen_dung.lich_phong_van l
                  WHERE l.lich_id = danh_gia_phong_van.lich_id));
CREATE POLICY dg_ghi ON tuyen_dung.danh_gia_phong_van
  FOR INSERT TO dis_tuyen_dung, dis_truong_bo_phan
  WITH CHECK (nguoi_danh_gia_id = core.nguoi_dung_hien_tai());
CREATE POLICY dg_sua ON tuyen_dung.danh_gia_phong_van
  FOR UPDATE TO dis_tuyen_dung, dis_truong_bo_phan
  USING (nguoi_danh_gia_id = core.nguoi_dung_hien_tai())
  WITH CHECK (nguoi_danh_gia_id = core.nguoi_dung_hien_tai());

-- Ứng viên không thấy quyết định dự phòng (0017) — chỉ thấy khi đã chốt thành trúng tuyển / không trúng tuyển.
CREATE POLICY qd_cua_toi ON tuyen_dung.quyet_dinh_tuyen_dung
  FOR ALL TO dis_ung_vien USING (core.don_cua_toi(don_id) AND ket_qua <> 'du_phong')
  WITH CHECK (core.don_cua_toi(don_id) AND ket_qua <> 'du_phong');
CREATE POLICY qd_doc_noi_bo ON tuyen_dung.quyet_dinh_tuyen_dung
  FOR SELECT TO dis_tuyen_dung, dis_truong_bo_phan, dis_quan_tri, dis_bao_cao
  USING (true);
-- Chỉ trưởng bộ phận mới ra được quyết định, và phải đứng tên chính mình.
CREATE POLICY qd_ghi ON tuyen_dung.quyet_dinh_tuyen_dung
  FOR INSERT TO dis_truong_bo_phan
  WITH CHECK (nguoi_quyet_dinh_id = core.nguoi_dung_hien_tai()
              AND core.don_trong_pham_vi(don_id));
-- Chốt quyết định dự phòng (0017): chỉ dòng du_phong trong phạm vi, người chốt đứng tên.
CREATE POLICY qd_chot_du_phong ON tuyen_dung.quyet_dinh_tuyen_dung
  FOR UPDATE TO dis_truong_bo_phan
  USING (ket_qua = 'du_phong' AND core.don_trong_pham_vi(don_id))
  WITH CHECK (nguoi_quyet_dinh_id = core.nguoi_dung_hien_tai() AND core.don_trong_pham_vi(don_id));

-- ===================================================================
-- Nhập CV hàng loạt (0010): lô và từng dòng
-- ===================================================================
-- Nội bộ thấy lô của tin trong phạm vi; chỉ chuyên viên tạo lô, đứng tên chính mình, vào tin đang nhận hồ
-- sơ (đang đăng hoặc tạm dừng — CV nhận trước lúc tạm dừng vẫn nhập được).
-- Đọc thẳng vi_tri_id của dòng, không qua lo_nhap_trong_pham_vi(lo_id): INSERT … RETURNING kiểm dòng MỚI theo
-- chính sách SELECT, mà hàm STABLE tra lại bảng thì chưa thấy dòng đang thêm.
CREATE POLICY lo_noi_bo_xem ON tuyen_dung.lo_nhap_cv
  FOR SELECT TO dis_tuyen_dung, dis_truong_bo_phan
  USING (EXISTS (SELECT 1 FROM tuyen_dung.vi_tri_tuyen_dung vt
                  WHERE vt.vi_tri_id = lo_nhap_cv.vi_tri_id AND core.trong_pham_vi(vt.phong_ban_id)));
CREATE POLICY lo_chuyen_vien_tao ON tuyen_dung.lo_nhap_cv
  FOR INSERT TO dis_tuyen_dung
  WITH CHECK (nguoi_nhap_id = core.nguoi_dung_hien_tai()
              AND EXISTS (SELECT 1 FROM tuyen_dung.vi_tri_tuyen_dung vt
                           WHERE vt.vi_tri_id = lo_nhap_cv.vi_tri_id
                             AND vt.trang_thai IN ('dang_dang', 'tam_dung')
                             AND core.trong_pham_vi(vt.phong_ban_id)));
CREATE POLICY lo_quan_tri ON tuyen_dung.lo_nhap_cv
  FOR SELECT TO dis_quan_tri USING (true);

CREATE POLICY dong_noi_bo_xem ON tuyen_dung.dong_lo_nhap
  FOR SELECT TO dis_tuyen_dung, dis_truong_bo_phan
  USING (core.lo_nhap_trong_pham_vi(lo_id));
-- Chỉ người tạo lô thêm được dòng (cột trạng thái / kết quả không có quyền INSERT: luôn bắt đầu cho_doc).
CREATE POLICY dong_chuyen_vien_tao ON tuyen_dung.dong_lo_nhap
  FOR INSERT TO dis_tuyen_dung
  WITH CHECK (EXISTS (SELECT 1 FROM tuyen_dung.lo_nhap_cv lo
                       WHERE lo.lo_id = dong_lo_nhap.lo_id
                         AND lo.nguoi_nhap_id = core.nguoi_dung_hien_tai()));
-- Chuyên viên chỉ được bỏ qua dòng đã đọc xong; nhập thành hồ sơ thì đi qua ho_so.nhap_cv_ho.
CREATE POLICY dong_chuyen_vien_bo_qua ON tuyen_dung.dong_lo_nhap
  FOR UPDATE TO dis_tuyen_dung
  USING (core.lo_nhap_trong_pham_vi(lo_id) AND trang_thai IN ('da_doc', 'loi_doc'))
  WITH CHECK (trang_thai = 'bo_qua'
              AND (nguoi_xac_nhan_id IS NULL OR nguoi_xac_nhan_id = core.nguoi_dung_hien_tai()));
-- Worker AI chỉ sửa được dòng đang chờ / đang đọc; dòng đã đọc xong là của chuyên viên. Chính sách SELECT phải
-- gồm cả da_doc / loi_doc: UPDATE có WHERE thì PostgreSQL kiểm cả dòng MỚI theo chính sách SELECT. Worker vẫn chỉ
-- đọc được cột kỹ thuật (quyền theo cột), và không thấy dòng đã nhập / bỏ qua.
CREATE POLICY dong_ai_doc ON tuyen_dung.dong_lo_nhap
  FOR SELECT TO dis_dich_vu_ai
  USING (trang_thai IN ('cho_doc', 'dang_doc', 'da_doc', 'loi_doc'));
CREATE POLICY dong_ai_ghi ON tuyen_dung.dong_lo_nhap
  FOR UPDATE TO dis_dich_vu_ai
  USING (trang_thai IN ('cho_doc', 'dang_doc'))
  WITH CHECK (trang_thai IN ('cho_doc', 'dang_doc', 'da_doc', 'loi_doc'));
CREATE POLICY dong_quan_tri ON tuyen_dung.dong_lo_nhap
  FOR SELECT TO dis_quan_tri USING (true);

-- ===================================================================
-- Hàng đợi thư (0011)
-- ===================================================================
CREATE POLICY thu_gui_thu ON core.thu_cho_gui
  FOR ALL TO dis_gui_thu USING (true) WITH CHECK (true);
CREATE POLICY thu_quan_tri ON core.thu_cho_gui
  FOR SELECT TO dis_quan_tri USING (true);
