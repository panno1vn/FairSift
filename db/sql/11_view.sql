-- ========================================================================
-- TỆP NÀY ĐƯỢC SINH RA TỰ ĐỘNG — KHÔNG SỬA TRỰC TIẾP.
--   Bảng, cột, ràng buộc, chỉ mục  ->  sửa ở db/models/*.py
--   Role, hàm, trigger, view, GRANT, RLS  ->  sửa ở db/ddl/*.sql
--   Sinh lại bằng:  python3 tools/build_sql.py
-- ========================================================================

-- =====================================================================
-- 11_view.sql — View nghiệp vụ
--
-- Toàn bộ view đặt security_invoker = true: chính sách RLS của người đang
-- truy vấn vẫn được áp dụng, view không trở thành đường vòng qua phân quyền.
-- =====================================================================
SET search_path = core, danh_muc, ho_so, tuyen_dung, audit, public, ext;

-- ===================================================================
-- 1. Hồ sơ khuyết danh — đầu vào DUY NHẤT cho bước chấm điểm của AI
--    (yêu cầu "che tên, tuổi, giới tính, ảnh" ở mục 6.6)
-- ===================================================================
-- View này CỐ Ý dùng security_definer (mặc định của PostgreSQL): dịch vụ AI
-- KHÔNG được cấp quyền SELECT trên các bảng gốc chứa họ tên / email / ngày sinh,
-- nó chỉ đọc được qua đúng cánh cửa này. Nếu để security_invoker thì phải cấp
-- quyền đọc bảng gốc và việc che thông tin trở thành vô nghĩa.
CREATE VIEW ho_so.v_ho_so_khuyet_danh AS
SELECT tx.trich_xuat_id,
       cv.cv_id,
       -- Không có: họ tên, email, điện thoại, ngày sinh, địa chỉ, ảnh.
       tx.tom_tat,
       tx.do_tin_cay,
       tx.can_kiem_tra_tay,
       tx.phien_ban_mo_hinh_id,
       -- Chỉ giữ số năm kinh nghiệm, không giữ tên công ty cũ (dễ suy ra lý lịch).
       -- Có dòng kinh_nghiem (người sửa / bổ sung) thì tính từ các dòng đó; chưa có thì
       -- lấy con số bộ trích đọc được, lưu trong du_lieu_tho. NULL = không đọc được —
       -- mô hình học trên đúng phân biệt "không rõ" với "0 năm" này (đặc trưng nam_khong_ro).
       CASE WHEN EXISTS (SELECT 1 FROM ho_so.kinh_nghiem kn WHERE kn.trich_xuat_id = tx.trich_xuat_id)
            THEN round(ho_so.so_thang_kinh_nghiem(tx.trich_xuat_id) / 12.0, 1)
            WHEN jsonb_typeof(tx.du_lieu_tho -> 'so_nam_kinh_nghiem') = 'number'
            THEN round((tx.du_lieu_tho ->> 'so_nam_kinh_nghiem')::numeric, 1)
       END AS so_nam_kinh_nghiem,
       -- Tương tự: dòng hoc_van trước, mã bậc bộ trích đọc được sau.
       coalesce((SELECT max(bhv.thu_bac)
                   FROM ho_so.hoc_van hv
                   JOIN danh_muc.bac_hoc_van bhv ON bhv.bac_id = hv.bac_id
                  WHERE hv.trich_xuat_id = tx.trich_xuat_id),
                (SELECT bhv.thu_bac FROM danh_muc.bac_hoc_van bhv
                  WHERE bhv.ma_bac = tx.du_lieu_tho ->> 'bac_hoc')) AS bac_hoc_cao_nhat,
       (SELECT array_agg(hv.chuyen_nganh) FILTER (WHERE hv.chuyen_nganh IS NOT NULL)
          FROM ho_so.hoc_van hv WHERE hv.trich_xuat_id = tx.trich_xuat_id) AS cac_chuyen_nganh,
       (SELECT array_agg(ck.ky_nang_id) FILTER (WHERE ck.ky_nang_id IS NOT NULL)
          FROM ho_so.cv_ky_nang ck WHERE ck.trich_xuat_id = tx.trich_xuat_id) AS cac_ky_nang,
       -- Ngoại ngữ: chỉ giữ điểm quy đổi thang 100 cao nhất (Bảng 9), không giữ ngày cấp.
       -- Chứng chỉ không khớp khoảng điểm nào trong bảng quy đổi thì không được tính.
       -- Dòng quy đổi không có khoảng điểm (JLPT N2…) khớp theo tên, kể cả khi chứng chỉ
       -- không ghi điểm — trước đây BETWEEN NULL làm JLPT không bao giờ được tính.
       (SELECT max(qd.diem_thang_100)
          FROM ho_so.ngoai_ngu_cv nn
          JOIN danh_muc.quy_doi_ngoai_ngu qd
            ON qd.ngon_ngu_id = nn.ngon_ngu_id
           AND lower(qd.ten_chung_chi) = lower(nn.ten_chung_chi)
           AND ((qd.diem_tu IS NULL AND qd.diem_den IS NULL)
                OR nn.diem_chung_chi BETWEEN coalesce(qd.diem_tu, nn.diem_chung_chi)
                                         AND coalesce(qd.diem_den, nn.diem_chung_chi))
         WHERE nn.trich_xuat_id = tx.trich_xuat_id) AS diem_ngoai_ngu,
       -- Kỹ năng khớp qua từ đồng nghĩa (do_khop_danh_muc < 1): công thức tính 0,9 thay vì 1,0
       -- (Bảng 9) và mô hình có đặc trưng kn_khop_dong_nghia.
       (SELECT array_agg(ck.ky_nang_id)
          FROM ho_so.cv_ky_nang ck
         WHERE ck.trich_xuat_id = tx.trich_xuat_id
           AND ck.ky_nang_id IS NOT NULL AND ck.do_khop_danh_muc < 1) AS cac_ky_nang_dong_nghia,
       -- Có ghi chứng chỉ ngoại ngữ nào không, kể cả chứng chỉ không có trong bảng quy đổi.
       EXISTS (SELECT 1 FROM ho_so.ngoai_ngu_cv nn
                WHERE nn.trich_xuat_id = tx.trich_xuat_id) AS co_chung_chi
  FROM ho_so.thong_tin_trich_xuat tx
  JOIN ho_so.ho_so_cv cv ON cv.cv_id = tx.cv_id
 WHERE tx.la_ban_moi_nhat
   AND cv.ngay_xoa IS NULL;

COMMENT ON VIEW ho_so.v_ho_so_khuyet_danh IS
  'Hồ sơ đã che thông tin nhân khẩu học; dịch vụ AI chỉ được chấm điểm trên view này';

-- ===================================================================
-- 1b. Đặc trưng cho mô hình xếp hạng — Bảng 9b, mục 6.5
-- ===================================================================
-- Một dòng cho mỗi đơn của vị trí. Đọc hồ sơ CHỈ qua v_ho_so_khuyet_danh:
-- nếu đọc bảng gốc thì tuổi, giới tính lọt vào mô hình và bảo đảm của RLS mất
-- hiệu lực trong im lặng. Viết kiểu BEGIN ATOMIC để PostgreSQL ghi phụ thuộc
-- vào pg_depend — phép thử phân quyền số 14 dựa vào đó kiểm tra hàm không chạm
-- bảng gốc. SECURITY INVOKER (mặc định): chạy bằng quyền dis_dich_vu_ai.
--
-- Tên cột trùng tên đặc trưng của bộ thử (tools/du_lieu_local/b7_huan_luyen.py).
-- Khác bộ thử: kỹ năng so theo ky_nang_id (từ đồng nghĩa đã quy về kỹ năng chuẩn
-- lúc trích xuất nên tính là khớp đủ). Khớp ngữ nghĩa, điểm công thức và trọng
-- số 0,9 của từ đồng nghĩa do dịch vụ AI tính thêm.
CREATE FUNCTION tuyen_dung.dac_trung_xep_hang(p_vi_tri_id uuid)
RETURNS TABLE (
  don_id uuid, cv_id uuid, trich_xuat_id uuid,
  kn_yc_bb int, kn_yc_ut int, kn_khop_bb int, kn_khop_ut int, kn_thieu_bb int,
  ti_le_khop_bb numeric, ti_le_khop_ut numeric, ti_le_cv_lien_quan numeric,
  nam_khong_ro int, nam_yc numeric, ti_le_nam numeric, thieu_nam numeric,
  bac_cv numeric, bac_yc numeric, dat_bac int, diem_nn numeric, co_chung_chi int,
  trong_so_ky_nang numeric, trong_so_kinh_nghiem numeric,
  trong_so_hoc_van numeric, trong_so_ngoai_ngu numeric)
LANGUAGE sql STABLE
BEGIN ATOMIC
  WITH yc AS (
    SELECT coalesce(array_agg(t.ky_nang_id) FILTER (WHERE t.loai_tieu_chi = 'ky_nang' AND t.bat_buoc),
                    '{}'::uuid[]) AS bb,
           coalesce(array_agg(t.ky_nang_id) FILTER (WHERE t.loai_tieu_chi = 'ky_nang' AND NOT t.bat_buoc),
                    '{}'::uuid[]) AS ut,
           coalesce(max(t.muc_yeu_cau) FILTER (WHERE t.loai_tieu_chi = 'kinh_nghiem'), 0) AS nam,
           coalesce(max(b.diem_quy_doi) FILTER (WHERE t.loai_tieu_chi = 'hoc_van'), 0) AS bac,
           coalesce(sum(t.trong_so) FILTER (WHERE t.loai_tieu_chi = 'ky_nang'), 0) AS ts_kn,
           coalesce(sum(t.trong_so) FILTER (WHERE t.loai_tieu_chi = 'kinh_nghiem'), 0) AS ts_nam,
           coalesce(sum(t.trong_so) FILTER (WHERE t.loai_tieu_chi = 'hoc_van'), 0) AS ts_hoc,
           coalesce(sum(t.trong_so) FILTER (WHERE t.loai_tieu_chi = 'ngoai_ngu'), 0) AS ts_nn
      FROM tuyen_dung.tieu_chi_sang_loc t
      LEFT JOIN danh_muc.bac_hoc_van b ON b.bac_id = t.bac_id
     WHERE t.vi_tri_id = p_vi_tri_id
  ), hs AS (
    SELECT d.don_id, h.cv_id, h.trich_xuat_id, h.so_nam_kinh_nghiem, h.diem_ngoai_ngu, h.co_chung_chi,
           coalesce(bcv.diem_quy_doi, 0) AS bac_cv,
           coalesce(h.cac_ky_nang, '{}'::uuid[]) AS kn
      FROM tuyen_dung.don_ung_tuyen d
      JOIN ho_so.v_ho_so_khuyet_danh h ON h.cv_id = d.cv_id
      LEFT JOIN danh_muc.bac_hoc_van bcv ON bcv.thu_bac = h.bac_hoc_cao_nhat
     WHERE d.vi_tri_id = p_vi_tri_id
  ), dem AS (
    SELECT hs.*, yc.*,
           cardinality(ARRAY(SELECT unnest(hs.kn) INTERSECT SELECT unnest(yc.bb))) AS khop_bb,
           cardinality(ARRAY(SELECT unnest(hs.kn) INTERSECT SELECT unnest(yc.ut))) AS khop_ut,
           cardinality(ARRAY(SELECT unnest(hs.kn) INTERSECT SELECT unnest(yc.bb || yc.ut))) AS khop_tat_ca
      FROM hs CROSS JOIN yc
  )
  SELECT dem.don_id, dem.cv_id, dem.trich_xuat_id,
         cardinality(dem.bb), cardinality(dem.ut), dem.khop_bb, dem.khop_ut,
         cardinality(dem.bb) - dem.khop_bb,
         CASE WHEN cardinality(dem.bb) > 0 THEN dem.khop_bb::numeric / cardinality(dem.bb) ELSE -1 END,
         CASE WHEN cardinality(dem.ut) > 0 THEN dem.khop_ut::numeric / cardinality(dem.ut) ELSE -1 END,
         CASE WHEN cardinality(dem.kn) > 0 THEN dem.khop_tat_ca::numeric / cardinality(dem.kn) ELSE 0 END,
         (dem.so_nam_kinh_nghiem IS NULL)::int,
         dem.nam,
         CASE WHEN dem.nam > 0 THEN least(coalesce(dem.so_nam_kinh_nghiem, 0) / dem.nam, 1) ELSE 1 END,
         greatest(dem.nam - coalesce(dem.so_nam_kinh_nghiem, 0), 0),
         dem.bac_cv, dem.bac, (dem.bac_cv >= dem.bac)::int,
         coalesce(dem.diem_ngoai_ngu, 0), dem.co_chung_chi::int,
         dem.ts_kn, dem.ts_nam, dem.ts_hoc, dem.ts_nn
    FROM dem;
END;

COMMENT ON FUNCTION tuyen_dung.dac_trung_xep_hang(uuid) IS
  'Đặc trưng Bảng 9b cho mỗi đơn của vị trí; chỉ đọc hồ sơ qua v_ho_so_khuyet_danh (phép thử phân quyền 14)';

-- ===================================================================
-- 2. Bảng xếp hạng ứng viên — màn hình chính của chuyên viên tuyển dụng
-- ===================================================================
CREATE VIEW tuyen_dung.v_bang_xep_hang
WITH (security_invoker = true) AS
SELECT d.don_id,
       d.vi_tri_id,
       vt.tieu_de            AS vi_tri,
       d.ung_vien_id,
       nd.ho_ten             AS ung_vien,
       nd.email,
       d.trang_thai          AS trang_thai_don,
       kq.thu_hang,
       kq.diem_tong,
       kq.diem_ky_nang,
       kq.diem_kinh_nghiem,
       kq.diem_hoc_van,
       kq.diem_ngoai_ngu,
       kq.dat_tieu_chi_bat_buoc,
       kq.ly_do_khong_dat,
       tx.can_kiem_tra_tay,
       -- Nhãn hiển thị theo ngưỡng ở mục 6.4 — chỉ để tô màu, KHÔNG dùng để loại hồ sơ. Ngưỡng là tham số
       -- cham_diem.nguong_hien_thi (quản trị viên sửa được, 0016); thiếu dòng tham số thì 80 / 60.
       CASE WHEN kq.diem_tong >= (danh_muc.tham_so('cham_diem.nguong_hien_thi', '{"rat_phu_hop": 80}') ->> 'rat_phu_hop')::numeric
            THEN 'rat_phu_hop'
            WHEN kq.diem_tong >= (danh_muc.tham_so('cham_diem.nguong_hien_thi', '{"phu_hop": 60}') ->> 'phu_hop')::numeric
            THEN 'phu_hop'
            ELSE 'can_xem_xet_them' END AS nhan_hien_thi,
       (SELECT count(*) FROM tuyen_dung.chi_tiet_diem_ky_nang ct
         WHERE ct.cham_diem_id = kq.cham_diem_id AND ct.cach_khop <> 'khong_khop') AS so_ky_nang_khop,
       (SELECT count(*) FROM tuyen_dung.chi_tiet_diem_ky_nang ct
         WHERE ct.cham_diem_id = kq.cham_diem_id AND ct.cach_khop = 'khong_khop') AS so_ky_nang_thieu,
       kq.giai_thich,
       pbmh.ma_phien_ban     AS phien_ban_mo_hinh,
       -- Cột đối chứng: thứ hạng do mô hình đã huấn luyện đề xuất.
       -- Hiển thị song song để chuyên viên so sánh, KHÔNG thay thế cột chính.
       mh.thu_hang           AS thu_hang_mo_hinh,
       mh.diem_tong          AS diem_mo_hinh,
       kq.ngay_cham,
       d.ngay_nop,
       -- Thêm ở 0009 / 0010, đặt cuối để CREATE OR REPLACE VIEW nâng được mà không phải xoá view.
       d.nguon_ung_tuyen,
       d.nguoi_nhap_id IS NOT NULL AS nhap_ho,
       -- 0014: thông tin chấm đang dùng do ai làm ra (bộ trích / ứng viên tự sửa / chuyên viên bổ sung) — chuyên viên
       -- thấy ngay hồ sơ nào có thông tin tự khai.
       tx.nguon_trich_xuat   AS nguon_thong_tin
  FROM tuyen_dung.don_ung_tuyen d
  JOIN tuyen_dung.vi_tri_tuyen_dung vt ON vt.vi_tri_id = d.vi_tri_id
  JOIN core.ung_vien uv                ON uv.ung_vien_id = d.ung_vien_id
  JOIN core.nguoi_dung nd              ON nd.nguoi_dung_id = uv.nguoi_dung_id
  LEFT JOIN tuyen_dung.ket_qua_cham_diem kq
         ON kq.don_id = d.don_id AND kq.la_ban_moi_nhat
        AND kq.nguon_cham = 'cong_thuc'
  LEFT JOIN tuyen_dung.ket_qua_cham_diem mh
         ON mh.don_id = d.don_id AND mh.la_ban_moi_nhat
        AND mh.nguon_cham = 'mo_hinh'
  LEFT JOIN ho_so.thong_tin_trich_xuat tx
         ON tx.cv_id = d.cv_id AND tx.la_ban_moi_nhat
  LEFT JOIN danh_muc.phien_ban_mo_hinh pbmh
         ON pbmh.phien_ban_id = kq.phien_ban_mo_hinh_id;

-- ===================================================================
-- 3. Giải thích chi tiết điểm của một hồ sơ (khung bên phải màn hình)
-- ===================================================================
CREATE VIEW tuyen_dung.v_giai_thich_diem
WITH (security_invoker = true) AS
SELECT kq.cham_diem_id,
       kq.don_id,
       kq.nguon_cham,
       tc.loai_tieu_chi,
       kn.ten_chuan         AS ky_nang,
       tc.bat_buoc,
       tc.trong_so,
       ct.cach_khop,
       ct.muc_khop,
       ct.diem_dong_gop,
       ct.ghi_chu
  FROM tuyen_dung.ket_qua_cham_diem kq
  JOIN tuyen_dung.chi_tiet_diem_ky_nang ct ON ct.cham_diem_id = kq.cham_diem_id
  -- LEFT JOIN: tiêu chí bị xoá sau khi chấm thì tieu_chi_id thành NULL (0007), dòng chi tiết vẫn hiện.
  LEFT JOIN tuyen_dung.tieu_chi_sang_loc tc ON tc.tieu_chi_id = ct.tieu_chi_id
  LEFT JOIN danh_muc.ky_nang kn            ON kn.ky_nang_id = ct.ky_nang_id
 WHERE kq.la_ban_moi_nhat;

-- ===================================================================
-- 4. Hồ sơ cần kiểm tra tay — hàng chờ của chuyên viên tuyển dụng (UC-26)
-- ===================================================================
CREATE VIEW tuyen_dung.v_can_kiem_tra_tay
WITH (security_invoker = true) AS
SELECT d.don_id, d.vi_tri_id, vt.tieu_de AS vi_tri,
       nd.ho_ten AS ung_vien, cv.cv_id, cv.ten_tep,
       tx.do_tin_cay, tx.ly_do_kiem_tra_tay, cv.trang_thai_boc_tach,
       d.ngay_nop
  FROM tuyen_dung.don_ung_tuyen d
  JOIN tuyen_dung.vi_tri_tuyen_dung vt ON vt.vi_tri_id = d.vi_tri_id
  JOIN core.ung_vien uv   ON uv.ung_vien_id = d.ung_vien_id
  JOIN core.nguoi_dung nd ON nd.nguoi_dung_id = uv.nguoi_dung_id
  JOIN ho_so.ho_so_cv cv  ON cv.cv_id = d.cv_id
  LEFT JOIN ho_so.thong_tin_trich_xuat tx ON tx.cv_id = cv.cv_id AND tx.la_ban_moi_nhat
 WHERE tx.can_kiem_tra_tay OR cv.trang_thai_boc_tach IN ('that_bai', 'cho_xu_ly_lai');

-- ===================================================================
-- 4b. Kết quả của tôi — trang theo dõi đơn của ứng viên (Hình 17)
-- ===================================================================
-- Chỉ kỹ năng khớp / còn thiếu so với tiêu chí, KHÔNG có điểm, thứ hạng hay câu
-- giải thích có số (phép thử phân quyền 15). Lấy từ dòng nguon_cham = 'cong_thuc':
-- JOIN theo la_ban_moi_nhat mà thiếu điều kiện nguồn thì mỗi kỹ năng ra hai lần.
-- Tin đã đóng vẫn hiện tên nhờ chính sách RLS vt_da_nop (phép thử 16).
CREATE VIEW tuyen_dung.v_ket_qua_cua_toi
WITH (security_invoker = true) AS
SELECT d.don_id,
       d.vi_tri_id,
       vt.tieu_de AS vi_tri,
       d.trang_thai,
       d.ngay_nop,
       kq.ngay_cham,
       array_agg(kn.ten_chuan ORDER BY kn.ten_chuan)
         FILTER (WHERE ct.cach_khop <> 'khong_khop') AS ky_nang_khop,
       array_agg(kn.ten_chuan ORDER BY kn.ten_chuan)
         FILTER (WHERE ct.cach_khop = 'khong_khop') AS ky_nang_con_thieu
  FROM tuyen_dung.don_ung_tuyen d
  LEFT JOIN tuyen_dung.vi_tri_tuyen_dung vt ON vt.vi_tri_id = d.vi_tri_id
  LEFT JOIN tuyen_dung.ket_qua_cham_diem kq
         ON kq.don_id = d.don_id AND kq.la_ban_moi_nhat AND kq.nguon_cham = 'cong_thuc'
  LEFT JOIN tuyen_dung.chi_tiet_diem_ky_nang ct ON ct.cham_diem_id = kq.cham_diem_id
  LEFT JOIN danh_muc.ky_nang kn ON kn.ky_nang_id = ct.ky_nang_id
 GROUP BY d.don_id, d.vi_tri_id, vt.tieu_de, d.trang_thai, d.ngay_nop, kq.ngay_cham;

COMMENT ON VIEW tuyen_dung.v_ket_qua_cua_toi IS
  'Trang theo dõi đơn của ứng viên: kỹ năng khớp / còn thiếu, không có điểm hay thứ hạng';

-- ===================================================================
-- 4c. Trang tuyển dụng công khai — người CHƯA đăng nhập (role dis_khach)
-- ===================================================================
-- Chuyên viên đăng tin lên TopCV, LinkedIn… kèm link về trang tuyển dụng của công ty; người bấm link
-- chưa có tài khoản. Như v_ho_so_khuyet_danh, hai view này CỐ Ý là security definer (chủ là dis_owner,
-- đọc được bảng gốc): dis_khach không có quyền trên bảng nào, chỉ đọc được đúng hai cánh cửa này —
-- tin đang đăng, còn hạn nộp, và chỉ các cột in trên tin. Không có trọng số tiêu chí (cách chấm là
-- nội bộ), không có người tạo / người duyệt, không có tin nháp, chờ duyệt hay đã đóng.
CREATE VIEW tuyen_dung.v_tin_cong_khai AS
SELECT vt.vi_tri_id, vt.ma_vi_tri, vt.tieu_de, pb.ten_phong_ban, vt.mo_ta_cong_viec, vt.yeu_cau,
       vt.quyen_loi, vt.so_luong_can_tuyen, vt.muc_luong_tu, vt.muc_luong_den, vt.dia_diem,
       vt.han_nop_ho_so, vt.ngay_dang
  FROM tuyen_dung.vi_tri_tuyen_dung vt
  JOIN core.phong_ban pb ON pb.phong_ban_id = vt.phong_ban_id
 WHERE vt.trang_thai = 'dang_dang'
   AND (vt.han_nop_ho_so IS NULL OR vt.han_nop_ho_so >= CURRENT_DATE);

CREATE VIEW tuyen_dung.v_tieu_chi_cong_khai AS
SELECT tc.vi_tri_id, tc.loai_tieu_chi, kn.ten_chuan AS ky_nang, nn.ten_ngon_ngu AS ngon_ngu,
       b.ten_bac AS bac_hoc, tc.muc_yeu_cau, tc.bat_buoc, tc.mo_ta
  FROM tuyen_dung.tieu_chi_sang_loc tc
  JOIN tuyen_dung.v_tin_cong_khai vt ON vt.vi_tri_id = tc.vi_tri_id
  LEFT JOIN danh_muc.ky_nang kn     ON kn.ky_nang_id = tc.ky_nang_id
  LEFT JOIN danh_muc.ngon_ngu nn    ON nn.ngon_ngu_id = tc.ngon_ngu_id
  LEFT JOIN danh_muc.bac_hoc_van b  ON b.bac_id = tc.bac_id;

COMMENT ON VIEW tuyen_dung.v_tin_cong_khai IS
  'Tin đang đăng cho người chưa đăng nhập (dis_khach) — security definer, chỉ cột in trên tin';

-- ===================================================================
-- 5. Báo cáo tổng hợp theo vị trí
-- ===================================================================
CREATE VIEW tuyen_dung.v_bao_cao_vi_tri
WITH (security_invoker = true) AS
SELECT vt.vi_tri_id,
       vt.ma_vi_tri,
       vt.tieu_de,
       pb.ten_phong_ban,
       vt.trang_thai,
       vt.so_luong_can_tuyen,
       count(d.don_id)                                               AS so_ho_so,
       count(*) FILTER (WHERE d.trang_thai = 'vao_vong_phong_van')    AS so_vao_phong_van,
       count(*) FILTER (WHERE d.trang_thai = 'trung_tuyen')           AS so_trung_tuyen,
       count(*) FILTER (WHERE kq.dat_tieu_chi_bat_buoc = false)       AS so_khong_dat_bat_buoc,
       round(avg(kq.diem_tong), 2)                                    AS diem_trung_binh,
       max(kq.diem_tong)                                              AS diem_cao_nhat,
       vt.ngay_dang,
       vt.han_nop_ho_so
  FROM tuyen_dung.vi_tri_tuyen_dung vt
  JOIN core.phong_ban pb ON pb.phong_ban_id = vt.phong_ban_id
  LEFT JOIN tuyen_dung.don_ung_tuyen d ON d.vi_tri_id = vt.vi_tri_id
  LEFT JOIN tuyen_dung.ket_qua_cham_diem kq ON kq.don_id = d.don_id AND kq.la_ban_moi_nhat
        AND kq.nguon_cham = 'cong_thuc'
 GROUP BY vt.vi_tri_id, pb.ten_phong_ban;

-- ===================================================================
-- 5b. Báo cáo tuyển dụng (kế hoạch cải tiến đợt 2, giai đoạn 3; migration 0012)
-- ===================================================================
-- Cả ba view đặt security_invoker: chuyên viên / trưởng bộ phận chỉ thấy số của tin trong phạm vi mình (RLS của bảng
-- gốc), quản trị viên thấy hết. Chỉ có số đếm theo tin / kênh — không một dòng nào mang tên hay mã ứng viên.
-- Mốc "vào phỏng vấn" đọc từ don_ung_tuyen.ngay_vao_phong_van, không từ trạng thái hiện tại: đơn phỏng vấn xong rồi
-- không trúng tuyển vẫn phải được đếm ở bước phỏng vấn của phễu.

-- Phễu theo tin: nộp → AI chấm xong → vào phỏng vấn → phỏng vấn xong → trúng tuyển; thời gian tuyển tính từ ngày
-- đăng tin tới ngày có quyết định trúng tuyển.
CREATE VIEW tuyen_dung.v_pheu_tuyen_dung
WITH (security_invoker = true) AS
SELECT vt.vi_tri_id,
       vt.ma_vi_tri,
       vt.tieu_de,
       vt.phong_ban_id,
       pb.ten_phong_ban,
       vt.trang_thai,
       vt.so_luong_can_tuyen,
       vt.ngay_dang,
       count(d.don_id)                                                         AS so_ho_so,
       count(d.don_id) FILTER (WHERE kq.cham_diem_id IS NOT NULL)              AS so_da_cham,
       count(d.don_id) FILTER (WHERE d.ngay_vao_phong_van IS NOT NULL)         AS so_vao_phong_van,
       count(d.don_id) FILTER (WHERE EXISTS (SELECT 1 FROM tuyen_dung.lich_phong_van l
                                              WHERE l.don_id = d.don_id AND l.trang_thai = 'hoan_thanh'))
                                                                               AS so_da_phong_van,
       count(qd.quyet_dinh_id) FILTER (WHERE qd.ket_qua = 'trung_tuyen')       AS so_trung_tuyen,
       count(d.don_id) FILTER (WHERE d.trang_thai = 'ung_vien_tu_choi')        AS so_tu_choi_nhan_viec,
       round(avg(extract(epoch FROM qd.ngay_quyet_dinh - vt.ngay_dang) / 86400)
               FILTER (WHERE qd.ket_qua = 'trung_tuyen'), 1)                   AS so_ngay_tuyen_tb,
       -- 0017, đặt cuối để CREATE OR REPLACE VIEW nâng được.
       count(qd.quyet_dinh_id) FILTER (WHERE qd.ket_qua = 'du_phong')          AS so_du_phong
  FROM tuyen_dung.vi_tri_tuyen_dung vt
  JOIN core.phong_ban pb ON pb.phong_ban_id = vt.phong_ban_id
  LEFT JOIN tuyen_dung.don_ung_tuyen d ON d.vi_tri_id = vt.vi_tri_id
  LEFT JOIN tuyen_dung.ket_qua_cham_diem kq ON kq.don_id = d.don_id AND kq.la_ban_moi_nhat
        AND kq.nguon_cham = 'cong_thuc'
  LEFT JOIN tuyen_dung.quyet_dinh_tuyen_dung qd ON qd.don_id = d.don_id
 GROUP BY vt.vi_tri_id, pb.ten_phong_ban;

COMMENT ON VIEW tuyen_dung.v_pheu_tuyen_dung IS
  'Phễu tuyển dụng theo tin: nộp, AI chấm xong, vào phỏng vấn, phỏng vấn xong, trúng tuyển, dự phòng; số ngày tuyển trung bình';

-- Hiệu quả theo kênh (trang công ty, TopCV, LinkedIn…): mỗi tin × kênh một dòng, API cộng lại theo kênh. Cột
-- nguon_ung_tuyen chỉ dùng để đo kênh ở đây — không đi vào view khuyết danh hay đặc trưng chấm điểm.
CREATE VIEW tuyen_dung.v_bao_cao_nguon
WITH (security_invoker = true) AS
SELECT d.vi_tri_id,
       vt.phong_ban_id,
       d.nguon_ung_tuyen,
       count(*)                                                          AS so_ho_so,
       count(*) FILTER (WHERE d.nguoi_nhap_id IS NOT NULL)               AS so_nhap_ho,
       count(*) FILTER (WHERE d.ngay_vao_phong_van IS NOT NULL)          AS so_vao_phong_van,
       count(qd.quyet_dinh_id) FILTER (WHERE qd.ket_qua = 'trung_tuyen') AS so_trung_tuyen
  FROM tuyen_dung.don_ung_tuyen d
  JOIN tuyen_dung.vi_tri_tuyen_dung vt ON vt.vi_tri_id = d.vi_tri_id
  LEFT JOIN tuyen_dung.quyet_dinh_tuyen_dung qd ON qd.don_id = d.don_id
 GROUP BY d.vi_tri_id, vt.phong_ban_id, d.nguon_ung_tuyen;

COMMENT ON VIEW tuyen_dung.v_bao_cao_nguon IS
  'Số hồ sơ, số vào phỏng vấn, số trúng tuyển theo tin và kênh ứng tuyển';

-- AI so với người, trên dữ liệu thật của công ty (cổng thăng cấp, mục 6.5): K = số đơn người chọn mời phỏng vấn;
-- mỗi nguồn chấm có bao nhiêu đơn được mời nằm trong K hạng đầu của nó, và đơn được mời / trúng tuyển đứng hạng mấy.
-- Thứ hạng là của lần chấm mới nhất. Mỗi nguồn một lần JOIN, có điều kiện nguon_cham (không thì số dòng nhân đôi).
CREATE VIEW tuyen_dung.v_ai_so_voi_nguoi
WITH (security_invoker = true) AS
WITH don AS (
  SELECT d.vi_tri_id,
         d.ngay_vao_phong_van IS NOT NULL                 AS duoc_moi,
         coalesce(qd.ket_qua = 'trung_tuyen', false)      AS trung_tuyen,
         ct.thu_hang                                      AS hang_cong_thuc,
         mh.thu_hang                                      AS hang_mo_hinh,
         count(*) FILTER (WHERE d.ngay_vao_phong_van IS NOT NULL) OVER (PARTITION BY d.vi_tri_id) AS k
    FROM tuyen_dung.don_ung_tuyen d
    LEFT JOIN tuyen_dung.ket_qua_cham_diem ct
           ON ct.don_id = d.don_id AND ct.la_ban_moi_nhat AND ct.nguon_cham = 'cong_thuc'
    LEFT JOIN tuyen_dung.ket_qua_cham_diem mh
           ON mh.don_id = d.don_id AND mh.la_ban_moi_nhat AND mh.nguon_cham = 'mo_hinh'
    LEFT JOIN tuyen_dung.quyet_dinh_tuyen_dung qd ON qd.don_id = d.don_id
)
SELECT vi_tri_id,
       count(*) FILTER (WHERE hang_cong_thuc IS NOT NULL)                   AS so_da_cham,
       count(*) FILTER (WHERE hang_mo_hinh IS NOT NULL)                     AS so_mo_hinh_da_cham,
       count(*) FILTER (WHERE duoc_moi)                                     AS so_duoc_moi,
       count(*) FILTER (WHERE duoc_moi AND hang_cong_thuc <= k)             AS cong_thuc_trung_lua_chon,
       count(*) FILTER (WHERE duoc_moi AND hang_mo_hinh <= k)               AS mo_hinh_trung_lua_chon,
       round(avg(hang_cong_thuc) FILTER (WHERE duoc_moi), 1)                AS hang_tb_duoc_moi_cong_thuc,
       round(avg(hang_mo_hinh) FILTER (WHERE duoc_moi), 1)                  AS hang_tb_duoc_moi_mo_hinh,
       count(*) FILTER (WHERE trung_tuyen)                                  AS so_trung_tuyen,
       round(avg(hang_cong_thuc) FILTER (WHERE trung_tuyen), 1)             AS hang_tb_trung_tuyen_cong_thuc,
       round(avg(hang_mo_hinh) FILTER (WHERE trung_tuyen), 1)               AS hang_tb_trung_tuyen_mo_hinh
  FROM don
 GROUP BY vi_tri_id;

COMMENT ON VIEW tuyen_dung.v_ai_so_voi_nguoi IS
  'Đơn người mời phỏng vấn / tuyển nằm ở hạng nào theo công thức và theo mô hình — số liệu cho cổng thăng cấp';

-- ===================================================================
-- 6. Hàng đợi xử lý của dịch vụ AI
-- ===================================================================
CREATE VIEW ho_so.v_hang_doi_boc_tach
WITH (security_invoker = true) AS
SELECT cv.cv_id, cv.khoa_luu_tru, cv.dinh_dang, cv.kich_thuoc_byte,
       cv.trang_thai_boc_tach, cv.so_lan_thu, cv.ngay_tai_len
  FROM ho_so.ho_so_cv cv
 WHERE cv.ngay_xoa IS NULL
   AND cv.trang_thai_boc_tach IN ('cho_xu_ly', 'cho_xu_ly_lai')
   AND cv.so_lan_thu < 3
 ORDER BY cv.ngay_tai_len;

COMMENT ON VIEW ho_so.v_hang_doi_boc_tach IS
  'Hàng đợi bóc tách; quá 3 lần thử thì hồ sơ rơi khỏi hàng đợi và chờ xử lý tay';

-- ===================================================================
-- 7. Đối chứng công thức và mô hình — dữ liệu cho cổng thăng cấp
--    (mục 6.5 của báo cáo). Mỗi đơn một dòng, hai thứ hạng cạnh nhau.
-- ===================================================================
CREATE VIEW tuyen_dung.v_doi_chung_xep_hang
WITH (security_invoker = true) AS
SELECT d.vi_tri_id,
       d.don_id,
       ct.thu_hang   AS hang_cong_thuc,
       ct.diem_tong  AS diem_cong_thuc,
       mh.thu_hang   AS hang_mo_hinh,
       mh.diem_tong  AS diem_mo_hinh,
       mh.thu_hang - ct.thu_hang            AS chenh_lech_hang,
       ct.dat_tieu_chi_bat_buoc,
       pb_ct.ma_phien_ban AS phien_ban_cong_thuc,
       pb_mh.ma_phien_ban AS phien_ban_mo_hinh
  FROM tuyen_dung.don_ung_tuyen d
  LEFT JOIN tuyen_dung.ket_qua_cham_diem ct
         ON ct.don_id = d.don_id AND ct.la_ban_moi_nhat
        AND ct.nguon_cham = 'cong_thuc'
  LEFT JOIN tuyen_dung.ket_qua_cham_diem mh
         ON mh.don_id = d.don_id AND mh.la_ban_moi_nhat
        AND mh.nguon_cham = 'mo_hinh'
  LEFT JOIN danh_muc.phien_ban_mo_hinh pb_ct ON pb_ct.phien_ban_id = ct.phien_ban_mo_hinh_id
  LEFT JOIN danh_muc.phien_ban_mo_hinh pb_mh ON pb_mh.phien_ban_id = mh.phien_ban_mo_hinh_id
 WHERE ct.cham_diem_id IS NOT NULL
    OR mh.cham_diem_id IS NOT NULL;

COMMENT ON VIEW tuyen_dung.v_doi_chung_xep_hang IS
  'So thứ hạng của công thức trọng số và của mô hình đã huấn luyện trên cùng một '
  'vị trí. Là nguồn số liệu để quyết định có đặt dang_su_dung = true cho mô hình '
  'hay không — xem cổng thăng cấp ở mục 6.5 của báo cáo';
